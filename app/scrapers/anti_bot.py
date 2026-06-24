"""Utilidades anti-bot para scraping.

Centraliza tudo que reduz a chance de o scraper ser identificado/bloqueado:

- pool rotativo de **User-Agents reais** e **headers de navegador completos**
  (`Accept`, `Accept-Language`, `Sec-Fetch-*`, `Sec-CH-UA`, `Referer`...);
- **atrasos aleatórios** entre requisições, imitando um humano;
- **retry com backoff exponencial + jitter**, tratando 403/429/503 como bloqueio;
- suporte a **proxy** via `SCRAPER_PROXY_URL`;
- **renderização opcional via Playwright** com ajustes de *stealth*
  (remoção de `navigator.webdriver`, viewport e locale reais) para páginas
  que só montam o conteúdo com JavaScript.

Usado tanto pelos scrapers de voos quanto pelos de hotéis.
"""

from __future__ import annotations

import asyncio
import logging
import random

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# ── Pool de User-Agents reais e recentes ────────────────────────────
USER_AGENTS: list[str] = [
    # Chrome / Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    # Chrome / Linux
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    # Chrome / macOS
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    # Firefox / Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) "
    "Gecko/20100101 Firefox/125.0",
    # Firefox / Linux
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:125.0) "
    "Gecko/20100101 Firefox/125.0",
    # Safari / macOS
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    # Edge / Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
]

ACCEPT_LANGUAGES: list[str] = [
    "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
    "pt-BR,pt;q=0.9,en;q=0.8",
    "pt-BR,pt;q=0.8,es;q=0.6,en;q=0.4",
]

# Códigos de status que costumam indicar bloqueio anti-bot.
STATUS_BLOQUEIO = {403, 429, 503}


def _sec_ch_ua(ua: str) -> dict[str, str]:
    """Headers Client Hints para User-Agents baseados em Chromium."""
    if "Edg/" in ua:
        marca = '"Microsoft Edge";v="124", "Chromium";v="124", "Not-A.Brand";v="99"'
    elif "Chrome/" in ua:
        marca = '"Google Chrome";v="124", "Chromium";v="124", "Not-A.Brand";v="99"'
    else:
        return {}
    plataforma = '"Windows"'
    if "Macintosh" in ua:
        plataforma = '"macOS"'
    elif "Linux" in ua:
        plataforma = '"Linux"'
    return {
        "sec-ch-ua": marca,
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": plataforma,
    }


def headers_navegador(referer: str | None = None, user_agent: str | None = None) -> dict[str, str]:
    """Monta um conjunto de headers que imita um navegador real."""
    ua = user_agent or random.choice(USER_AGENTS)
    headers = {
        "User-Agent": ua,
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;q=0.9,"
            "image/avif,image/webp,image/apng,*/*;q=0.8"
        ),
        "Accept-Language": random.choice(ACCEPT_LANGUAGES),
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "same-origin" if referer else "none",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
    }
    headers.update(_sec_ch_ua(ua))
    if referer:
        headers["Referer"] = referer
    return headers


async def atraso_humano(minimo: float | None = None, maximo: float | None = None) -> None:
    """Aguarda um intervalo aleatório, simulando o ritmo de um humano."""
    lo = settings.SCRAPER_MIN_DELAY_SECONDS if minimo is None else minimo
    hi = settings.SCRAPER_MAX_DELAY_SECONDS if maximo is None else maximo
    await asyncio.sleep(random.uniform(lo, max(lo, hi)))


def criar_cliente(referer: str | None = None) -> httpx.AsyncClient:
    """Cria um `httpx.AsyncClient` já com headers de navegador e proxy (se houver)."""
    kwargs: dict = {
        "headers": headers_navegador(referer),
        "timeout": settings.SCRAPER_TIMEOUT_SECONDS,
        "follow_redirects": True,
    }
    if settings.SCRAPER_PROXY_URL:
        kwargs["proxy"] = settings.SCRAPER_PROXY_URL
    return httpx.AsyncClient(**kwargs)


async def fetch(
    url: str,
    *,
    metodo: str = "GET",
    params: dict | None = None,
    referer: str | None = None,
    **kwargs,
) -> httpx.Response | None:
    """Requisição HTTP resiliente: headers de navegador, atraso humano, retry
    com backoff exponencial e jitter. Devolve `None` se todas as tentativas
    falharem (incluindo bloqueios 403/429/503).
    """
    tentativas = max(1, settings.SCRAPER_MAX_RETRIES)
    for tentativa in range(1, tentativas + 1):
        try:
            async with criar_cliente(referer) as client:
                await atraso_humano()
                resp = await client.request(metodo, url, params=params, **kwargs)
                if resp.status_code in STATUS_BLOQUEIO:
                    raise httpx.HTTPStatusError(
                        f"status {resp.status_code} (possível bloqueio)",
                        request=resp.request,
                        response=resp,
                    )
                resp.raise_for_status()
                return resp
        except httpx.HTTPError as exc:
            espera = min(2 ** tentativa + random.uniform(0, 1.5), 30.0)
            logger.warning(
                "[anti_bot] %s %s — tentativa %d/%d falhou (%s)%s",
                metodo, url, tentativa, tentativas, exc,
                f"; aguardando {espera:.1f}s" if tentativa < tentativas else "",
            )
            if tentativa < tentativas:
                await asyncio.sleep(espera)
    return None


# Script injetado no navegador para mascarar sinais de automação.
_STEALTH_JS = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
Object.defineProperty(navigator, 'languages', {get: () => ['pt-BR', 'pt', 'en-US']});
Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
window.chrome = window.chrome || {runtime: {}};
"""


async def fetch_render(
    url: str,
    *,
    espera_seletor: str | None = None,
    timeout_ms: int | None = None,
) -> str | None:
    """Renderiza a página com Playwright e devolve o HTML final.

    Necessário para sites que montam o conteúdo via JavaScript. Só funciona se
    `SCRAPER_USE_PLAYWRIGHT=true` e o pacote `playwright` estiver instalado
    (`playwright install chromium`).
    """
    if not settings.SCRAPER_USE_PLAYWRIGHT:
        return None
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        logger.warning("[anti_bot] Playwright não instalado; fetch_render indisponível.")
        return None

    timeout = timeout_ms or int(settings.SCRAPER_TIMEOUT_SECONDS * 1000)
    ua = random.choice(USER_AGENTS)
    try:
        async with async_playwright() as pw:
            launch_kwargs: dict = {
                "headless": True,
                "args": [
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                ],
            }
            if settings.SCRAPER_PROXY_URL:
                launch_kwargs["proxy"] = {"server": settings.SCRAPER_PROXY_URL}
            navegador = await pw.chromium.launch(**launch_kwargs)
            contexto = await navegador.new_context(
                user_agent=ua,
                locale="pt-BR",
                timezone_id="America/Sao_Paulo",
                viewport={"width": 1366, "height": 768},
                extra_http_headers={"Accept-Language": random.choice(ACCEPT_LANGUAGES)},
            )
            await contexto.add_init_script(_STEALTH_JS)
            pagina = await contexto.new_page()
            await pagina.goto(url, timeout=timeout, wait_until="domcontentloaded")
            if espera_seletor:
                try:
                    await pagina.wait_for_selector(espera_seletor, timeout=timeout)
                except Exception:  # seletor não apareceu — devolve o que houver
                    logger.debug("[anti_bot] seletor '%s' não encontrado", espera_seletor)
            await atraso_humano(1.0, 3.0)
            html = await pagina.content()
            await navegador.close()
            return html
    except Exception as exc:
        logger.warning("[anti_bot] fetch_render falhou para %s: %s", url, exc)
        return None
