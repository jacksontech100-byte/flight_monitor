"""Classe base para scrapers de passagens aéreas."""

from __future__ import annotations

import abc
import logging
from dataclasses import dataclass, field
from datetime import date, time
from decimal import Decimal
from typing import List

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class PassagemRaw:
    """Resultado bruto de uma busca de passagem."""

    origem: str
    destino: str
    data_partida: date
    horario: time | None = None
    companhia: str = "Desconhecida"
    preco: Decimal = Decimal("0")
    url: str | None = None
    fonte: str = ""

    def to_dict(self) -> dict:
        return {
            "origem": self.origem,
            "destino": self.destino,
            "data_partida": self.data_partida,
            "horario": self.horario,
            "companhia": self.companhia,
            "preco": self.preco,
            "url": self.url,
            "fonte": self.fonte,
        }


class BaseScraper(abc.ABC):
    """Interface que todo scraper deve implementar."""

    nome: str = "base"

    def __init__(self) -> None:
        self.headers = {
            "User-Agent": settings.SCRAPER_USER_AGENT,
            "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
        }

    @abc.abstractmethod
    async def buscar(
        self,
        origem: str,
        destino: str,
        data_ida: date,
        data_volta: date | None = None,
    ) -> List[PassagemRaw]:
        """Retorna lista de passagens encontradas."""
        ...

    async def _get(self, url: str, **kwargs) -> httpx.Response | None:
        """GET resiliente via módulo anti-bot (headers de navegador, retry, atraso)."""
        from app.scrapers.anti_bot import fetch

        return await fetch(url, metodo="GET", **kwargs)

    async def _post(self, url: str, **kwargs) -> httpx.Response | None:
        """POST resiliente via módulo anti-bot."""
        from app.scrapers.anti_bot import fetch

        return await fetch(url, metodo="POST", **kwargs)
