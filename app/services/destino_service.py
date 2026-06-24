"""Serviço de CRUD para destinos de hotel monitorados."""

from __future__ import annotations

import logging
from typing import Sequence

from sqlalchemy import delete as sa_delete, select, update as sa_update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.destino import DestinoMonitorado
from app.schemas.destino import DestinoCreate, DestinoUpdate

logger = logging.getLogger(__name__)


async def listar_destinos(
    session: AsyncSession, apenas_ativos: bool = True
) -> Sequence[DestinoMonitorado]:
    stmt = select(DestinoMonitorado)
    if apenas_ativos:
        stmt = stmt.where(DestinoMonitorado.ativo.is_(True))
    stmt = stmt.order_by(DestinoMonitorado.criado_em.desc())
    result = await session.execute(stmt)
    return result.scalars().all()


async def obter_destino(session: AsyncSession, destino_id: int) -> DestinoMonitorado | None:
    return await session.get(DestinoMonitorado, destino_id)


async def criar_destino(session: AsyncSession, dados: DestinoCreate) -> DestinoMonitorado:
    destino = DestinoMonitorado(**dados.model_dump())
    session.add(destino)
    await session.flush()
    await session.refresh(destino)
    logger.info("Destino criado: %s", destino)
    return destino


async def atualizar_destino(
    session: AsyncSession, destino_id: int, dados: DestinoUpdate
) -> DestinoMonitorado | None:
    valores = dados.model_dump(exclude_unset=True)
    if not valores:
        return await obter_destino(session, destino_id)
    await session.execute(
        sa_update(DestinoMonitorado)
        .where(DestinoMonitorado.id == destino_id)
        .values(**valores)
    )
    await session.flush()
    return await obter_destino(session, destino_id)


async def deletar_destino(session: AsyncSession, destino_id: int) -> bool:
    result = await session.execute(
        sa_delete(DestinoMonitorado).where(DestinoMonitorado.id == destino_id)
    )
    return result.rowcount > 0
