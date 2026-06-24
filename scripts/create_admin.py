"""Cria (ou promove) um usuário admin a partir das credenciais do .env.

Lê ADMIN_EMAIL e ADMIN_PASSWORD (e opcionalmente ADMIN_NOME) das
configurações da aplicação. Se o e-mail já existir, o usuário é promovido
a admin e tem a senha redefinida; caso contrário, um novo admin é criado.

Uso:
    python -m scripts.create_admin
    # ou
    python scripts/create_admin.py
"""

from __future__ import annotations

import asyncio
import sys

from app.config import get_settings
from app.database import close_db, get_session_ctx
from app.services import auth_service
from app.models.usuario import Usuario


async def _run() -> int:
    settings = get_settings()
    email = (settings.ADMIN_EMAIL or "").strip().lower()
    password = settings.ADMIN_PASSWORD or ""
    nome = (settings.ADMIN_NOME or "Admin").strip()

    if not email or not password:
        print(
            "ERRO: defina ADMIN_EMAIL e ADMIN_PASSWORD no .env antes de rodar o script.",
            file=sys.stderr,
        )
        return 1

    async with get_session_ctx() as session:
        user = await auth_service.get_user_by_email(session, email)

        if user is None:
            user = Usuario(
                nome=nome,
                email=email,
                password_hash=auth_service.hash_password(password),
                is_admin=True,
                ativo=True,
                email_verified=True,
            )
            session.add(user)
            await session.flush()
            print(f"✅ Admin criado: {email}")
        else:
            user.password_hash = auth_service.hash_password(password)
            user.is_admin = True
            user.ativo = True
            user.email_verified = True
            if nome:
                user.nome = nome
            print(f"✅ Usuário existente promovido a admin (senha redefinida): {email}")

    await close_db()
    return 0


def main() -> None:
    raise SystemExit(asyncio.run(_run()))


if __name__ == "__main__":
    main()
