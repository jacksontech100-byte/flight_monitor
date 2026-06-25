"""Scraper do Google Flights via biblioteca `fast-flights`.

Esta é a *única* fonte de voos do projeto. Usa o wrapper `fast-flights`,
que monta a query interna do Google Flights (?tfs= protobuf) e parseia o
resultado, em vez de raspar o HTML com Playwright. Suporta ida/volta,
somente-ida e as quatro cabines. Aceita proxy opcional via SCRAPER_PROXY_URL.
"""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import date, time
from decimal import Decimal
from typing import List

from fast_flights import (
    FlightQuery,
    FlightsNotFound,
    Passengers,
    create_query,
    get_flights,
)

from app.config import get_settings
from app.scrapers.base import BaseScraper, PassagemRaw
from app.scrapers.google_flights_fetch import ConsentFetch

logger = logging.getLogger(__name__)
settings = get_settings()

# Cabines suportadas: código aceito pela `fast-flights` → rótulo exibido.
_CABINES: list[tuple[str, str]] = [
    ("economy", "Econômica"),
    ("premium-economy", "Econômica Premium"),
    ("business", "Executiva"),
    ("first", "Primeira Classe"),
]


class GoogleFlightsScraper(BaseScraper):
    nome = "google_flights"

    async def buscar(
        self,
        origem: str,
        destino: str,
        data_ida: date,
        data_volta: date | None = None,
    ) -> List[PassagemRaw]:
        """Busca passagens em todas as cabines via `fast-flights`.

        A `fast-flights` é bloqueante, então roda em uma thread separada para
        não travar o event loop.
        """
        return await asyncio.to_thread(
            self._buscar_sync, origem, destino, data_ida, data_volta
        )

    def _buscar_sync(
        self,
        origem: str,
        destino: str,
        data_ida: date,
        data_volta: date | None,
    ) -> List[PassagemRaw]:
        proxy = settings.SCRAPER_PROXY_URL or None
        todas: List[PassagemRaw] = []

        for cabine_cod, cabine_nome in _CABINES:
            try:
                todas.extend(
                    self._buscar_cabine(
                        origem, destino, data_ida, data_volta,
                        cabine_cod, cabine_nome, proxy,
                    )
                )
            except FlightsNotFound:
                logger.info(
                    "[google_flights] Sem voos p/ cabine %s em %s→%s",
                    cabine_nome, origem, destino,
                )
            except Exception as exc:  # rede, bloqueio, mudança de layout…
                logger.error(
                    "[google_flights] Erro na cabine %s: %s",
                    cabine_nome, exc, exc_info=True,
                )

        return todas

    def _buscar_cabine(
        self,
        origem: str,
        destino: str,
        data_ida: date,
        data_volta: date | None,
        cabine_cod: str,
        cabine_nome: str,
        proxy: str | None,
    ) -> List[PassagemRaw]:
        # Uma "perna" p/ ida; duas p/ ida e volta.
        legs = [
            FlightQuery(
                date=data_ida.isoformat(),
                from_airport=origem,
                to_airport=destino,
            )
        ]
        if data_volta is not None:
            legs.append(
                FlightQuery(
                    date=data_volta.isoformat(),
                    from_airport=destino,
                    to_airport=origem,
                )
            )

        query = create_query(
            flights=legs,
            seat=cabine_cod,
            trip="round-trip" if data_volta is not None else "one-way",
            passengers=Passengers(adults=1),
            language="pt-BR",
            currency="BRL",
        )

        url = (
            f"https://www.google.com/travel/flights?q=Flights+from+{origem}"
            f"+to+{destino}+on+{data_ida.isoformat()}"
        )

        # Fetcher com cookie de consentimento: evita o muro GDPR
        # (consent.google.com) quando a VM tem IP na UE. O proxy é tratado
        # dentro da integração, por isso não é passado em `proxy=`.
        resultados = get_flights(query, integration=ConsentFetch(proxy))

        passagens: List[PassagemRaw] = []
        for f in resultados:
            preco = _parse_preco(getattr(f, "price", None))
            if preco is None:
                continue

            passagens.append(
                PassagemRaw(
                    origem=origem,
                    destino=destino,
                    data_partida=data_ida,
                    horario=_horario_partida(f),
                    companhia=f"{_companhia(f)} ({cabine_nome})",
                    preco=preco,
                    url=url,
                    fonte="google_flights",
                )
            )

        logger.info(
            "[google_flights] %d passagens p/ cabine %s em %s→%s",
            len(passagens), cabine_nome, origem, destino,
        )
        return passagens


# --------------------------------------------------------------------------- #
# Helpers de extração do objeto `Flights` da fast-flights.
# --------------------------------------------------------------------------- #
def _companhia(f) -> str:
    airlines = getattr(f, "airlines", None) or []
    return ", ".join(str(a) for a in airlines) if airlines else "Outra"


def _horario_partida(f) -> time | None:
    """Horário de partida da 1ª perna (SimpleDatetime.time = (hora, minuto))."""
    legs = getattr(f, "flights", None) or []
    if not legs:
        return None
    partida = getattr(legs[0], "departure", None)
    hm = getattr(partida, "time", None)
    if not hm or len(hm) < 2:
        return None
    try:
        return time(int(hm[0]), int(hm[1]))
    except (ValueError, TypeError):
        return None


def _parse_preco(raw: object) -> Decimal | None:
    """Converte o preço da fast-flights (int ou texto) em Decimal."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return Decimal(str(raw)) if raw > 0 else None
    digitos = re.sub(r"[^\d]", "", str(raw))
    return Decimal(digitos) if digitos else None
