"""Endpoints para consultar ofertas de hotel e oportunidades."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.schemas.hotel import HotelFiltro, HotelOut
from app.services import hotel_service

router = APIRouter()


@router.get("/", response_model=list[HotelOut], summary="Listar ofertas de hotel")
async def listar(
    cidade: str | None = Query(None, max_length=120),
    nome_hotel: str | None = None,
    check_in_min: date | None = None,
    check_in_max: date | None = None,
    preco_diaria_max: Decimal | None = Query(None, ge=0),
    estrelas_min: Decimal | None = Query(None, ge=0, le=5),
    apenas_oportunidades: bool = False,
    fonte: str | None = None,
    limite: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
):
    filtro = HotelFiltro(
        cidade=cidade,
        nome_hotel=nome_hotel,
        check_in_min=check_in_min,
        check_in_max=check_in_max,
        preco_diaria_max=preco_diaria_max,
        estrelas_min=estrelas_min,
        apenas_oportunidades=apenas_oportunidades,
        fonte=fonte,
        limite=limite,
        offset=offset,
    )
    return await hotel_service.listar_ofertas(session, filtro)


@router.get("/oportunidades", response_model=list[HotelOut], summary="Oportunidades de hotel recentes")
async def oportunidades(
    limite: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    return await hotel_service.obter_oportunidades_recentes(session, limite)
