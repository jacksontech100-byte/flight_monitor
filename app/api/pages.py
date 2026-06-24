"""Router de páginas HTML – serve templates Jinja2."""

from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.dependencies import get_current_user, get_optional_user
from app.models.agendamento import Agendamento
from app.models.usuario import Usuario

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def _ctx(request: Request, user: Usuario | None = None, **extra):
    """Context base para templates."""
    csrf_token = secrets.token_hex(32)
    return {"request": request, "user": user, "csrf_token": csrf_token, **extra}


# ── Páginas públicas ────────────────────────────────────────────────

@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, user: Usuario | None = Depends(get_optional_user)):
    if user:
        return RedirectResponse("/dashboard", status_code=302)
    return templates.TemplateResponse(request, "login.html", _ctx(request))


@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request, user: Usuario | None = Depends(get_optional_user)):
    if user:
        return RedirectResponse("/dashboard", status_code=302)
    return templates.TemplateResponse(request, "register.html", _ctx(request))


# ── Páginas protegidas ──────────────────────────────────────────────

@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(
    request: Request,
    user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    # Stats
    total = (await session.execute(
        select(func.count(Agendamento.id)).where(Agendamento.user_id == user.id)
    )).scalar() or 0
    ativos = (await session.execute(
        select(func.count(Agendamento.id)).where(
            Agendamento.user_id == user.id, Agendamento.ativo.is_(True)
        )
    )).scalar() or 0
    recorrentes = (await session.execute(
        select(func.count(Agendamento.id)).where(
            Agendamento.user_id == user.id, Agendamento.tipo == "recorrente"
        )
    )).scalar() or 0
    imediatos = total - recorrentes

    # Recent agendamentos
    result = await session.execute(
        select(Agendamento)
        .where(Agendamento.user_id == user.id)
        .order_by(Agendamento.criado_em.desc())
        .limit(5)
    )
    agendamentos = result.scalars().all()

    stats = {"total": total, "ativos": ativos, "recorrentes": recorrentes, "imediatos": imediatos}
    return templates.TemplateResponse(request,
        "dashboard.html", _ctx(request, user, stats=stats, agendamentos=agendamentos)
    )


@router.get("/profile", response_class=HTMLResponse)
async def profile_page(request: Request, user: Usuario = Depends(get_current_user)):
    return templates.TemplateResponse(request, "profile.html", _ctx(request, user))


@router.get("/agendamentos", response_class=HTMLResponse)
async def agendamentos_list_page(request: Request, user: Usuario = Depends(get_current_user)):
    return templates.TemplateResponse(request, "agendamentos/list.html", _ctx(request, user))


@router.get("/oportunidades", response_class=HTMLResponse)
async def oportunidades_list_page(request: Request, user: Usuario = Depends(get_current_user)):
    return templates.TemplateResponse(request, "oportunidades/list.html", _ctx(request, user))


# ── Painel de configuração (apenas administradores) ─────────────────

def _pagina_painel(nome_template: str):
    """Cria um handler de página do painel restrito a administradores."""

    async def _handler(request: Request, user: Usuario = Depends(get_current_user)):
        if not user.is_admin:
            return RedirectResponse("/dashboard", status_code=302)
        return templates.TemplateResponse(request, nome_template, _ctx(request, user))

    return _handler


router.add_api_route("/painel", _pagina_painel("painel/index.html"), response_class=HTMLResponse)
router.add_api_route("/painel/llms", _pagina_painel("painel/llms.html"), response_class=HTMLResponse)
router.add_api_route("/painel/prompts", _pagina_painel("painel/prompts.html"), response_class=HTMLResponse)
router.add_api_route("/painel/tools", _pagina_painel("painel/tools.html"), response_class=HTMLResponse)
router.add_api_route("/painel/agentes", _pagina_painel("painel/agentes.html"), response_class=HTMLResponse)
router.add_api_route("/painel/workflows", _pagina_painel("painel/workflows.html"), response_class=HTMLResponse)


@router.get("/agendamentos/novo", response_class=HTMLResponse)
async def agendamentos_create_page(request: Request, user: Usuario = Depends(get_current_user)):
    return templates.TemplateResponse(request, "agendamentos/create.html", _ctx(request, user))


@router.get("/agendamentos/{agendamento_id}", response_class=HTMLResponse)
async def agendamentos_view_page(
    agendamento_id: int,
    request: Request,
    user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    ag = await session.get(Agendamento, agendamento_id)
    if not ag or ag.user_id != user.id:
        return RedirectResponse("/agendamentos", status_code=302)
    return templates.TemplateResponse(request,
        "agendamentos/view.html", _ctx(request, user, agendamento=ag)
    )


@router.get("/agendamentos/{agendamento_id}/editar", response_class=HTMLResponse)
async def agendamentos_edit_page(
    agendamento_id: int,
    request: Request,
    user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    ag = await session.get(Agendamento, agendamento_id)
    if not ag or ag.user_id != user.id:
        return RedirectResponse("/agendamentos", status_code=302)
    return templates.TemplateResponse(request,
        "agendamentos/edit.html", _ctx(request, user, agendamento=ag)
    )
