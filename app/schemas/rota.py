"""Schemas Pydantic para Rotas Monitoradas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class RotaBase(BaseModel):
    origem: str = Field(..., min_length=3, max_length=3, examples=["GRU"], description="Código IATA origem")
    destino: str = Field(..., min_length=3, max_length=3, examples=["SSA"], description="Código IATA destino")
    data_inicio: date = Field(..., description="Data de início da busca")
    data_fim: date = Field(..., description="Data final da busca")
    preco_maximo: Decimal | None = Field(None, ge=0, description="Preço-teto em R$")

    @field_validator("origem", "destino", mode="before")
    @classmethod
    def upper_iata(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("data_fim")
    @classmethod
    def fim_depois_inicio(cls, v: date, info) -> date:
        inicio = info.data.get("data_inicio")
        if inicio and v < inicio:
            raise ValueError("data_fim deve ser >= data_inicio")
        return v


class RotaCreate(RotaBase):
    pass


class RotaUpdate(BaseModel):
    origem: str | None = Field(None, min_length=3, max_length=3)
    destino: str | None = Field(None, min_length=3, max_length=3)
    data_inicio: date | None = None
    data_fim: date | None = None
    preco_maximo: Decimal | None = None
    ativa: bool | None = None


class RotaOut(RotaBase):
    id: int
    ativa: bool
    criado_em: datetime
    atualizado_em: datetime

    model_config = {"from_attributes": True}
