"""Schemas Pydantic para Agendamentos."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class AgendamentoBase(BaseModel):
    origem: str = Field(..., min_length=3, max_length=3)
    destino: str = Field(..., min_length=3, max_length=3)
    data_ida: date
    data_volta: date | None = None
    preco_maximo: Decimal | None = None
    # Frequência em minutos: mínimo 180 (3h) e sempre em múltiplos de 3h.
    frequencia: int = Field(default=180, ge=180, le=1440)
    tipo: str = Field(default="recorrente", pattern="^(imediato|recorrente)$")

    @field_validator("origem", "destino")
    @classmethod
    def iata_upper(cls, v: str) -> str:
        return v.upper()

    @field_validator("frequencia")
    @classmethod
    def freq_multipla_de_3h(cls, v: int) -> int:
        if v < 180 or v % 180 != 0:
            raise ValueError(
                "frequencia deve ser de no mínimo 180 minutos (3h) "
                "e em múltiplos de 3h (180, 360, 540, ...)"
            )
        return v

    @field_validator("data_volta")
    @classmethod
    def check_volta(cls, v: date | None, info) -> date | None:
        if v and "data_ida" in info.data and v < info.data["data_ida"]:
            raise ValueError("data_volta não pode ser anterior a data_ida")
        return v


class AgendamentoCreate(AgendamentoBase):
    pass


class AgendamentoUpdate(BaseModel):
    origem: str | None = Field(default=None, min_length=3, max_length=3)
    destino: str | None = Field(default=None, min_length=3, max_length=3)
    data_ida: date | None = None
    data_volta: date | None = None
    preco_maximo: Decimal | None = None
    frequencia: int | None = Field(default=None, ge=180, le=1440)
    ativo: bool | None = None

    @field_validator("origem", "destino")
    @classmethod
    def iata_upper(cls, v: str | None) -> str | None:
        return v.upper() if v else v

    @field_validator("frequencia")
    @classmethod
    def freq_multipla_de_3h(cls, v: int | None) -> int | None:
        if v is not None and (v < 180 or v % 180 != 0):
            raise ValueError(
                "frequencia deve ser de no mínimo 180 minutos (3h) "
                "e em múltiplos de 3h (180, 360, 540, ...)"
            )
        return v


class AgendamentoOut(AgendamentoBase):
    id: int
    user_id: int
    ativo: bool
    proxima_execucao: datetime | None = None
    criado_em: datetime

    model_config = {"from_attributes": True}
