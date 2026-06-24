"""Modelo: Destinos de hotel monitorados.

Equivalente, no domínio de hospedagem, à `RotaMonitorada` dos voos.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, List

from sqlalchemy import Boolean, Date, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.hotel import OfertaHotel


class DestinoMonitorado(Base):
    __tablename__ = "destinos_monitorados"

    cidade: Mapped[str] = mapped_column(
        String(120), nullable=False, index=True, comment="Cidade/destino da hospedagem"
    )
    pais: Mapped[str] = mapped_column(String(60), nullable=False, default="Brasil", server_default="Brasil")
    check_in_inicio: Mapped[date] = mapped_column(Date, nullable=False, comment="Início da janela de check-in")
    check_in_fim: Mapped[date] = mapped_column(Date, nullable=False, comment="Fim da janela de check-in")
    noites: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    hospedes: Mapped[int] = mapped_column(Integer, nullable=False, default=2, server_default="2")
    preco_max_diaria: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True, comment="Diária-teto para alertas (R$)"
    )
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    # Relacionamento
    ofertas: Mapped[List["OfertaHotel"]] = relationship(
        back_populates="destino", cascade="all, delete-orphan", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<Destino {self.cidade} ({self.check_in_inicio} a {self.check_in_fim})>"
