"""Modelo: Agendamentos de busca de passagens por usuário."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Agendamento(Base):
    __tablename__ = "agendamentos"

    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    origem: Mapped[str] = mapped_column(String(3), nullable=False, comment="IATA origem")
    destino: Mapped[str] = mapped_column(String(3), nullable=False, comment="IATA destino")
    data_ida: Mapped[date] = mapped_column(Date, nullable=False)
    data_volta: Mapped[date | None] = mapped_column(Date, nullable=True)
    preco_maximo: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    frequencia: Mapped[int] = mapped_column(
        Integer, default=180, server_default="180",
        comment="Frequência em minutos (mínimo 180 = 3h, múltiplos de 3h)",
    )
    tipo: Mapped[str] = mapped_column(
        String(20), default="recorrente", server_default="'recorrente'",
        comment="imediato ou recorrente",
    )
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    proxima_execucao: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relacionamento
    usuario: Mapped["Usuario"] = relationship(back_populates="agendamentos", lazy="selectin")  # type: ignore[name-defined]

    def __repr__(self) -> str:
        return f"<Agendamento {self.id} {self.origem}→{self.destino}>"
