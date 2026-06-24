"""Schemas Pydantic para Ofertas de hotel."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class HotelOut(BaseModel):
    id: int
    destino_id: int | None = None
    nome_hotel: str
    cidade: str
    check_in: date
    check_out: date
    noites: int
    hospedes: int
    preco_total: Decimal
    preco_diaria: Decimal
    estrelas: Decimal | None = None
    avaliacao: Decimal | None = None
    fonte: str
    url: str | None = None
    data_busca: datetime
    eh_oportunidade: bool

    model_config = {"from_attributes": True}


class HotelFiltro(BaseModel):
    """Filtros opcionais para listagem de ofertas de hotel."""

    cidade: str | None = Field(None, max_length=120)
    nome_hotel: str | None = None
    check_in_min: date | None = None
    check_in_max: date | None = None
    preco_diaria_max: Decimal | None = Field(None, ge=0)
    estrelas_min: Decimal | None = Field(None, ge=0, le=5)
    apenas_oportunidades: bool = False
    fonte: str | None = None
    limite: int = Field(50, ge=1, le=500)
    offset: int = Field(0, ge=0)
