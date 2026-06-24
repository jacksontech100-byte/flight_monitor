"""Serviço de autenticação – JWT + bcrypt."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.usuario import Usuario

logger = logging.getLogger(__name__)
settings = get_settings()


# ── Hashing ─────────────────────────────────────────────────────────

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


# ── JWT ─────────────────────────────────────────────────────────────

def create_access_token(user_id: int, extra: dict | None = None) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "type": "refresh",
        "iat": now,
        "exp": now + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        logger.debug("Token expirado")
        return None
    except jwt.InvalidTokenError as e:
        logger.debug("Token inválido: %s", e)
        return None


# ── DB helpers ──────────────────────────────────────────────────────

async def authenticate_user(session: AsyncSession, email: str, password: str) -> Usuario | None:
    stmt = select(Usuario).where(Usuario.email == email)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()
    if not user or not user.password_hash:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


async def get_user_by_email(session: AsyncSession, email: str) -> Usuario | None:
    stmt = select(Usuario).where(Usuario.email == email)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def register_user(session: AsyncSession, nome: str, email: str, password: str) -> Usuario:
    user = Usuario(
        nome=nome,
        email=email,
        password_hash=hash_password(password),
    )
    session.add(user)
    await session.flush()
    await session.refresh(user)
    logger.info("Novo usuário registrado: %s", user.email)
    return user
