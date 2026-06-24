"""Serviço para passagens – busca, detecção de promoções, persistência."""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Sequence

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.passagem import Passagem
from app.schemas.passagem import PassagemFiltro

logger = logging.getLogger(__name__)
settings = get_settings()


async def listar_passagens(
    session: AsyncSession,
    filtro: PassagemFiltro,
) -> Sequence[Passagem]:
    stmt = select(Passagem)

    if filtro.origem:
        stmt = stmt.where(Passagem.origem == filtro.origem.upper())
    if filtro.destino:
        stmt = stmt.where(Passagem.destino == filtro.destino.upper())
    if filtro.data_min:
        stmt = stmt.where(Passagem.data_partida >= filtro.data_min)
    if filtro.data_max:
        stmt = stmt.where(Passagem.data_partida <= filtro.data_max)
    if filtro.preco_max:
        stmt = stmt.where(Passagem.preco <= filtro.preco_max)
    if filtro.apenas_promocoes:
        stmt = stmt.where(Passagem.eh_promocao.is_(True))
    if filtro.companhia:
        stmt = stmt.where(Passagem.companhia.ilike(f"%{filtro.companhia}%"))

    stmt = stmt.order_by(Passagem.preco.asc()).offset(filtro.offset).limit(filtro.limite)

    result = await session.execute(stmt)
    return result.scalars().all()


async def obter_preco_medio(
    session: AsyncSession,
    origem: str,
    destino: str,
    limite: int = 50,
) -> Decimal | None:
    """Calcula o preço médio das últimas `limite` passagens dessa rota.

    Usa uma subconsulta para selecionar primeiro as N últimas passagens e só
    então tirar a média — aplicar `.limit()` direto sobre `func.avg()` não
    funciona, pois a agregação já colapsa o resultado em uma única linha.
    """
    subq = (
        select(Passagem.preco)
        .where(Passagem.origem == origem, Passagem.destino == destino)
        .order_by(Passagem.data_busca.desc())
        .limit(limite)
        .subquery()
    )
    result = await session.execute(select(func.avg(subq.c.preco)))
    avg = result.scalar()
    return Decimal(str(avg)) if avg else None


async def obter_historico_precos(
    session: AsyncSession,
    origem: str,
    destino: str,
    limite: int = 100,
) -> list[float]:
    """Retorna os preços das últimas `limite` buscas dessa rota, do mais
    antigo para o mais recente (ordem cronológica para análise de tendência)."""
    subq = (
        select(Passagem.preco, Passagem.data_busca)
        .where(Passagem.origem == origem, Passagem.destino == destino)
        .order_by(Passagem.data_busca.desc())
        .limit(limite)
        .subquery()
    )
    stmt = select(subq.c.preco).order_by(subq.c.data_busca.asc())
    result = await session.execute(stmt)
    return [float(p) for p in result.scalars().all()]


async def salvar_passagens(
    session: AsyncSession,
    passagens_raw: list[dict],
    rota_id: int | None = None,
) -> list[Passagem]:
    """Persiste lista de passagens e marca promoções.

    `rota_id` é opcional: buscas originadas de agendamentos de usuário não
    estão vinculadas a uma rota monitorada.
    """
    if not passagens_raw:
        return []

    origem = passagens_raw[0].get("origem", "")
    destino = passagens_raw[0].get("destino", "")
    preco_medio = await obter_preco_medio(session, origem, destino)

    novas: list[Passagem] = []
    for p in passagens_raw:
        preco = Decimal(str(p["preco"]))
        eh_promo = False
        if preco_medio and preco_medio > 0:
            desconto = ((preco_medio - preco) / preco_medio) * 100
            eh_promo = desconto >= settings.PROMO_THRESHOLD_PERCENT

        passagem = Passagem(
            rota_id=rota_id,
            origem=p.get("origem", origem),
            destino=p.get("destino", destino),
            data_partida=p["data_partida"],
            horario=p.get("horario"),
            companhia=p.get("companhia", "Desconhecida"),
            preco=preco,
            url=p.get("url"),
            fonte=p.get("fonte", "google_flights"),
            eh_promocao=eh_promo,
        )
        session.add(passagem)
        novas.append(passagem)

    await session.flush()
    logger.info("Salvas %d passagens (rota_id=%d)", len(novas), rota_id)
    return novas


async def obter_promocoes_recentes(
    session: AsyncSession,
    limite: int = 20,
) -> Sequence[Passagem]:
    stmt = (
        select(Passagem)
        .where(Passagem.eh_promocao.is_(True))
        .order_by(Passagem.data_busca.desc())
        .limit(limite)
    )
    result = await session.execute(stmt)
    return result.scalars().all()
