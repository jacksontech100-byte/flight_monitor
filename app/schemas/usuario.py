"""Schemas Pydantic para Usuários."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class UsuarioBase(BaseModel):
    nome: str | None = None
    telegram_id: str | None = None
    whatsapp_id: str | None = None
    email: EmailStr | None = None


class UsuarioCreate(UsuarioBase):
    pass


class UsuarioUpdate(UsuarioBase):
    ativo: bool | None = None
    telegram_user_id: str | None = None
    whatsapp_number: str | None = None
    notificar_email: bool | None = None
    notificar_whatsapp: bool | None = None
    notificar_telegram: bool | None = None
    apenas_promocoes: bool | None = None


class UsuarioOut(UsuarioBase):
    id: int
    ativo: bool
    criado_em: datetime
    telegram_user_id: str | None = None
    whatsapp_number: str | None = None
    notificar_email: bool = True
    notificar_whatsapp: bool = False
    notificar_telegram: bool = False
    apenas_promocoes: bool = False

    model_config = {"from_attributes": True}


# ── Auth schemas ────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    nome: str = Field(..., min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(..., min_length=6)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class ProfileUpdate(BaseModel):
    nome: str | None = None
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=6)
    telegram_user_id: str | None = None
    whatsapp_number: str | None = None
    notificar_email: bool | None = None
    notificar_whatsapp: bool | None = None
    notificar_telegram: bool | None = None
    apenas_promocoes: bool | None = None
