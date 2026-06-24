"""Endpoints para consultar passagens e promoções."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.schemas.passagem import PassagemFiltro, PassagemOut
from app.services import passagem_service

router = APIRouter()


@router.get("/", response_model=list[PassagemOut], summary="Listar passagens")
async def listar(
    origem: str | None = Query(None, min_length=3, max_length=3),
    destino: str | None = Query(None, min_length=3, max_length=3),
    data_min: date | None = None,
    data_max: date | None = None,
    preco_max: Decimal | None = Query(None, ge=0),
    apenas_promocoes: bool = False,
    companhia: str | None = None,
    limite: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
):
    filtro = PassagemFiltro(
        origem=origem,
        destino=destino,
        data_min=data_min,
        data_max=data_max,
        preco_max=preco_max,
        apenas_promocoes=apenas_promocoes,
        companhia=companhia,
        limite=limite,
        offset=offset,
    )
    return await passagem_service.listar_passagens(session, filtro)


@router.get("/promocoes", response_model=list[PassagemOut], summary="Promoções recentes")
async def promocoes(
    limite: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    return await passagem_service.obter_promocoes_recentes(session, limite)
