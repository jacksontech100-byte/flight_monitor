"""Serviço de Oportunidades — persiste e consulta as análises do agente."""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Sequence

from sqlalchemy import select, update as sa_update
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.schemas import ItemAnalise, ResultadoAnalise
from app.config import get_settings
from app.models.oportunidade import Oportunidade
from app.schemas.oportunidade import OportunidadeFiltro

logger = logging.getLogger(__name__)
settings = get_settings()


async def registrar(
    session: AsyncSession,
    item: ItemAnalise,
    resultado: ResultadoAnalise,
) -> Oportunidade:
    """Persiste o veredito do agente sobre um item."""
    oportunidade = Oportunidade(
        tipo=item.tipo,
        ref_id=item.ref_id,
        titulo=item.titulo,
        descricao=resultado.motivo_triagem,
        preco=Decimal(str(item.preco)),
        fonte=item.fonte,
        url=item.contexto.get("url"),
        score=resultado.score,
        classificacao=resultado.classificacao,
        justificativa=resultado.justificativa,
        estatisticas=resultado.estatisticas.to_dict(),
        provider=resultado.provider,
        modelo=resultado.modelo,
    )
    session.add(oportunidade)
    await session.flush()
    logger.info(
        "Oportunidade registrada: %s score=%d (%s)",
        oportunidade.titulo, oportunidade.score, oportunidade.classificacao,
    )
    return oportunidade


async def listar(
    session: AsyncSession,
    filtro: OportunidadeFiltro,
) -> Sequence[Oportunidade]:
    stmt = select(Oportunidade)

    if filtro.tipo:
        stmt = stmt.where(Oportunidade.tipo == filtro.tipo)
    if filtro.classificacao:
        stmt = stmt.where(Oportunidade.classificacao == filtro.classificacao)
    if filtro.busca:
        stmt = stmt.where(Oportunidade.titulo.ilike(f"%{filtro.busca}%"))

    score_min = filtro.score_min
    if filtro.apenas_oportunidades:
        score_min = max(score_min, settings.AGENT_MIN_SCORE)
    stmt = stmt.where(Oportunidade.score >= score_min)

    stmt = (
        stmt.order_by(Oportunidade.score.desc(), Oportunidade.criado_em.desc())
        .offset(filtro.offset)
        .limit(filtro.limite)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def obter(session: AsyncSession, oportunidade_id: int) -> Oportunidade | None:
    return await session.get(Oportunidade, oportunidade_id)


async def listar_nao_notificadas(
    session: AsyncSession,
    score_min: int | None = None,
) -> Sequence[Oportunidade]:
    """Oportunidades acima do score mínimo ainda não enviadas aos usuários."""
    minimo = settings.AGENT_MIN_SCORE if score_min is None else score_min
    stmt = (
        select(Oportunidade)
        .where(Oportunidade.notificada.is_(False), Oportunidade.score >= minimo)
        .order_by(Oportunidade.score.desc())
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def marcar_notificadas(session: AsyncSession, ids: list[int]) -> None:
    if not ids:
        return
    await session.execute(
        sa_update(Oportunidade).where(Oportunidade.id.in_(ids)).values(notificada=True)
    )


async def contar(session: AsyncSession) -> int:
    from sqlalchemy import func

    result = await session.execute(select(func.count(Oportunidade.id)))
    return int(result.scalar() or 0)
