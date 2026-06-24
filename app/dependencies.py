"""Dependências compartilhadas para injeção no FastAPI."""

from __future__ import annotations

from fastapi import Cookie, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models.usuario import Usuario
from app.services.auth_service import decode_token


async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_session),
    access_token: str | None = Cookie(default=None),
) -> Usuario:
    """Extrai e valida o usuário a partir do JWT no cookie."""
    token = access_token
    if not token:
        # Tenta header Authorization como fallback
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token = auth[7:]

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Não autenticado",
        )

    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado",
        )

    user_id = int(payload["sub"])
    user = await session.get(Usuario, user_id)
    if not user or not user.ativo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário não encontrado ou inativo",
        )
    return user


async def get_optional_user(
    request: Request,
    session: AsyncSession = Depends(get_session),
    access_token: str | None = Cookie(default=None),
) -> Usuario | None:
    """Retorna o usuário se autenticado, None caso contrário."""
    try:
        return await get_current_user(request, session, access_token)
    except HTTPException:
        return None


async def get_admin_user(user: Usuario = Depends(get_current_user)) -> Usuario:
    """Exige um usuário autenticado **e** administrador (painel de configuração)."""
    if not getattr(user, "is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito a administradores",
        )
    return user
