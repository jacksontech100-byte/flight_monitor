"""Endpoints CRUD de rotas monitoradas."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.schemas.rota import RotaCreate, RotaOut, RotaUpdate
from app.services import rota_service

router = APIRouter()


@router.get("/", response_model=list[RotaOut], summary="Listar rotas monitoradas")
async def listar(
    apenas_ativas: bool = Query(True, description="Filtrar apenas rotas ativas"),
    session: AsyncSession = Depends(get_session),
):
    return await rota_service.listar_rotas(session, apenas_ativas)


@router.get("/{rota_id}", response_model=RotaOut, summary="Obter rota por ID")
async def obter(rota_id: int, session: AsyncSession = Depends(get_session)):
    rota = await rota_service.obter_rota(session, rota_id)
    if not rota:
        raise HTTPException(status_code=404, detail="Rota não encontrada")
    return rota


@router.post("/", response_model=RotaOut, status_code=201, summary="Criar rota monitorada")
async def criar(dados: RotaCreate, session: AsyncSession = Depends(get_session)):
    return await rota_service.criar_rota(session, dados)


@router.patch("/{rota_id}", response_model=RotaOut, summary="Atualizar rota")
async def atualizar(
    rota_id: int,
    dados: RotaUpdate,
    session: AsyncSession = Depends(get_session),
):
    rota = await rota_service.atualizar_rota(session, rota_id, dados)
    if not rota:
        raise HTTPException(status_code=404, detail="Rota não encontrada")
    return rota


@router.delete("/{rota_id}", status_code=204, summary="Deletar rota")
async def deletar(rota_id: int, session: AsyncSession = Depends(get_session)):
    ok = await rota_service.deletar_rota(session, rota_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Rota não encontrada")
