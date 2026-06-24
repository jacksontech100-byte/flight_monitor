"""Router de autenticação – register, login, logout, refresh."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.dependencies import get_current_user
from app.models.usuario import Usuario
from app.schemas.usuario import (
    LoginRequest,
    ProfileUpdate,
    RegisterRequest,
    TokenResponse,
    UsuarioOut,
)
from app.services import auth_service

router = APIRouter()


@router.post("/register", response_model=UsuarioOut, status_code=201, summary="Registrar novo usuário")
async def register(dados: RegisterRequest, session: AsyncSession = Depends(get_session)):
    existing = await auth_service.get_user_by_email(session, dados.email)
    if existing:
        raise HTTPException(status_code=400, detail="E-mail já cadastrado")
    user = await auth_service.register_user(session, dados.nome, dados.email, dados.password)
    return user


@router.post("/login", response_model=TokenResponse, summary="Login")
async def login(dados: LoginRequest, response: Response, session: AsyncSession = Depends(get_session)):
    user = await auth_service.authenticate_user(session, dados.email, dados.password)
    if not user:
        raise HTTPException(status_code=401, detail="Credenciais inválidas")

    access_token = auth_service.create_access_token(user.id, {"email": user.email})
    refresh_token = auth_service.create_refresh_token(user.id)

    # Definir cookies HttpOnly
    response.set_cookie(
        "access_token", access_token,
        httponly=True, samesite="lax", max_age=1800, path="/",
    )
    response.set_cookie(
        "refresh_token", refresh_token,
        httponly=True, samesite="lax", max_age=7 * 24 * 3600, path="/",
    )
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/logout", summary="Logout")
async def logout(response: Response):
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/")
    return {"detail": "Logout realizado"}


@router.post("/refresh", response_model=TokenResponse, summary="Refresh token")
async def refresh(
    response: Response,
    session: AsyncSession = Depends(get_session),
    refresh_token: str | None = None,
):
    from fastapi import Cookie as CookieParam
    # Tentar ler do body ou cookie
    if not refresh_token:
        raise HTTPException(status_code=401, detail="Refresh token não fornecido")

    payload = auth_service.decode_token(refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Refresh token inválido")

    user_id = int(payload["sub"])
    user = await session.get(Usuario, user_id)
    if not user or not user.ativo:
        raise HTTPException(status_code=401, detail="Usuário não encontrado")

    new_access = auth_service.create_access_token(user.id, {"email": user.email})
    new_refresh = auth_service.create_refresh_token(user.id)

    response.set_cookie(
        "access_token", new_access,
        httponly=True, samesite="lax", max_age=1800, path="/",
    )
    response.set_cookie(
        "refresh_token", new_refresh,
        httponly=True, samesite="lax", max_age=7 * 24 * 3600, path="/",
    )
    return TokenResponse(access_token=new_access, refresh_token=new_refresh)


@router.get("/me", response_model=UsuarioOut, summary="Dados do usuário logado")
async def me(user: Usuario = Depends(get_current_user)):
    return user


@router.put("/profile", response_model=UsuarioOut, summary="Atualizar perfil")
async def update_profile(
    dados: ProfileUpdate,
    user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    for field, value in dados.model_dump(exclude_unset=True).items():
        if field == "password" and value:
            user.password_hash = auth_service.hash_password(value)
        elif field != "password":
            setattr(user, field, value)
    await session.flush()
    await session.refresh(user)
    return user
