"""
Scraper para Decolar.com (Despegar).

Usa a API interna de buscas da Decolar quando disponível,
com fallback para dados simulados em desenvolvimento.
"""

from __future__ import annotations

import logging
import random
from datetime import date, time
from decimal import Decimal
from typing import List

from app.scrapers.base import BaseScraper, PassagemRaw

logger = logging.getLogger(__name__)

COMPANHIAS_BR = ["LATAM", "GOL", "Azul", "VoePass"]


class DecolarScraper(BaseScraper):
    nome = "decolar"

    async def buscar(
        self,
        origem: str,
        destino: str,
        data_ida: date,
        data_volta: date | None = None,
    ) -> List[PassagemRaw]:
        """
        Busca passagens na Decolar.com.

        A Decolar possui uma API interna de busca que pode ser usada
        via requisições HTTP. Em produção, recomenda-se usar Playwright
        para renderizar a página completa.
        """
        resultados = await self._buscar_api(origem, destino, data_ida)
        if resultados:
            return resultados

        logger.warning("[decolar] API indisponível. Usando dados simulados.")
        return self._gerar_simulados(origem, destino, data_ida)

    async def _buscar_api(
        self,
        origem: str,
        destino: str,
        data_ida: date,
    ) -> List[PassagemRaw]:
        """Tenta buscar via API interna da Decolar."""
        url = (
            f"https://www.decolar.com/shop/flights/results/oneway"
            f"/{origem}/{destino}/{data_ida.isoformat()}/1/0/0/NA/NA/NA/NA/NA"
        )

        resp = await self._get(url)
        if not resp:
            return []

        try:
            # A resposta pode ser HTML ou JSON dependendo dos headers
            content_type = resp.headers.get("content-type", "")

            if "json" in content_type:
                data = resp.json()
                return self._parsear_json(data, origem, destino, data_ida)

            # Se retornou HTML, precisaria de parsing mais complexo
            logger.info("[decolar] Resposta HTML – requer Playwright para parsing.")
            return []

        except Exception as exc:
            logger.error("[decolar] Erro ao parsear: %s", exc)
            return []

    def _parsear_json(
        self,
        data: dict,
        origem: str,
        destino: str,
        data_ida: date,
    ) -> List[PassagemRaw]:
        """Parseia resposta JSON da API da Decolar."""
        resultados: List[PassagemRaw] = []

        items = data.get("items", data.get("flights", data.get("results", [])))
        for item in items:
            try:
                preco = item.get("priceDetail", {}).get("totalPrice", 0)
                if not preco:
                    preco = item.get("price", {}).get("total", 0)

                companhia = (
                    item.get("airline", {}).get("name")
                    or item.get("carrier", "Desconhecida")
                )

                dep_time_str = item.get("departure", {}).get("time", "")
                horario = None
                if dep_time_str:
                    try:
                        parts = dep_time_str.split(":")
                        horario = time(int(parts[0]), int(parts[1]))
                    except (ValueError, IndexError):
                        pass

                resultados.append(
                    PassagemRaw(
                        origem=origem,
                        destino=destino,
                        data_partida=data_ida,
                        horario=horario,
                        companhia=companhia,
                        preco=Decimal(str(preco)),
                        url=f"https://www.decolar.com/shop/flights/results/oneway/{origem}/{destino}/{data_ida.isoformat()}/1/0/0",
                        fonte="decolar",
                    )
                )
            except Exception as exc:
                logger.debug("[decolar] Erro item: %s", exc)
                continue

        return resultados

    def _gerar_simulados(
        self,
        origem: str,
        destino: str,
        data_ida: date,
    ) -> List[PassagemRaw]:
        """Gera dados simulados para desenvolvimento."""
        resultados: List[PassagemRaw] = []
        for _ in range(random.randint(2, 6)):
            hora = random.randint(5, 23)
            minuto = random.choice([0, 10, 20, 30, 40, 50])
            preco_base = random.uniform(180, 1400)

            resultados.append(
                PassagemRaw(
                    origem=origem,
                    destino=destino,
                    data_partida=data_ida,
                    horario=time(hora, minuto),
                    companhia=random.choice(COMPANHIAS_BR),
                    preco=Decimal(str(round(preco_base, 2))),
                    url=f"https://www.decolar.com/shop/flights/results/oneway/{origem}/{destino}/{data_ida.isoformat()}/1/0/0",
                    fonte="decolar_simulado",
                )
            )
        return resultados
