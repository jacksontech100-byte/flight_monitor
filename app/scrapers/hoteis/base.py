"""Base dos scrapers de hotéis + utilidades de parsing.

Os scrapers fazem scraping **gratuito** (sem APIs pagas). Cada fonte tenta
extrair dados reais e, se falhar (layout mudou, bloqueio, página com JS),
recorre a dados simulados — mesmo padrão dos scrapers de voo.
"""

from __future__ import annotations

import abc
import json
import logging
import random
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import List

logger = logging.getLogger(__name__)

# Nomes genéricos para compor os dados simulados de desenvolvimento.
_PREFIXOS_HOTEL = [
    "Hotel", "Pousada", "Resort", "Hostel", "Flat", "Plaza Hotel",
    "Comfort", "Ibis", "Mercure", "Hotel Boutique",
]
_SUFIXOS_HOTEL = [
    "Central", "Praia", "Plaza", "Palace", "Express", "Premium",
    "Jardins", "Vista Mar", "Centro", "Executivo",
]


@dataclass
class HotelRaw:
    """Resultado bruto de uma busca de hotel."""

    nome: str
    cidade: str
    check_in: date
    check_out: date
    noites: int
    preco_total: Decimal
    preco_diaria: Decimal
    estrelas: float | None = None
    avaliacao: float | None = None
    url: str | None = None
    fonte: str = ""

    def to_dict(self) -> dict:
        return {
            "nome_hotel": self.nome,
            "cidade": self.cidade,
            "check_in": self.check_in,
            "check_out": self.check_out,
            "noites": self.noites,
            "preco_total": self.preco_total,
            "preco_diaria": self.preco_diaria,
            "estrelas": self.estrelas,
            "avaliacao": self.avaliacao,
            "url": self.url,
            "fonte": self.fonte,
        }


_JSONLD_RE = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)
_NUM_RE = re.compile(r"[\d.,]+")
_TIPOS_HOTEL = {"Hotel", "LodgingBusiness", "Resort", "BedAndBreakfast", "Motel"}


def extrair_jsonld(html: str) -> list[dict]:
    """Extrai todos os blocos JSON-LD de um HTML (inclusive dentro de @graph)."""
    blocos: list[dict] = []
    for trecho in _JSONLD_RE.findall(html or ""):
        try:
            dados = json.loads(trecho.strip())
        except (json.JSONDecodeError, ValueError):
            continue
        candidatos = dados if isinstance(dados, list) else [dados]
        for item in candidatos:
            if not isinstance(item, dict):
                continue
            grafo = item.get("@graph")
            if isinstance(grafo, list):
                blocos.extend(n for n in grafo if isinstance(n, dict))
            else:
                blocos.append(item)
    return blocos


def _eh_hotel(no: dict) -> bool:
    tipo = no.get("@type", "")
    tipos = tipo if isinstance(tipo, list) else [tipo]
    return any(str(t) in _TIPOS_HOTEL for t in tipos)


def _para_decimal(valor) -> Decimal | None:
    """Converte texto/número em Decimal, tolerando 'R$ 1.234,56'."""
    if valor is None:
        return None
    if isinstance(valor, (int, float)):
        return Decimal(str(valor))
    achado = _NUM_RE.search(str(valor))
    if not achado:
        return None
    texto = achado.group(0)
    # Formato brasileiro: ponto = milhar, vírgula = decimal.
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        return Decimal(texto)
    except (ValueError, ArithmeticError):
        return None


def _preco_do_no(no: dict) -> Decimal | None:
    """Tenta achar um preço dentro de um nó JSON-LD de hotel."""
    ofertas = no.get("offers") or no.get("makesOffer") or {}
    if isinstance(ofertas, list):
        ofertas = ofertas[0] if ofertas else {}
    if isinstance(ofertas, dict):
        for chave in ("price", "lowPrice", "highPrice"):
            preco = _para_decimal(ofertas.get(chave))
            if preco:
                return preco
        price_spec = ofertas.get("priceSpecification") or {}
        if isinstance(price_spec, dict):
            preco = _para_decimal(price_spec.get("price"))
            if preco:
                return preco
    return _para_decimal(no.get("priceRange"))


def _rating_do_no(no: dict) -> float | None:
    rating = no.get("aggregateRating") or {}
    if isinstance(rating, dict):
        valor = _para_decimal(rating.get("ratingValue"))
        if valor is not None:
            return float(valor)
    return None


def _estrelas_do_no(no: dict) -> float | None:
    estrelas = no.get("starRating") or {}
    if isinstance(estrelas, dict):
        valor = _para_decimal(estrelas.get("ratingValue"))
        if valor is not None:
            return float(valor)
    return None


def gerar_simulados(
    fonte: str,
    cidade: str,
    check_in: date,
    check_out: date,
    *,
    diaria_min: float = 120.0,
    diaria_max: float = 950.0,
    quantidade: tuple[int, int] = (3, 8),
) -> List[HotelRaw]:
    """Gera ofertas de hotel simuladas para desenvolvimento/testes."""
    noites = max(1, (check_out - check_in).days)
    resultados: List[HotelRaw] = []
    for _ in range(random.randint(*quantidade)):
        diaria = Decimal(str(round(random.uniform(diaria_min, diaria_max), 2)))
        total = (diaria * noites).quantize(Decimal("0.01"))
        nome = f"{random.choice(_PREFIXOS_HOTEL)} {cidade} {random.choice(_SUFIXOS_HOTEL)}"
        resultados.append(
            HotelRaw(
                nome=nome,
                cidade=cidade,
                check_in=check_in,
                check_out=check_out,
                noites=noites,
                preco_total=total,
                preco_diaria=diaria,
                estrelas=float(random.choice([2, 3, 3, 4, 4, 5])),
                avaliacao=round(random.uniform(6.5, 9.6), 1),
                url=None,
                fonte=f"{fonte}_simulado",
            )
        )
    return resultados


class BaseHotelScraper(abc.ABC):
    """Interface que todo scraper de hotel deve implementar."""

    nome: str = "base"

    @abc.abstractmethod
    async def buscar(
        self,
        cidade: str,
        check_in: date,
        check_out: date,
        hospedes: int = 2,
    ) -> List[HotelRaw]:
        """Retorna a lista de ofertas de hotel encontradas."""
        ...

    @staticmethod
    def _noites(check_in: date, check_out: date) -> int:
        return max(1, (check_out - check_in).days)

    @staticmethod
    def _diaria(preco_total: Decimal, noites: int) -> Decimal:
        return (preco_total / Decimal(max(1, noites))).quantize(Decimal("0.01"))

    def _parsear_html(
        self,
        html: str,
        cidade: str,
        check_in: date,
        check_out: date,
    ) -> List[HotelRaw]:
        """Extrai ofertas de hotel a partir dos blocos JSON-LD da página.

        Só retorna nós que tenham nome **e** preço — sem preço, deixa o
        scraper cair para os dados simulados.
        """
        noites = self._noites(check_in, check_out)
        resultados: List[HotelRaw] = []
        for no in extrair_jsonld(html):
            if not _eh_hotel(no):
                continue
            nome = no.get("name")
            preco_total = _preco_do_no(no)
            if not nome or not preco_total:
                continue
            resultados.append(
                HotelRaw(
                    nome=str(nome),
                    cidade=cidade,
                    check_in=check_in,
                    check_out=check_out,
                    noites=noites,
                    preco_total=preco_total,
                    preco_diaria=self._diaria(preco_total, noites),
                    estrelas=_estrelas_do_no(no),
                    avaliacao=_rating_do_no(no),
                    url=no.get("url"),
                    fonte=self.nome,
                )
            )
        return resultados
