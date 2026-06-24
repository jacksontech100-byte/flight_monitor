"""Estruturas de entrada/saída do agente de oportunidades."""

from __future__ import annotations

from dataclasses import dataclass, field

from pydantic import BaseModel, Field

from app.agent.analisador import Estatisticas

# Classificações possíveis devolvidas pelo agente, da melhor para a pior.
CLASSIFICACOES: tuple[str, ...] = ("imperdivel", "boa", "razoavel", "ignorar")


class AnaliseSaida(BaseModel):
    """Saída estruturada que o agente Agno deve produzir.

    É passada ao `Agent` do Agno como `output_schema`, garantindo que o LLM
    devolva um objeto válido em vez de texto livre.
    """

    score: int = Field(..., ge=0, le=100, description="Atratividade da oportunidade (0–100)")
    classificacao: str = Field(
        ..., description="Uma de: imperdivel, boa, razoavel, ignorar"
    )
    justificativa: str = Field(
        ..., description="2 a 3 frases em português explicando a recomendação"
    )


@dataclass
class ItemAnalise:
    """Item submetido ao agente — uma passagem ou uma oferta de hotel."""

    tipo: str                       # "passagem" | "hotel"
    titulo: str                     # ex.: "GRU → SSA 12/06/2026"
    preco: float
    fonte: str
    contexto: dict = field(default_factory=dict)  # antecedência, companhia/hotel...
    ref_id: int | None = None       # id da passagem/oferta no banco


@dataclass
class ResultadoAnalise:
    """Veredito final do agente para um item."""

    eh_oportunidade: bool
    score: int                      # 0–100
    classificacao: str              # imperdivel | boa | razoavel | ignorar
    justificativa: str
    estatisticas: Estatisticas
    provider: str                   # provider usado ("estatistico" no fallback)
    modelo: str
    motivo_triagem: str

    def to_dict(self) -> dict:
        return {
            "eh_oportunidade": self.eh_oportunidade,
            "score": self.score,
            "classificacao": self.classificacao,
            "justificativa": self.justificativa,
            "estatisticas": self.estatisticas.to_dict(),
            "provider": self.provider,
            "modelo": self.modelo,
            "motivo_triagem": self.motivo_triagem,
        }
