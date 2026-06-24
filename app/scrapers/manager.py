"""Gerenciador de scrapers de voos – orquestra buscas em múltiplas fontes."""

from __future__ import annotations

import asyncio
import logging
from datetime import date
from typing import List

from app.scrapers.base import BaseScraper, PassagemRaw
from app.scrapers.google_flights import GoogleFlightsScraper

logger = logging.getLogger(__name__)

# O projeto opera com uma única fonte de voos: o Google Flights via
# biblioteca `fast-flights`. As demais fontes foram desativadas.
_FONTES_DISPONIVEIS: dict[str, type[BaseScraper]] = {
    "google_flights": GoogleFlightsScraper,
}


class ScraperManager:
    """Executa buscas na fonte de voo (Google Flights via fast-flights)."""

    def __init__(self) -> None:
        self.scrapers: List[BaseScraper] = [GoogleFlightsScraper()]
        logger.info(
            "ScraperManager de voos com %d fonte(s): %s",
            len(self.scrapers), ", ".join(s.nome for s in self.scrapers),
        )

    def registrar(self, scraper: BaseScraper) -> None:
        self.scrapers.append(scraper)

    async def buscar_todos(
        self,
        origem: str,
        destino: str,
        data_ida: date,
        data_volta: date | None = None,
    ) -> List[PassagemRaw]:
        """Busca em todos os scrapers em paralelo e consolida resultados."""
        tasks = [
            scraper.buscar(origem, destino, data_ida, data_volta)
            for scraper in self.scrapers
        ]

        resultados_por_fonte = await asyncio.gather(*tasks, return_exceptions=True)

        todas: List[PassagemRaw] = []
        for i, resultado in enumerate(resultados_por_fonte):
            nome = self.scrapers[i].nome
            if isinstance(resultado, Exception):
                logger.error("[%s] Erro na busca: %s", nome, resultado)
                continue
            logger.info("[%s] %d passagens encontradas", nome, len(resultado))
            todas.extend(resultado)

        # Ordena por preço
        todas.sort(key=lambda p: p.preco)

        # Remove duplicatas (mesma companhia + mesmo horário + mesmo preço)
        vistos = set()
        unicos: List[PassagemRaw] = []
        for p in todas:
            chave = (p.companhia, p.horario, p.preco, p.data_partida)
            if chave not in vistos:
                vistos.add(chave)
                unicos.append(p)

        logger.info(
            "Total consolidado: %d passagens (%d únicas) para %s→%s em %s",
            len(todas), len(unicos), origem, destino, data_ida,
        )
        return unicos
