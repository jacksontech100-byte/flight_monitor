"""Endpoints CRUD de Usuários."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.schemas.usuario import UsuarioCreate, UsuarioOut, UsuarioUpdate
from app.services import usuario_service

router = APIRouter()


@router.get("/", response_model=list[UsuarioOut], summary="Listar usuários")
async def listar(session: AsyncSession = Depends(get_session)):
    return await usuario_service.listar_usuarios(session)


@router.get("/{user_id}", response_model=UsuarioOut, summary="Obter usuário")
async def obter(user_id: int, session: AsyncSession = Depends(get_session)):
    user = await usuario_service.obter_usuario(session, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    return user


@router.post("/", response_model=UsuarioOut, status_code=201, summary="Criar usuário")
async def criar(dados: UsuarioCreate, session: AsyncSession = Depends(get_session)):
    return await usuario_service.criar_usuario(session, dados)


@router.patch("/{user_id}", response_model=UsuarioOut, summary="Atualizar usuário")
async def atualizar(
    user_id: int,
    dados: UsuarioUpdate,
    session: AsyncSession = Depends(get_session),
):
    user = await usuario_service.atualizar_usuario(session, user_id, dados)
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    return user
