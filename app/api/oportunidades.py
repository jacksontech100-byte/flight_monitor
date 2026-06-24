"""Endpoints para consultar as oportunidades analisadas pelo agente."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.schemas.oportunidade import OportunidadeFiltro, OportunidadeOut
from app.services import oportunidade_service

router = APIRouter()


@router.get("/", response_model=list[OportunidadeOut], summary="Listar oportunidades")
async def listar(
    tipo: str | None = Query(None, pattern="^(passagem|hotel)$"),
    classificacao: str | None = Query(None, pattern="^(imperdivel|boa|razoavel|ignorar)$"),
    busca: str | None = Query(None, max_length=80),
    score_min: int = Query(0, ge=0, le=100),
    apenas_oportunidades: bool = False,
    limite: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
):
    filtro = OportunidadeFiltro(
        tipo=tipo,
        classificacao=classificacao,
        busca=busca,
        score_min=score_min,
        apenas_oportunidades=apenas_oportunidades,
        limite=limite,
        offset=offset,
    )
    return await oportunidade_service.listar(session, filtro)


@router.get("/{oportunidade_id}", response_model=OportunidadeOut, summary="Detalhe da oportunidade")
async def obter(oportunidade_id: int, session: AsyncSession = Depends(get_session)):
    oportunidade = await oportunidade_service.obter(session, oportunidade_id)
    if not oportunidade:
        raise HTTPException(status_code=404, detail="Oportunidade não encontrada")
    return oportunidade
