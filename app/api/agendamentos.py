"""Endpoints CRUD de Agendamentos (API + HTMX)."""

from __future__ import annotations

import math
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.dependencies import get_current_user
from app.models.agendamento import Agendamento
from app.models.usuario import Usuario
from app.schemas.agendamento import AgendamentoCreate, AgendamentoOut, AgendamentoUpdate

router = APIRouter()


@router.get("/", response_model=list[AgendamentoOut], summary="Listar agendamentos do usuário")
async def listar(
    page: int = Query(1, ge=1),
    per_page: int = Query(10, ge=1, le=50),
    ativo: bool | None = None,
    user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    stmt = select(Agendamento).where(Agendamento.user_id == user.id)
    if ativo is not None:
        stmt = stmt.where(Agendamento.ativo == ativo)
    stmt = stmt.order_by(Agendamento.criado_em.desc())
    stmt = stmt.offset((page - 1) * per_page).limit(per_page)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.get("/count", summary="Total de agendamentos")
async def count(
    ativo: bool | None = None,
    user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    stmt = select(func.count(Agendamento.id)).where(Agendamento.user_id == user.id)
    if ativo is not None:
        stmt = stmt.where(Agendamento.ativo == ativo)
    result = await session.execute(stmt)
    total = result.scalar() or 0
    return {"total": total}


@router.get("/{agendamento_id}", response_model=AgendamentoOut, summary="Obter agendamento")
async def obter(
    agendamento_id: int,
    user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    ag = await session.get(Agendamento, agendamento_id)
    if not ag or ag.user_id != user.id:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")
    return ag


@router.post("/", response_model=AgendamentoOut, status_code=201, summary="Criar agendamento")
async def criar(
    dados: AgendamentoCreate,
    user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    ag = Agendamento(
        user_id=user.id,
        **dados.model_dump(),
    )
    if dados.tipo == "recorrente":
        ag.proxima_execucao = datetime.now(timezone.utc)
    session.add(ag)
    await session.flush()
    await session.refresh(ag)

    # Se tipo imediato, disparar busca agora
    if dados.tipo == "imediato":
        try:
            from app.workers.tasks import buscar_agendamento_especifico
            await buscar_agendamento_especifico.kiq(ag.id)
        except Exception:
            pass  # Worker pode não estar rodando

    return ag


@router.put("/{agendamento_id}", response_model=AgendamentoOut, summary="Atualizar agendamento")
async def atualizar(
    agendamento_id: int,
    dados: AgendamentoUpdate,
    user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    ag = await session.get(Agendamento, agendamento_id)
    if not ag or ag.user_id != user.id:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")
    for k, v in dados.model_dump(exclude_unset=True).items():
        setattr(ag, k, v)
    await session.flush()
    await session.refresh(ag)
    return ag


@router.delete("/{agendamento_id}", summary="Excluir agendamento")
async def excluir(
    agendamento_id: int,
    user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    ag = await session.get(Agendamento, agendamento_id)
    if not ag or ag.user_id != user.id:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")
    await session.delete(ag)
    await session.flush()
    return {"detail": "Agendamento excluído"}


@router.post("/{agendamento_id}/buscar", summary="Disparar busca imediata para o agendamento")
async def buscar_agora(
    agendamento_id: int,
    user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Enfileira `buscar_agendamento_especifico` para este agendamento.

    Pré-condição: worker Taskiq rodando. Sem worker, .kiq() falha e
    devolvemos 503 para o frontend exibir uma mensagem clara.
    """
    ag = await session.get(Agendamento, agendamento_id)
    if not ag or ag.user_id != user.id:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")

    from app.workers.tasks import buscar_agendamento_especifico
    try:
        await buscar_agendamento_especifico.kiq(ag.id)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Falha ao enfileirar busca: {exc}",
        )
    return {"detail": "Busca enfileirada", "agendamento_id": ag.id}
