"""Schemas Pydantic para Passagens."""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal

from pydantic import BaseModel, Field


class PassagemOut(BaseModel):
    id: int
    rota_id: int | None = None
    origem: str
    destino: str
    data_partida: date
    horario: time | None = None
    companhia: str
    preco: Decimal
    url: str | None = None
    fonte: str
    data_busca: datetime
    eh_promocao: bool

    model_config = {"from_attributes": True}


class PassagemFiltro(BaseModel):
    """Filtros opcionais para listagem de passagens."""

    origem: str | None = Field(None, min_length=3, max_length=3)
    destino: str | None = Field(None, min_length=3, max_length=3)
    data_min: date | None = None
    data_max: date | None = None
    preco_max: Decimal | None = Field(None, ge=0)
    apenas_promocoes: bool = False
    companhia: str | None = None
    limite: int = Field(50, ge=1, le=500)
    offset: int = Field(0, ge=0)
