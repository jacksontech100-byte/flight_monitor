"""Gerenciador de scrapers de hotéis — orquestra buscas em múltiplas fontes."""

from __future__ import annotations

import asyncio
import logging
from datetime import date
from typing import List

from app.config import get_settings
from app.scrapers.hoteis.base import BaseHotelScraper, HotelRaw
from app.scrapers.hoteis.booking import BookingScraper
from app.scrapers.hoteis.decolar_hotel import DecolarHotelScraper
from app.scrapers.hoteis.google_hotels import GoogleHotelsScraper
from app.scrapers.hoteis.trivago import TrivagoScraper

logger = logging.getLogger(__name__)

# Mapa nome → classe; o que entra é definido por HOTEL_SCRAPER_FONTES.
_FONTES_DISPONIVEIS: dict[str, type[BaseHotelScraper]] = {
    "booking": BookingScraper,
    "google_hotels": GoogleHotelsScraper,
    "trivago": TrivagoScraper,
    "decolar": DecolarHotelScraper,
}


class HotelScraperManager:
    """Executa buscas em paralelo nos scrapers de hotel configurados."""

    def __init__(self) -> None:
        fontes = get_settings().hotel_scraper_fontes
        self.scrapers: List[BaseHotelScraper] = [
            classe()
            for nome, classe in _FONTES_DISPONIVEIS.items()
            if nome in fontes
        ]
        if not self.scrapers:  # fallback: ao menos uma fonte
            self.scrapers = [BookingScraper()]
        logger.info(
            "HotelScraperManager com %d fonte(s): %s",
            len(self.scrapers), ", ".join(s.nome for s in self.scrapers),
        )

    async def buscar_todos(
        self,
        cidade: str,
        check_in: date,
        check_out: date,
        hospedes: int = 2,
    ) -> List[HotelRaw]:
        """Busca em todas as fontes em paralelo, consolida e remove duplicatas."""
        tarefas = [
            scraper.buscar(cidade, check_in, check_out, hospedes)
            for scraper in self.scrapers
        ]
        resultados = await asyncio.gather(*tarefas, return_exceptions=True)

        todas: List[HotelRaw] = []
        for i, resultado in enumerate(resultados):
            nome = self.scrapers[i].nome
            if isinstance(resultado, Exception):
                logger.error("[%s] erro na busca de hotéis: %s", nome, resultado)
                continue
            logger.info("[%s] %d ofertas encontradas", nome, len(resultado))
            todas.extend(resultado)

        # Remove duplicatas: mesmo hotel + datas + diária.
        vistos: set = set()
        unicos: List[HotelRaw] = []
        for h in sorted(todas, key=lambda x: x.preco_diaria):
            chave = (h.nome.strip().lower(), h.check_in, h.check_out, h.preco_diaria)
            if chave not in vistos:
                vistos.add(chave)
                unicos.append(h)

        logger.info(
            "Total consolidado: %d ofertas (%d únicas) para %s (%s a %s)",
            len(todas), len(unicos), cidade, check_in, check_out,
        )
        return unicos
