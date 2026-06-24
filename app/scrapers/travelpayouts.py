"""Scraper de passagens via API de preços do TravelPayouts.

Fonte de **preços de voo reais e gratuita** — o token de afiliado é gratuito
(https://www.travelpayouts.com/) e não há custo por requisição. Sem token, o
scraper cai para dados simulados, como as demais fontes em desenvolvimento.
"""

from __future__ import annotations

import logging
import random
from datetime import date, time
from decimal import Decimal
from typing import List

import httpx

from app.config import get_settings
from app.scrapers.base import BaseScraper, PassagemRaw

logger = logging.getLogger(__name__)
settings = get_settings()

_API_URL = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"
_COMPANHIAS_BR = ["LATAM", "GOL", "Azul", "VoePass", "ITA"]


class TravelPayoutsScraper(BaseScraper):
    nome = "travelpayouts"

    async def buscar(
        self,
        origem: str,
        destino: str,
        data_ida: date,
        data_volta: date | None = None,
    ) -> List[PassagemRaw]:
        token = settings.TRAVELPAYOUTS_TOKEN
        if token:
            resultados = await self._buscar_api(origem, destino, data_ida, data_volta, token)
            if resultados:
                logger.info(
                    "[travelpayouts] %d passagens reais %s→%s", len(resultados), origem, destino
                )
                return resultados
            logger.warning("[travelpayouts] API sem resultados; usando dados simulados.")
        else:
            logger.warning("[travelpayouts] TRAVELPAYOUTS_TOKEN ausente; usando dados simulados.")
        return self._gerar_simulados(origem, destino, data_ida)

    async def _buscar_api(
        self,
        origem: str,
        destino: str,
        data_ida: date,
        data_volta: date | None,
        token: str,
    ) -> List[PassagemRaw]:
        params: dict = {
            "origin": origem.upper(),
            "destination": destino.upper(),
            "departure_at": data_ida.isoformat(),
            "currency": "brl",
            "limit": 30,
            "sorting": "price",
            "one_way": "false" if data_volta else "true",
            "market": "br",
            "token": token,
        }
        if data_volta:
            params["return_at"] = data_volta.isoformat()

        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(_API_URL, params=params)
                resp.raise_for_status()
                dados = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.error("[travelpayouts] falha na API: %s", exc)
            return []

        if not dados.get("success", False):
            logger.warning("[travelpayouts] resposta sem sucesso: %s", dados.get("error"))
            return []

        resultados: List[PassagemRaw] = []
        for voo in dados.get("data", []):
            passagem = self._parsear(voo, origem, destino, data_ida)
            if passagem:
                resultados.append(passagem)
        return resultados

    def _parsear(
        self, voo: dict, origem: str, destino: str, data_ida: date
    ) -> PassagemRaw | None:
        preco = voo.get("price")
        if not preco:
            return None

        horario = None
        dep = voo.get("departure_at", "")
        if "T" in dep:
            try:
                hora_str = dep.split("T", 1)[1][:5]
                hh, mm = hora_str.split(":")
                horario = time(int(hh), int(mm))
            except (ValueError, IndexError):
                pass

        link = voo.get("link") or ""
        url = f"https://www.aviasales.com{link}" if link.startswith("/") else (link or None)

        return PassagemRaw(
            origem=voo.get("origin", origem),
            destino=voo.get("destination", destino),
            data_partida=data_ida,
            horario=horario,
            companhia=voo.get("airline") or "Desconhecida",
            preco=Decimal(str(preco)),
            url=url,
            fonte="travelpayouts",
        )

    def _gerar_simulados(
        self, origem: str, destino: str, data_ida: date
    ) -> List[PassagemRaw]:
        resultados: List[PassagemRaw] = []
        for _ in range(random.randint(3, 7)):
            resultados.append(
                PassagemRaw(
                    origem=origem,
                    destino=destino,
                    data_partida=data_ida,
                    horario=time(random.randint(5, 23), random.choice([0, 15, 30, 45])),
                    companhia=random.choice(_COMPANHIAS_BR),
                    preco=Decimal(str(round(random.uniform(200, 1500), 2))),
                    url=None,
                    fonte="travelpayouts_simulado",
                )
            )
        return resultados
