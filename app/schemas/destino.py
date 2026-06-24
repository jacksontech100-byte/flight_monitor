"""Schemas Pydantic para Destinos de hotel monitorados."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class DestinoBase(BaseModel):
    cidade: str = Field(..., min_length=2, max_length=120, examples=["Rio de Janeiro"])
    pais: str = Field("Brasil", max_length=60)
    check_in_inicio: date = Field(..., description="Início da janela de check-in")
    check_in_fim: date = Field(..., description="Fim da janela de check-in")
    noites: int = Field(1, ge=1, le=60, description="Número de noites por estadia")
    hospedes: int = Field(2, ge=1, le=20)
    preco_max_diaria: Decimal | None = Field(None, ge=0, description="Diária-teto em R$")

    @field_validator("cidade")
    @classmethod
    def limpar_cidade(cls, v: str) -> str:
        return v.strip()

    @field_validator("check_in_fim")
    @classmethod
    def fim_depois_inicio(cls, v: date, info) -> date:
        inicio = info.data.get("check_in_inicio")
        if inicio and v < inicio:
            raise ValueError("check_in_fim deve ser >= check_in_inicio")
        return v


class DestinoCreate(DestinoBase):
    pass


class DestinoUpdate(BaseModel):
    cidade: str | None = Field(None, min_length=2, max_length=120)
    pais: str | None = Field(None, max_length=60)
    check_in_inicio: date | None = None
    check_in_fim: date | None = None
    noites: int | None = Field(None, ge=1, le=60)
    hospedes: int | None = Field(None, ge=1, le=20)
    preco_max_diaria: Decimal | None = Field(None, ge=0)
    ativo: bool | None = None


class DestinoOut(DestinoBase):
    id: int
    ativo: bool
    criado_em: datetime
    atualizado_em: datetime

    model_config = {"from_attributes": True}
