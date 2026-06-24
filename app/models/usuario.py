"""Modelo: Usuários para autenticação e notificações."""

from __future__ import annotations

from typing import TYPE_CHECKING, List

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.agendamento import Agendamento


class Usuario(Base):
    __tablename__ = "usuarios"

    nome: Mapped[str | None] = mapped_column(String(200), nullable=True)
    email: Mapped[str | None] = mapped_column(String(254), nullable=True, unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    # Identificadores de canais
    telegram_id: Mapped[str | None] = mapped_column(String(50), nullable=True, unique=True, index=True)
    telegram_user_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    whatsapp_id: Mapped[str | None] = mapped_column(String(50), nullable=True, unique=True, index=True)
    whatsapp_number: Mapped[str | None] = mapped_column(String(30), nullable=True)

    # Preferências de notificação
    notificar_email: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    notificar_whatsapp: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    notificar_telegram: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    apenas_promocoes: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    is_admin: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false",
        comment="Acesso ao painel de configuração",
    )

    # Relacionamento
    agendamentos: Mapped[List["Agendamento"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan", lazy="selectin"
    )

    def __repr__(self) -> str:
        ident = self.email or self.telegram_id or self.whatsapp_id or "?"
        return f"<Usuario {self.id} – {ident}>"
