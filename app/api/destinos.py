"""Endpoints CRUD de destinos de hotel monitorados."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.schemas.destino import DestinoCreate, DestinoOut, DestinoUpdate
from app.services import destino_service

router = APIRouter()


@router.get("/", response_model=list[DestinoOut], summary="Listar destinos monitorados")
async def listar(
    apenas_ativos: bool = Query(True, description="Filtrar apenas destinos ativos"),
    session: AsyncSession = Depends(get_session),
):
    return await destino_service.listar_destinos(session, apenas_ativos)


@router.get("/{destino_id}", response_model=DestinoOut, summary="Obter destino por ID")
async def obter(destino_id: int, session: AsyncSession = Depends(get_session)):
    destino = await destino_service.obter_destino(session, destino_id)
    if not destino:
        raise HTTPException(status_code=404, detail="Destino não encontrado")
    return destino


@router.post("/", response_model=DestinoOut, status_code=201, summary="Criar destino monitorado")
async def criar(dados: DestinoCreate, session: AsyncSession = Depends(get_session)):
    destino = await destino_service.criar_destino(session, dados)

    # Dispara busca de hotéis em background. Falha silenciosa quando o
    # worker Taskiq não está rodando (dev sem Redis) — a busca recorrente
    # `buscar_hoteis_todos_destinos` ainda pega o destino na próxima janela.
    try:
        from app.workers.tasks import buscar_hoteis_destino_especifico
        await buscar_hoteis_destino_especifico.kiq(destino.id)
    except Exception:
        pass

    return destino


@router.patch("/{destino_id}", response_model=DestinoOut, summary="Atualizar destino")
async def atualizar(
    destino_id: int,
    dados: DestinoUpdate,
    session: AsyncSession = Depends(get_session),
):
    destino = await destino_service.atualizar_destino(session, destino_id, dados)
    if not destino:
        raise HTTPException(status_code=404, detail="Destino não encontrado")
    return destino


@router.delete("/{destino_id}", status_code=204, summary="Deletar destino")
async def deletar(destino_id: int, session: AsyncSession = Depends(get_session)):
    ok = await destino_service.deletar_destino(session, destino_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Destino não encontrado")
