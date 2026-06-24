"""Scraper de hotéis do Trivago (scraping gratuito).

O Trivago é um metabuscador com forte uso de JS; o caminho real tenta o HTML
estático e, em seguida, a renderização. Sem dados, cai para o simulado.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import List
from urllib.parse import urlencode

from app.scrapers.anti_bot import fetch, fetch_render
from app.scrapers.hoteis.base import BaseHotelScraper, HotelRaw, gerar_simulados

logger = logging.getLogger(__name__)


class TrivagoScraper(BaseHotelScraper):
    nome = "trivago"
    BASE = "https://www.trivago.com.br/pt-BR/srl"

    async def buscar(
        self, cidade: str, check_in: date, check_out: date, hospedes: int = 2
    ) -> List[HotelRaw]:
        resultados = await self._buscar_real(cidade, check_in, check_out)
        if resultados:
            logger.info("[trivago] %d ofertas reais para %s", len(resultados), cidade)
            return resultados
        logger.warning("[trivago] scraping indisponível; usando dados simulados.")
        return gerar_simulados(self.nome, cidade, check_in, check_out, diaria_min=110, diaria_max=900)

    async def _buscar_real(
        self, cidade: str, check_in: date, check_out: date
    ) -> List[HotelRaw]:
        params = {
            "search": cidade,
            "arrival": check_in.isoformat(),
            "departure": check_out.isoformat(),
        }
        url = f"{self.BASE}?{urlencode(params)}"
        resp = await fetch(url, referer="https://www.trivago.com.br/")
        html = resp.text if resp else None
        if not html:
            html = await fetch_render(url, espera_seletor="[data-testid='accommodation-list']")
        if not html:
            return []
        return self._parsear_html(html, cidade, check_in, check_out)
