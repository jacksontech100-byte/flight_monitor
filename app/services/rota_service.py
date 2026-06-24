"""Serviço de CRUD para rotas monitoradas."""

from __future__ import annotations

import logging
from typing import Sequence

from sqlalchemy import select, update as sa_update, delete as sa_delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.rota import RotaMonitorada
from app.schemas.rota import RotaCreate, RotaUpdate

logger = logging.getLogger(__name__)


async def listar_rotas(session: AsyncSession, apenas_ativas: bool = True) -> Sequence[RotaMonitorada]:
    stmt = select(RotaMonitorada)
    if apenas_ativas:
        stmt = stmt.where(RotaMonitorada.ativa.is_(True))
    stmt = stmt.order_by(RotaMonitorada.criado_em.desc())
    result = await session.execute(stmt)
    return result.scalars().all()


async def obter_rota(session: AsyncSession, rota_id: int) -> RotaMonitorada | None:
    return await session.get(RotaMonitorada, rota_id)


async def criar_rota(session: AsyncSession, dados: RotaCreate) -> RotaMonitorada:
    rota = RotaMonitorada(**dados.model_dump())
    session.add(rota)
    await session.flush()
    await session.refresh(rota)
    logger.info("Rota criada: %s", rota)
    return rota


async def atualizar_rota(session: AsyncSession, rota_id: int, dados: RotaUpdate) -> RotaMonitorada | None:
    valores = dados.model_dump(exclude_unset=True)
    if not valores:
        return await obter_rota(session, rota_id)

    await session.execute(
        sa_update(RotaMonitorada)
        .where(RotaMonitorada.id == rota_id)
        .values(**valores)
    )
    await session.flush()
    return await obter_rota(session, rota_id)


async def deletar_rota(session: AsyncSession, rota_id: int) -> bool:
    result = await session.execute(
        sa_delete(RotaMonitorada).where(RotaMonitorada.id == rota_id)
    )
    return result.rowcount > 0
