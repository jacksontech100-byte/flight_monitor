"""Scraper de hotéis da Booking.com (scraping gratuito).

Tenta extrair os blocos JSON-LD da página de resultados. A Booking renderiza
boa parte com JS e aplica anti-bot, então o caminho real é *best-effort* —
sem dados, cai para o simulado.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import List
from urllib.parse import urlencode

from app.scrapers.anti_bot import fetch, fetch_render
from app.scrapers.hoteis.base import BaseHotelScraper, HotelRaw, gerar_simulados

logger = logging.getLogger(__name__)


class BookingScraper(BaseHotelScraper):
    nome = "booking"
    BASE = "https://www.booking.com/searchresults.pt-br.html"

    async def buscar(
        self, cidade: str, check_in: date, check_out: date, hospedes: int = 2
    ) -> List[HotelRaw]:
        resultados = await self._buscar_real(cidade, check_in, check_out, hospedes)
        if resultados:
            logger.info("[booking] %d ofertas reais para %s", len(resultados), cidade)
            return resultados
        logger.warning("[booking] scraping indisponível; usando dados simulados.")
        return gerar_simulados(self.nome, cidade, check_in, check_out)

    async def _buscar_real(
        self, cidade: str, check_in: date, check_out: date, hospedes: int
    ) -> List[HotelRaw]:
        params = {
            "ss": cidade,
            "checkin": check_in.isoformat(),
            "checkout": check_out.isoformat(),
            "group_adults": hospedes,
            "no_rooms": 1,
            "group_children": 0,
            "selected_currency": "BRL",
        }
        url = f"{self.BASE}?{urlencode(params)}"
        resp = await fetch(url, referer="https://www.booking.com/")
        html = resp.text if resp else None
        if not html:
            html = await fetch_render(url, espera_seletor="[data-testid='property-card']")
        if not html:
            return []
        return self._parsear_html(html, cidade, check_in, check_out)
