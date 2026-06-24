"""
Scraper dedicado para o portal da LATAM Airlines.

A LATAM é protegida pelo **Akamai Bot Manager**. Na prática isso significa:

- O Chromium *bundled* do Playwright é bloqueado já no documento (403) por causa
  do fingerprint de TLS/HTTP2.
- O Chrome *real* passa no documento, mas a XHR interna que traz os voos
  (``/bff/air-offers/v2/offers/search``) continua dando 403 enquanto o cookie
  ``_abck`` do Akamai não for "resolvido" — e o sensor do Akamai recusa qualquer
  navegador *headless* ou iniciado com flags de automação.

A combinação que funciona, replicada aqui:

1. Lançar o **Google Chrome real** como um processo comum (com porta de debug e
   um perfil temporário), **sem** os switches de automação do Playwright.
2. Conectar via **CDP** (``connect_over_cdp``) — assim ``navigator.webdriver``
   fica ``false`` e o Chrome não nasce "marcado".
3. **Aquecer** a sessão na home por alguns segundos, com movimento de mouse, até
   o sensor do Akamai validar o ``_abck``.
4. Só então navegar para a busca e **interceptar o JSON** da API interna, que traz
   os voos de forma estruturada (sem depender de scraping frágil do DOM).

Requer um display X. No host de desenvolvimento usamos o display real; num
servidor *headless*, rode sob Xvfb e aponte ``LATAM_DISPLAY`` para ele.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import random
import shutil
import socket
import subprocess
import tempfile
import urllib.parse
from datetime import date, time
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List

from playwright.async_api import async_playwright

from app.config import get_settings
from app.scrapers.base import BaseScraper, PassagemRaw

logger = logging.getLogger(__name__)
settings = get_settings()

# Cabines requisitadas à API. A resposta de "Economy" já traz também as tarifas
# de Premium Economy; "Business" cobre a Premium Business da LATAM. O nome final
# de cada voo vem sempre do campo ``cabin.label`` retornado, não da requisição.
_CABINES_REQUISITADAS = ["Economy", "Business"]

# Tradução dos rótulos de cabine da API para os nomes exibidos no monitor.
_CABIN_LABEL_PT = {
    "Economy": "Econômica",
    "PremiumEconomy": "Econômica Premium",
    "PremiumBusiness": "Executiva",
    "Business": "Executiva",
    "First": "Primeira Classe",
}

# User-Agent de um Chrome real recente (mantido coerente com o binário usado).
_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


def _porta_livre() -> int:
    """Descobre uma porta TCP livre para o debug remoto do Chrome."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def _esperar_porta(porta: int, timeout_s: float = 20.0) -> bool:
    """Espera o Chrome abrir a porta de debug, sem travar além do timeout.

    Mais confiável que um ``sleep`` fixo: em máquinas lentas o Chrome demora
    mais para subir, em máquinas rápidas não há porquê esperar à toa.
    """
    decorrido = 0.0
    while decorrido < timeout_s:
        try:
            with socket.create_connection(("127.0.0.1", porta), timeout=1.0):
                return True
        except OSError:
            await asyncio.sleep(0.5)
            decorrido += 0.5
    return False


# Script de stealth: reforça os sinais "humanos" do Chrome real conectado via
# CDP. O navegador real já não nasce marcado, mas isto blinda contra checagens
# extras do sensor Akamai (linguagens, plugins, webdriver).
_STEALTH_JS = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
Object.defineProperty(navigator, 'languages', {get: () => ['pt-BR', 'pt', 'en-US']});
window.chrome = window.chrome || {runtime: {}};
"""


class LatamScraper(BaseScraper):
    nome = "latam"

    async def buscar(
        self,
        origem: str,
        destino: str,
        data_ida: date,
        data_volta: date | None = None,
    ) -> List[PassagemRaw]:
        """
        Busca passagens no site da LATAM reutilizando uma única sessão de Chrome
        já "aquecida" para todas as cabines de interesse.
        """
        chrome_path = settings.LATAM_CHROME_PATH
        if not os.path.exists(chrome_path):
            logger.error(
                "[latam] Chrome real não encontrado em %s — ajuste LATAM_CHROME_PATH. "
                "A LATAM (Akamai) exige o Chrome real; abortando.",
                chrome_path,
            )
            return []

        porta = settings.LATAM_DEBUG_PORT or _porta_livre()
        # Perfil persistente (reusa o cookie _abck já validado) quando configurado;
        # senão, perfil temporário descartável. ``profile_efemero`` controla se o
        # diretório deve ser removido ao final.
        if settings.LATAM_PROFILE_DIR:
            profile_dir = settings.LATAM_PROFILE_DIR
            os.makedirs(profile_dir, exist_ok=True)
            profile_efemero = False
        else:
            profile_dir = tempfile.mkdtemp(prefix="latam-prof-")
            profile_efemero = True
        env = {**os.environ}
        if settings.LATAM_DISPLAY:
            env.setdefault("DISPLAY", settings.LATAM_DISPLAY)

        args = [
            chrome_path,
            f"--remote-debugging-port={porta}",
            f"--user-data-dir={profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-networking",
            "--lang=pt-BR",
        ]
        # Proxy: quando o IP direto é marcado pelo Akamai (bloqueio persistente),
        # rotear o Chrome por um proxy residencial costuma ser a única saída.
        if settings.SCRAPER_PROXY_URL:
            args.append(f"--proxy-server={settings.SCRAPER_PROXY_URL}")
        args.append("https://www.latamairlines.com/br/pt")
        if settings.LATAM_HEADLESS:
            # Quase sempre detectado pelo Akamai; mantido apenas como escape.
            args.insert(1, "--headless=new")

        proc: subprocess.Popen | None = None
        try:
            proc = subprocess.Popen(
                args,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
            )
            # Espera o Chrome abrir a porta de debug (em vez de um sleep fixo).
            if not await _esperar_porta(porta, timeout_s=25.0):
                logger.error(
                    "[latam] Chrome não abriu a porta de debug %d a tempo; abortando.",
                    porta,
                )
                return []
            return await self._coletar(origem, destino, data_ida, data_volta, porta)
        except Exception as exc:
            logger.error("[latam] Falha ao operar o Chrome: %s", exc, exc_info=True)
            return []
        finally:
            if proc is not None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
            if profile_efemero:
                shutil.rmtree(profile_dir, ignore_errors=True)

    async def _coletar(
        self,
        origem: str,
        destino: str,
        data_ida: date,
        data_volta: date | None,
        porta: int,
    ) -> List[PassagemRaw]:
        home = "https://www.latamairlines.com/br/pt"
        # Respostas da API offers/search capturadas na navegação corrente:
        # lista de (status, json|None).
        respostas: List[tuple[int, dict | None]] = []
        # Dedupe: (flightCode, partida_iso, cabine) -> PassagemRaw de menor preço.
        melhores: Dict[tuple, PassagemRaw] = {}
        max_tentativas = max(1, settings.LATAM_MAX_TENTATIVAS)

        async with async_playwright() as p:
            browser = await p.chromium.connect_over_cdp(f"http://localhost:{porta}")
            contexto = browser.contexts[0] if browser.contexts else await browser.new_context()

            # Reforça os sinais de navegador real: Accept-Language coerente com
            # o --lang=pt-BR e script de stealth aplicado a páginas novas.
            try:
                await contexto.set_extra_http_headers(
                    {"Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"}
                )
                await contexto.add_init_script(_STEALTH_JS)
            except Exception:
                logger.debug("[latam] não foi possível reforçar headers/stealth no contexto")

            page = contexto.pages[0] if contexto.pages else await contexto.new_page()

            async def _on_response(resp) -> None:
                if "offers/search" not in resp.url:
                    return
                corpo: dict | None = None
                if resp.status == 200:
                    try:
                        corpo = await resp.json()
                    except Exception:  # corpo não-JSON / resposta abortada
                        logger.debug("[latam] resposta offers/search sem JSON válido")
                respostas.append((resp.status, corpo))

            page.on("response", _on_response)

            # Aceita cookies e faz o aquecimento inicial da sessão.
            await self._aceitar_cookies(page)
            await self._aquecer(page, settings.LATAM_WARMUP_SECONDS)

            # Uma busca por cabine; cada uma com retry + re-aquecimento em bloqueio.
            cabines_bloqueadas = 0
            for cabine in _CABINES_REQUISITADAS:
                url = self._montar_url(origem, destino, data_ida, data_volta, cabine)
                payloads_ok: List[dict] = []
                bloqueado = False

                for tentativa in range(1, max_tentativas + 1):
                    respostas.clear()
                    logger.info(
                        "[latam] Buscando cabine %s (tentativa %d/%d)",
                        cabine, tentativa, max_tentativas,
                    )
                    try:
                        await page.goto(url, wait_until="domcontentloaded", timeout=45000)
                        await self._aguardar_resposta(respostas, timeout_s=20.0)
                    except Exception as exc:
                        logger.warning("[latam] Navegação falhou (cabine %s): %s", cabine, exc)

                    payloads_ok = [c for s, c in respostas if s == 200 and c]
                    # 200 com corpo (ainda que vazio) já prova que NÃO estamos
                    # bloqueados: a rota só não tem voos nessa cabine.
                    bloqueado = not any(s == 200 for s, _ in respostas) and any(
                        s in (403, 429) for s, _ in respostas
                    )
                    if payloads_ok:
                        break

                    if tentativa < max_tentativas:
                        logger.info(
                            "[latam] Cabine %s %s; re-aquecendo na home e tentando de novo.",
                            cabine,
                            "bloqueada (Akamai)" if bloqueado else "sem resposta",
                        )
                        try:
                            await page.goto(home, wait_until="domcontentloaded", timeout=45000)
                        except Exception:
                            pass
                        # Re-aquece com a duração-base completa (o cap antigo de
                        # 8s era contraproducente: ao ser bloqueado o sensor
                        # Akamai precisa de MAIS telemetria, não menos). Sem
                        # escalonar além disso — LATAM degrada rápido e em
                        # silêncio quando o IP está marcado; as outras fontes
                        # assumem.
                        await self._aquecer(page, settings.LATAM_WARMUP_SECONDS)

                if bloqueado and not payloads_ok:
                    cabines_bloqueadas += 1

                # Parser estruturado (caminho normal).
                reconhecidas = 0
                for payload in payloads_ok:
                    reconhecidas += self._parsear(
                        payload, origem, destino, data_ida, url, melhores
                    )

                # Fallback com IA (auto-reparo): só quando o parser não reconheceu
                # NENHUMA tarifa — seja por bloqueio (sem payload) ou por mudança
                # no contrato do JSON (payload presente, porém ilegível). Tarifas
                # reconhecidas mas descartadas por dedupe NÃO acionam a IA.
                if reconhecidas == 0:
                    await self._fallback_ia(
                        page, payloads_ok, cabine, origem, destino, data_ida, url,
                        melhores, bloqueado=bloqueado,
                    )

            await browser.close()

        resultados = list(melhores.values())
        # Distingue falha real (Akamai derrotou TODAS as cabines) de rota vazia:
        # sem isso um bloqueio total se confunde com "não há voos".
        if not resultados and cabines_bloqueadas == len(_CABINES_REQUISITADAS):
            # Condição esperada/recuperável (IP marcado pelo Akamai), não erro de
            # sistema: o monitor degrada para as outras fontes. WARNING, não ERROR.
            logger.warning(
                "[latam] Akamai bloqueou todas as %d cabines em %s->%s — sem resultados; "
                "seguindo com as demais fontes. Mitigações: LATAM_PROFILE_DIR (perfil "
                "persistente) ou SCRAPER_PROXY_URL (proxy residencial).",
                cabines_bloqueadas, origem, destino,
            )
        else:
            logger.info(
                "[latam] Encontradas %d passagens em %s->%s", len(resultados), origem, destino
            )
        return resultados

    # ── Parsing ────────────────────────────────────────────────────

    def _parsear(
        self,
        payload: dict,
        origem: str,
        destino: str,
        data_ida: date,
        url: str,
        melhores: Dict[tuple, PassagemRaw],
    ) -> int:
        """Extrai as ofertas do JSON da API e guarda a mais barata por
        (voo, cabine), atualizando ``melhores`` no lugar.

        Devolve a quantidade de tarifas *reconhecidas* no payload (mesmo as
        descartadas por dedupe) — 0 sinaliza que o contrato do JSON mudou e o
        fallback por IA deve assumir.
        """
        reconhecidas = 0
        for oferta in payload.get("content", []) or []:
            resumo = oferta.get("summary") or {}
            flight_code = resumo.get("flightCode", "")
            partida_iso = (resumo.get("origin") or {}).get("departure", "")
            horario = self._parse_horario((resumo.get("origin") or {}).get("departureTime"))

            # Agrupa as tarifas (brands) por cabine, guardando o menor preço.
            for brand in resumo.get("brands", []) or []:
                cabine_id = (brand.get("cabin") or {}).get("id")
                cabine_label = (brand.get("cabin") or {}).get("label", "")
                preco = self._parse_preco((brand.get("price") or {}).get("amount"))
                if preco is None:
                    continue
                reconhecidas += 1

                # Economy e PremiumEconomy compartilham cabin.id ("Y"); a chave
                # usa o label para não colapsar as duas no dedupe.
                cabine_pt = _CABIN_LABEL_PT.get(cabine_label, cabine_label or "Econômica")
                chave = (flight_code, partida_iso, cabine_label or cabine_id)

                atual = melhores.get(chave)
                if atual is not None and atual.preco <= preco:
                    continue

                melhores[chave] = PassagemRaw(
                    origem=origem,
                    destino=destino,
                    data_partida=data_ida,
                    horario=horario,
                    companhia=f"LATAM ({cabine_pt})",
                    preco=preco,
                    url=url,
                    fonte="latam_direct",
                )
        return reconhecidas

    @staticmethod
    def _parse_preco(amount: Any) -> Decimal | None:
        if amount is None:
            return None
        try:
            return Decimal(str(amount))
        except (InvalidOperation, ValueError, TypeError):
            return None

    @staticmethod
    def _parse_horario(texto: str | None) -> time | None:
        if not texto:
            return None
        try:
            partes = texto.split(":")
            return time(int(partes[0]), int(partes[1]))
        except (ValueError, IndexError):
            return None

    # ── Fallback com IA (auto-reparo) ──────────────────────────────

    @staticmethod
    def _tem_sinal_de_oferta(conteudo: Any) -> bool:
        """Heurística barata: o conteúdo parece conter ofertas de voo?

        Evita gastar uma chamada de LLM em respostas vazias (rota sem voos) ou
        páginas de bloqueio. Genérica de propósito — funciona tanto para JSON
        quanto para texto, sem depender do contrato atual da LATAM.
        """
        if not isinstance(conteudo, str):
            try:
                conteudo = json.dumps(conteudo, ensure_ascii=False, default=str)
            except (TypeError, ValueError):
                conteudo = str(conteudo)
        texto = conteudo.lower()
        sinais = ('"amount"', '"price"', '"fare', "r$", "brl")
        return any(s in texto for s in sinais)

    async def _fallback_ia(
        self,
        page,
        payloads_ok: List[dict],
        cabine: str,
        origem: str,
        destino: str,
        data_ida: date,
        url: str,
        melhores: Dict[tuple, PassagemRaw],
        bloqueado: bool = False,
    ) -> None:
        """Aciona o extrator por IA quando o parser estruturado não rendeu nada.

        Fonte do conteúdo bruto:
        - há payload 200 mas o parser falhou → provável mudança no JSON: manda o
          próprio JSON para o LLM (auto-reparo do contrato);
        - sem payload → tenta o texto renderizado da página (voos podem ter caído
          só no DOM). Páginas de bloqueio/erro são descartadas pelo próprio LLM.

        ``bloqueado`` indica que a cabine terminou em 403/429 (Akamai) sem
        nenhum 200 — usado apenas para registrar o motivo com precisão.
        """
        if payloads_ok:
            conteudo: Any = payloads_ok[0]
            origem_dado = "JSON da API (contrato pode ter mudado)"
        else:
            try:
                conteudo = await page.inner_text("body")
            except Exception:
                conteudo = ""
            origem_dado = "texto renderizado da página"

        # Só vale chamar o LLM se o conteúdo tiver sinal de oferta. Sem isso é
        # resultado legitimamente vazio (rota sem voos naquela cabine) ou página
        # de bloqueio — em ambos a IA não teria o que extrair.
        if not self._tem_sinal_de_oferta(conteudo):
            if bloqueado:
                logger.warning(
                    "[latam] Cabine %s bloqueada pelo Akamai (403/429) após todas as "
                    "tentativas; IA não acionada (sem conteúdo).",
                    cabine,
                )
            else:
                logger.info(
                    "[latam] Cabine %s sem ofertas (rota sem voos nessa cabine); "
                    "IA não acionada.",
                    cabine,
                )
            return

        logger.info(
            "[latam] Parser estruturado vazio para cabine %s; acionando IA sobre %s.",
            cabine, origem_dado,
        )

        # Import tardio: evita carregar o Agno no import do scraper.
        from app.agent import extracao

        voos = await extracao.extrair_voos_ia(
            conteudo,
            origem=origem,
            destino=destino,
            contexto=f"Data de partida {data_ida:%d/%m/%Y}. Cabine buscada: {cabine}.",
        )
        for voo in voos:
            preco = self._parse_preco(voo.preco)
            if preco is None:
                continue
            cabine_pt = (voo.cabine or "").strip() or _CABIN_LABEL_PT.get(cabine, "Econômica")
            horario = self._parse_horario(voo.horario_partida)
            chave = ("ia", cabine_pt, voo.horario_partida, str(preco))
            if chave in melhores:
                continue
            melhores[chave] = PassagemRaw(
                origem=origem,
                destino=destino,
                data_partida=data_ida,
                horario=horario,
                companhia=f"LATAM ({cabine_pt})",
                preco=preco,
                url=url,
                fonte="latam_ia",
            )

    # ── Helpers ────────────────────────────────────────────────────

    def _montar_url(
        self,
        origem: str,
        destino: str,
        data_ida: date,
        data_volta: date | None,
        cabine: str,
    ) -> str:
        ida = data_ida.strftime("%Y-%m-%d")
        base = "https://www.latamairlines.com/br/pt/oferta-voos"
        if data_volta:
            volta = data_volta.strftime("%Y-%m-%d")
            qs = (
                f"origin={origem}&outbound={ida}&destination={destino}"
                f"&inbound={volta}&adt=1&chd=0&inf=0&trip=RT"
                f"&cabin={cabine}&redemption=false&sort=PRICE,asc"
            )
        else:
            outbound = urllib.parse.quote(f"{ida}T00:00:00.000Z")
            qs = (
                f"origin={origem}&outbound={outbound}&destination={destino}"
                f"&adt=1&chd=0&inf=0&trip=OW"
                f"&cabin={cabine}&redemption=false&sort=PRICE,asc"
            )
        return f"{base}?{qs}"

    @staticmethod
    async def _aceitar_cookies(page) -> None:
        """Fecha o banner de consentimento de cookies em qualquer variação de
        rótulo/idioma. Não falha se o banner não existir."""
        rotulos = (
            "Aceite todos", "Aceitar todos", "Aceito", "Aceitar",
            "Accept all", "Accept All", "OK",
        )
        for rotulo in rotulos:
            try:
                botao = await page.query_selector(f"button:has-text('{rotulo}')")
                if botao and await botao.is_visible():
                    await botao.click()
                    return
            except Exception:
                continue
        logger.debug("[latam] banner de cookies não encontrado")

    @staticmethod
    async def _aquecer(page, segundos: float) -> None:
        """Simula interação humana na home (mouse em curva + scroll + pequenas
        pausas irregulares) para o sensor do Akamai coletar entropia e validar
        o cookie ``_abck``. Movimentos com jitter para não parecer scriptado."""
        total = max(0.0, segundos)
        decorrido = 0.0
        i = 0
        while decorrido < total:
            # NÃO clicar: um clique em coordenada aleatória na home da LATAM pode
            # acertar um link e navegar para fora, arruinando o aquecimento. Mouse
            # em curva + scroll já dão entropia suficiente ao sensor Akamai.
            x = 200 + int(300 * math.sin(i / 3.0)) + random.randint(-25, 25)
            y = 250 + int(150 * math.cos(i / 2.0)) + random.randint(-25, 25)
            await page.mouse.move(max(0, x), max(0, y), steps=random.randint(3, 8))
            if i % 4 == 0:
                await page.mouse.wheel(0, random.randint(200, 450))
            passo = random.uniform(0.5, 1.1)
            await page.wait_for_timeout(int(passo * 1000))
            decorrido += passo
            i += 1

    @staticmethod
    async def _aguardar_resposta(
        respostas: List[tuple[int, dict | None]], timeout_s: float
    ) -> None:
        """Espera a XHR de ofertas responder, sem travar além do timeout."""
        decorrido = 0.0
        while not respostas and decorrido < timeout_s:
            await asyncio.sleep(0.5)
            decorrido += 0.5
