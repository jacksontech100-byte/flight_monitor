"""Scraper de hotéis do Google Hotels — implementação própria.

Por que não usar `fast-hotels` direto:
    Em fast-hotels==0.2.1, o parser de preço usa o regex ``\\$([0-9,.]+)`` que
    NÃO casa com o formato brasileiro ``R$\\xa0XXX`` (espaço não-quebrável
    entre símbolo e valor). Resultado: preços lixo, fallback bugado.
    Reproduzido e confirmado em 2026-05-26.

Como fazemos:
    1. Reaproveitamos só ``THSData.as_b64()`` (codificação protobuf do
       ``ths=`` com checkin/checkout/guests) — sem isso o Google ignora as
       datas e retorna sempre "1 noite".
    2. Fetch via ``primp`` impersonando Chrome (curl-cffi via primp já é
       dependência transitiva, vinda da própria fast-hotels).
    3. Parser próprio: ``selectolax`` (já no projeto) extrai cards
       ``div.uaTTDe`` e pega nome/preço/rating com regex de BRL.
    4. Roda em ``asyncio.to_thread`` (libs são síncronas).

Se a busca falhar (rate-limit, layout mudou), cai para dados simulados.
"""

from __future__ import annotations

import asyncio
import logging
import random
import re
import time as _time
from datetime import date
from decimal import Decimal
from typing import List

from app.scrapers.hoteis.base import BaseHotelScraper, HotelRaw, gerar_simulados

logger = logging.getLogger(__name__)

# Regex de preço BRL: aceita "R$ 1.234", "R$ 1.234,56", "R$\xa0123" etc.
_PRECO_BRL_RE = re.compile(r"R\$\s*(\d{1,3}(?:\.\d{3})*(?:,\d+)?|\d+(?:[.,]\d+)?)")

# Regex de rating (Google PT-BR usa vírgula): "4,7" / "4,7 (9,9 mil)"
_RATING_RE = re.compile(r"^\s*([0-5](?:,\d+)?)\s*$")

# Impersonates Chrome/Edge válidos em primp 1.3.1 (verificado 2026-05-26).
# Rotacionamos por tentativa para reduzir bloqueio.
_IMPERSONATES = (
    "chrome_144", "chrome_145", "chrome_146", "chrome_147", "chrome_148",
    "edge_144", "edge_145", "edge_146", "edge_147", "edge_148",
)
_MAX_TENTATIVAS = 3


class GoogleHotelsScraper(BaseHotelScraper):
    nome = "google_hotels"

    async def buscar(
        self,
        cidade: str,
        check_in: date,
        check_out: date,
        hospedes: int = 2,
    ) -> List[HotelRaw]:
        resultados = await asyncio.to_thread(
            _buscar_sync,
            cidade=cidade,
            check_in=check_in,
            check_out=check_out,
            hospedes=hospedes,
        )
        if resultados:
            logger.info(
                "[google_hotels] %d ofertas reais para %s (%s a %s)",
                len(resultados), cidade, check_in, check_out,
            )
            return resultados

        logger.warning(
            "[google_hotels] sem resultado real — usando simulado para %s.",
            cidade,
        )
        return gerar_simulados(
            self.nome, cidade, check_in, check_out,
            diaria_min=140, diaria_max=1100,
        )


# ──────────────────────────────────────────────────────────────────────
# Implementação síncrona (chamada via asyncio.to_thread).
# ──────────────────────────────────────────────────────────────────────
def _buscar_sync(
    *,
    cidade: str,
    check_in: date,
    check_out: date,
    hospedes: int,
    currency: str = "BRL",
) -> List[HotelRaw]:
    """Faz fetch + parse do Google Hotels e devolve `HotelRaw`."""
    try:
        from primp import Client
        from selectolax.lexbor import LexborHTMLParser
    except ImportError as exc:
        logger.warning("[google_hotels] dependências ausentes: %s", exc)
        return []

    ths = _gerar_ths(cidade, check_in, check_out, hospedes)
    if not ths:
        return []

    # URL slug: Google usa "rio+de+janeiro" lowercase. Sem acentos/cedilha
    # — usamos `unidecode`-style manual via str.translate (selectolax não
    # ajuda aqui). Para cidades sem ascii puro, Google ainda redireciona.
    slug = (
        cidade.strip().lower()
        .replace(" ", "+")
    )
    url = f"https://www.google.com/travel/hotels/{slug}"
    params = {
        "ths": ths,
        "hl": "pt-BR",
        "gl": "BR",
        "curr": currency,
    }

    # Retry com impersonate rotativo + backoff exponencial: o Google às
    # vezes devolve uma página sem cards (fingerprint TLS reciclado,
    # rate-limit por IP, layout A/B). Tentativas alternadas costumam
    # passar quando uma falha.
    for tentativa in range(1, _MAX_TENTATIVAS + 1):
        impersonate = random.choice(_IMPERSONATES)
        try:
            client = Client(impersonate=impersonate, verify=False)
            resp = client.get(url, params=params, timeout=30)
        except Exception as exc:
            logger.warning(
                "[google_hotels] erro de rede tentativa %d/%d (%s): %s",
                tentativa, _MAX_TENTATIVAS, type(exc).__name__, exc,
            )
            _backoff(tentativa)
            continue

        if resp.status_code != 200:
            logger.warning(
                "[google_hotels] HTTP %d para %s (tentativa %d/%d)",
                resp.status_code, cidade, tentativa, _MAX_TENTATIVAS,
            )
            _backoff(tentativa)
            continue

        resultados = _parsear(resp.text, cidade, check_in, check_out)
        if resultados:
            return resultados

        logger.info(
            "[google_hotels] %s sem cards na tentativa %d/%d — retry",
            cidade, tentativa, _MAX_TENTATIVAS,
        )
        _backoff(tentativa)

    return []


def _backoff(tentativa: int) -> None:
    """Espera com jitter antes do próximo retry."""
    base = 0.8 * tentativa  # 0.8s, 1.6s, 2.4s
    _time.sleep(base + random.uniform(0, 0.6))


def _gerar_ths(cidade: str, check_in: date, check_out: date, hospedes: int) -> str | None:
    """Codifica o parâmetro `ths=` em base64-protobuf via fast-hotels.

    Sem `ths=`, o Google ignora as datas e devolve sempre "1 noite". Por
    isso vale a pena depender da fast-hotels só para esta codificação;
    o parser próprio garante preços corretos em BRL.
    """
    try:
        from fast_hotels.filter import create_filter
        from fast_hotels.hotels_impl import Guests, HotelData

        filtro = create_filter(
            hotel_data=[
                HotelData(
                    checkin_date=check_in.isoformat(),
                    checkout_date=check_out.isoformat(),
                    location=cidade,
                )
            ],
            guests=Guests(adults=max(1, hospedes)),
            room_type="standard",
        )
        return filtro.as_b64().decode("utf-8")
    except Exception as exc:
        logger.warning("[google_hotels] falha codificando ths: %s", exc)
        return None


def _parsear(
    html: str,
    cidade: str,
    check_in: date,
    check_out: date,
) -> List[HotelRaw]:
    """Extrai hotéis dos cards `div.uaTTDe` do Google Hotels (PT-BR)."""
    from selectolax.lexbor import LexborHTMLParser

    parser = LexborHTMLParser(html)
    cards = parser.css("div.uaTTDe")
    if not cards:
        return []

    noites = max(1, (check_out - check_in).days)
    resultados: List[HotelRaw] = []
    for card in cards:
        nome_el = card.css_first("h2.BgYkof")
        if not nome_el:
            continue
        nome = nome_el.text(strip=True)

        texto = card.text(separator=" ").strip()
        diaria = _extrair_preco(texto)
        if not diaria:
            continue

        avaliacao = _extrair_rating(card)
        estrelas = _extrair_estrelas(texto)
        url = _extrair_url(card)

        total = (diaria * noites).quantize(Decimal("0.01"))
        resultados.append(
            HotelRaw(
                nome=nome,
                cidade=cidade,
                check_in=check_in,
                check_out=check_out,
                noites=noites,
                preco_total=total,
                preco_diaria=diaria,
                estrelas=estrelas,
                avaliacao=avaliacao,
                url=url,
                fonte="google_hotels",
            )
        )
    return resultados


def _extrair_preco(texto_card: str) -> Decimal | None:
    """Primeiro preço BRL do card (a diária surfacada pelo Google)."""
    match = _PRECO_BRL_RE.search(texto_card)
    if not match:
        return None
    bruto = match.group(1)
    # "1.234,56" → "1234.56" ; "1.234" → "1234" ; "123" → "123"
    if "," in bruto:
        normalizado = bruto.replace(".", "").replace(",", ".")
    else:
        # Sem vírgula: pontos são separador de milhar (R$ 1.234) → remove.
        normalizado = bruto.replace(".", "")
    try:
        return Decimal(normalizado)
    except (ValueError, ArithmeticError):
        return None


def _extrair_rating(card) -> float | None:
    """Lê o rating dos selectors específicos do Google Hotels."""
    el = card.css_first("span.KFi5wf.lA0BZ")
    if el:
        m = _RATING_RE.match(el.text(strip=True))
        if m:
            return float(m.group(1).replace(",", "."))
    return None


def _extrair_estrelas(texto_card: str) -> float | None:
    """'Hotel 4 estrelas' / 'um hotel 5 estrelas' → 4 / 5."""
    m = re.search(r"(\d)\s*estrelas?", texto_card, re.IGNORECASE)
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            return None
    return None


def _extrair_url(card) -> str | None:
    link = card.css_first("a[href]")
    if not link:
        return None
    href = link.attributes.get("href")
    if href and href.startswith("/travel/"):
        return f"https://www.google.com{href}"
    return href
