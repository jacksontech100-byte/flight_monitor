"""Serviço para ofertas de hotel — busca, persistência e detecção de promoções.

A comparação histórica usa a **diária** (`preco_diaria`) do mesmo hotel na
mesma cidade — assim estadias de durações diferentes ficam comparáveis.
"""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.hotel import OfertaHotel
from app.schemas.hotel import HotelFiltro

logger = logging.getLogger(__name__)
settings = get_settings()


async def listar_ofertas(
    session: AsyncSession, filtro: HotelFiltro
) -> Sequence[OfertaHotel]:
    stmt = select(OfertaHotel)

    if filtro.cidade:
        stmt = stmt.where(OfertaHotel.cidade.ilike(f"%{filtro.cidade}%"))
    if filtro.nome_hotel:
        stmt = stmt.where(OfertaHotel.nome_hotel.ilike(f"%{filtro.nome_hotel}%"))
    if filtro.check_in_min:
        stmt = stmt.where(OfertaHotel.check_in >= filtro.check_in_min)
    if filtro.check_in_max:
        stmt = stmt.where(OfertaHotel.check_in <= filtro.check_in_max)
    if filtro.preco_diaria_max:
        stmt = stmt.where(OfertaHotel.preco_diaria <= filtro.preco_diaria_max)
    if filtro.estrelas_min:
        stmt = stmt.where(OfertaHotel.estrelas >= filtro.estrelas_min)
    if filtro.apenas_oportunidades:
        stmt = stmt.where(OfertaHotel.eh_oportunidade.is_(True))
    if filtro.fonte:
        stmt = stmt.where(OfertaHotel.fonte.ilike(f"%{filtro.fonte}%"))

    stmt = (
        stmt.order_by(OfertaHotel.preco_diaria.asc())
        .offset(filtro.offset)
        .limit(filtro.limite)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def obter_diaria_media(
    session: AsyncSession,
    nome_hotel: str,
    cidade: str,
    limite: int = 50,
) -> Decimal | None:
    """Diária média das últimas `limite` ofertas do mesmo hotel/cidade."""
    subq = (
        select(OfertaHotel.preco_diaria)
        .where(OfertaHotel.nome_hotel == nome_hotel, OfertaHotel.cidade == cidade)
        .order_by(OfertaHotel.data_busca.desc())
        .limit(limite)
        .subquery()
    )
    result = await session.execute(select(func.avg(subq.c.preco_diaria)))
    avg = result.scalar()
    return Decimal(str(avg)) if avg else None


async def obter_historico_diarias(
    session: AsyncSession,
    nome_hotel: str,
    cidade: str,
    limite: int = 100,
) -> list[float]:
    """Diárias das últimas buscas do hotel, em ordem cronológica."""
    subq = (
        select(OfertaHotel.preco_diaria, OfertaHotel.data_busca)
        .where(OfertaHotel.nome_hotel == nome_hotel, OfertaHotel.cidade == cidade)
        .order_by(OfertaHotel.data_busca.desc())
        .limit(limite)
        .subquery()
    )
    stmt = select(subq.c.preco_diaria).order_by(subq.c.data_busca.asc())
    result = await session.execute(stmt)
    return [float(p) for p in result.scalars().all()]


async def salvar_ofertas(
    session: AsyncSession,
    ofertas_raw: list[dict],
    destino_id: int | None = None,
) -> list[OfertaHotel]:
    """Persiste ofertas de hotel e marca oportunidades (diária abaixo da média).

    A flag `eh_oportunidade` é uma heurística rápida; a análise rica fica a
    cargo do agente (tabela `oportunidades`).
    """
    if not ofertas_raw:
        return []

    novas: list[OfertaHotel] = []
    for o in ofertas_raw:
        diaria = Decimal(str(o["preco_diaria"]))
        media = await obter_diaria_media(session, o["nome_hotel"], o["cidade"])

        eh_oportunidade = False
        if media and media > 0:
            desconto = ((media - diaria) / media) * 100
            eh_oportunidade = desconto >= settings.PROMO_THRESHOLD_PERCENT

        oferta = OfertaHotel(
            destino_id=destino_id,
            nome_hotel=o["nome_hotel"],
            cidade=o["cidade"],
            check_in=o["check_in"],
            check_out=o["check_out"],
            noites=o.get("noites", 1),
            hospedes=o.get("hospedes", 2),
            preco_total=Decimal(str(o["preco_total"])),
            preco_diaria=diaria,
            estrelas=o.get("estrelas"),
            avaliacao=o.get("avaliacao"),
            fonte=o.get("fonte", "booking"),
            url=o.get("url"),
            eh_oportunidade=eh_oportunidade,
        )
        session.add(oferta)
        novas.append(oferta)

    await session.flush()
    logger.info("Salvas %d ofertas de hotel (destino_id=%s)", len(novas), destino_id)
    return novas


async def obter_oportunidades_recentes(
    session: AsyncSession, limite: int = 20
) -> Sequence[OfertaHotel]:
    stmt = (
        select(OfertaHotel)
        .where(OfertaHotel.eh_oportunidade.is_(True))
        .order_by(OfertaHotel.data_busca.desc())
        .limit(limite)
    )
    result = await session.execute(stmt)
    return result.scalars().all()
