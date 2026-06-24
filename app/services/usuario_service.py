"""Serviço CRUD de Usuários."""

from __future__ import annotations

import logging
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.usuario import Usuario
from app.schemas.usuario import UsuarioCreate, UsuarioUpdate

logger = logging.getLogger(__name__)


async def listar_usuarios(session: AsyncSession, apenas_ativos: bool = True) -> Sequence[Usuario]:
    stmt = select(Usuario)
    if apenas_ativos:
        stmt = stmt.where(Usuario.ativo.is_(True))
    result = await session.execute(stmt)
    return result.scalars().all()


async def obter_usuario(session: AsyncSession, user_id: int) -> Usuario | None:
    return await session.get(Usuario, user_id)


async def obter_por_telegram(session: AsyncSession, telegram_id: str) -> Usuario | None:
    stmt = select(Usuario).where(Usuario.telegram_id == telegram_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def obter_por_whatsapp(session: AsyncSession, whatsapp_id: str) -> Usuario | None:
    stmt = select(Usuario).where(Usuario.whatsapp_id == whatsapp_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def criar_usuario(session: AsyncSession, dados: UsuarioCreate) -> Usuario:
    user = Usuario(**dados.model_dump(exclude_unset=True))
    session.add(user)
    await session.flush()
    await session.refresh(user)
    logger.info("Usuário criado: %s", user)
    return user


async def atualizar_usuario(session: AsyncSession, user_id: int, dados: UsuarioUpdate) -> Usuario | None:
    user = await obter_usuario(session, user_id)
    if not user:
        return None
    for k, v in dados.model_dump(exclude_unset=True).items():
        setattr(user, k, v)
    await session.flush()
    await session.refresh(user)
    return user
