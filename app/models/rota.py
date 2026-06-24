"""Modelo: Rotas monitoradas."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, List

from sqlalchemy import Boolean, Date, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.passagem import Passagem


class RotaMonitorada(Base):
    __tablename__ = "rotas_monitoradas"

    origem: Mapped[str] = mapped_column(String(3), nullable=False, index=True, comment="Código IATA do aeroporto de origem")
    destino: Mapped[str] = mapped_column(String(3), nullable=False, index=True, comment="Código IATA do aeroporto de destino")
    data_inicio: Mapped[date] = mapped_column(Date, nullable=False, comment="Data inicial da janela de busca")
    data_fim: Mapped[date] = mapped_column(Date, nullable=False, comment="Data final da janela de busca")
    preco_maximo: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True, comment="Preço-teto para alertas (R$)")
    ativa: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", comment="Se a rota está sendo monitorada")

    # Relacionamento
    passagens: Mapped[List["Passagem"]] = relationship(
        back_populates="rota", cascade="all, delete-orphan", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<Rota {self.origem}→{self.destino} ({self.data_inicio} a {self.data_fim})>"
