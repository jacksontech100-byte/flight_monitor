"""Scraper de hotéis da Decolar.com (scraping gratuito)."""

from __future__ import annotations

import logging
from datetime import date
from typing import List
from urllib.parse import urlencode

from app.scrapers.anti_bot import fetch, fetch_render
from app.scrapers.hoteis.base import BaseHotelScraper, HotelRaw, gerar_simulados

logger = logging.getLogger(__name__)


class DecolarHotelScraper(BaseHotelScraper):
    nome = "decolar"
    BASE = "https://www.decolar.com/hoteis/resultados"

    async def buscar(
        self, cidade: str, check_in: date, check_out: date, hospedes: int = 2
    ) -> List[HotelRaw]:
        resultados = await self._buscar_real(cidade, check_in, check_out, hospedes)
        if resultados:
            logger.info("[decolar] %d ofertas de hotel reais para %s", len(resultados), cidade)
            return resultados
        logger.warning("[decolar] scraping de hotéis indisponível; usando dados simulados.")
        return gerar_simulados(self.nome, cidade, check_in, check_out)

    async def _buscar_real(
        self, cidade: str, check_in: date, check_out: date, hospedes: int
    ) -> List[HotelRaw]:
        params = {
            "destino": cidade,
            "checkin": check_in.isoformat(),
            "checkout": check_out.isoformat(),
            "adultos": hospedes,
        }
        url = f"{self.BASE}?{urlencode(params)}"
        resp = await fetch(url, referer="https://www.decolar.com/")
        html = resp.text if resp else None
        if not html:
            html = await fetch_render(url, espera_seletor="[data-testid='cluster']")
        if not html:
            return []
        return self._parsear_html(html, cidade, check_in, check_out)
