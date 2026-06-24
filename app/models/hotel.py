"""Modelo: Ofertas de hotel encontradas.

Equivalente, no domínio de hospedagem, à `Passagem` dos voos.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.destino import DestinoMonitorado


class OfertaHotel(Base):
    __tablename__ = "ofertas_hotel"

    destino_id: Mapped[int | None] = mapped_column(
        ForeignKey("destinos_monitorados.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="Destino monitorado de origem; nulo se a busca foi avulsa",
    )
    nome_hotel: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    cidade: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    check_in: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    check_out: Mapped[date] = mapped_column(Date, nullable=False)
    noites: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    hospedes: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    preco_total: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, index=True)
    preco_diaria: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, index=True)
    estrelas: Mapped[Decimal | None] = mapped_column(Numeric(2, 1), nullable=True, comment="Categoria 0–5")
    avaliacao: Mapped[Decimal | None] = mapped_column(Numeric(3, 1), nullable=True, comment="Nota de hóspedes 0–10")
    fonte: Mapped[str] = mapped_column(String(50), nullable=False, default="booking")
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    data_busca: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), comment="Quando a busca foi feita"
    )
    eh_oportunidade: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false",
        comment="Se a diária está abaixo da média histórica",
    )

    # Relacionamento
    destino: Mapped["DestinoMonitorado | None"] = relationship(back_populates="ofertas")

    def __repr__(self) -> str:
        return f"<OfertaHotel {self.nome_hotel} ({self.cidade}) R${self.preco_diaria}/noite>"
