"""Schemas para webhooks de Telegram e WhatsApp."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


# ── Telegram (formato simplificado) ────────────────────────────────
class TelegramChat(BaseModel):
    id: int
    type: str = "private"


class TelegramMessage(BaseModel):
    message_id: int
    chat: TelegramChat
    text: str | None = None


class TelegramUpdate(BaseModel):
    update_id: int
    message: TelegramMessage | None = None


# ── WhatsApp (formato Meta Cloud API simplificado) ─────────────────
class WhatsAppMessage(BaseModel):
    """Payload genérico – adaptar conforme provedor (Meta, Evolution, Z-API)."""
    object: str | None = None
    entry: list[dict[str, Any]] | None = None
    # Campos extras para provedores alternativos
    event: str | None = None
    data: dict[str, Any] | None = None
