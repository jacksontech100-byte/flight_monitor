"""Modelo: Passagens encontradas."""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    Time,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.rota import RotaMonitorada


class Passagem(Base):
    __tablename__ = "passagens"

    rota_id: Mapped[int | None] = mapped_column(
        ForeignKey("rotas_monitoradas.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="Rota monitorada de origem; nulo quando a busca veio de um agendamento",
    )
    origem: Mapped[str] = mapped_column(String(3), nullable=False)
    destino: Mapped[str] = mapped_column(String(3), nullable=False)
    data_partida: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    horario: Mapped[time | None] = mapped_column(Time, nullable=True)
    companhia: Mapped[str] = mapped_column(String(100), nullable=False)
    preco: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, index=True)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    fonte: Mapped[str] = mapped_column(String(50), nullable=False, default="google_flights", comment="De qual site/API veio")
    data_busca: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), comment="Quando a busca foi feita"
    )
    eh_promocao: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", comment="Se o preço está abaixo da média"
    )

    # Relacionamento
    rota: Mapped["RotaMonitorada | None"] = relationship(back_populates="passagens")

    def __repr__(self) -> str:
        return f"<Passagem {self.origem}→{self.destino} R${self.preco} ({self.companhia})>"
