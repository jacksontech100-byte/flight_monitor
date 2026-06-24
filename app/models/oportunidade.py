"""Modelo: Oportunidades analisadas pelo agente.

Uma oportunidade é o veredito do agente sobre um item (passagem ou hotel).
A referência ao item é polimórfica (`tipo` + `ref_id`), por isso não há FK
estrita — assim a tabela cobre os dois domínios sem acoplamento.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import JSON, Boolean, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Oportunidade(Base):
    __tablename__ = "oportunidades"

    tipo: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True, comment="passagem ou hotel"
    )
    ref_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, index=True, comment="id da passagem/oferta analisada"
    )
    titulo: Mapped[str] = mapped_column(String(255), nullable=False)
    descricao: Mapped[str | None] = mapped_column(Text, nullable=True)
    preco: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    fonte: Mapped[str] = mapped_column(String(50), nullable=False, default="-")
    url: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Veredito do agente
    score: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    classificacao: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True,
        comment="imperdivel | boa | razoavel | ignorar",
    )
    justificativa: Mapped[str] = mapped_column(Text, nullable=False, default="")
    estatisticas: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    # Procedência da análise
    provider: Mapped[str] = mapped_column(String(30), nullable=False, default="estatistico")
    modelo: Mapped[str] = mapped_column(String(60), nullable=False, default="-")

    notificada: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", index=True
    )

    def __repr__(self) -> str:
        return f"<Oportunidade {self.tipo} {self.titulo!r} score={self.score}>"
