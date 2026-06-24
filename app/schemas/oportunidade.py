"""Schemas Pydantic para Oportunidades analisadas."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class OportunidadeOut(BaseModel):
    id: int
    tipo: str
    ref_id: int | None = None
    titulo: str
    descricao: str | None = None
    preco: Decimal
    fonte: str
    url: str | None = None
    score: int
    classificacao: str
    justificativa: str
    estatisticas: dict
    provider: str
    modelo: str
    notificada: bool
    criado_em: datetime

    model_config = {"from_attributes": True}


class OportunidadeFiltro(BaseModel):
    """Filtros para listagem de oportunidades."""

    tipo: str | None = Field(None, pattern="^(passagem|hotel)$")
    classificacao: str | None = Field(None, pattern="^(imperdivel|boa|razoavel|ignorar)$")
    busca: str | None = Field(None, max_length=80, description="Filtra pelo título (rota/cidade/hotel)")
    score_min: int = Field(0, ge=0, le=100)
    apenas_oportunidades: bool = Field(
        False, description="Se True, retorna só itens com score >= mínimo de notificação"
    )
    limite: int = Field(50, ge=1, le=500)
    offset: int = Field(0, ge=0)
