"""API do painel de configuração — CRUD das entidades do agente.

Todos os endpoints exigem um usuário **administrador**.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools import listar_tools
from app.database import get_session
from app.dependencies import get_admin_user
from app.models.configuracao import (
    ConfigAgente,
    ConfigLLM,
    ConfigPrompt,
    ConfigTool,
    ConfigWorkflow,
)
from app.schemas.configuracao import (
    AgenteCreate,
    AgenteOut,
    AgenteUpdate,
    LLMCreate,
    LLMOut,
    LLMUpdate,
    PromptCreate,
    PromptOut,
    PromptUpdate,
    ToolOut,
    ToolUpdate,
    WorkflowCreate,
    WorkflowOut,
    WorkflowUpdate,
)

# Dependência de admin aplicada a TODO o router.
router = APIRouter(dependencies=[Depends(get_admin_user)])


# ── Helpers genéricos de CRUD ───────────────────────────────────────
async def _listar(session: AsyncSession, modelo):
    res = await session.execute(select(modelo).order_by(modelo.id))
    return res.scalars().all()


async def _obter(session: AsyncSession, modelo, id_: int):
    obj = await session.get(modelo, id_)
    if not obj:
        raise HTTPException(status_code=404, detail=f"{modelo.__name__} não encontrado")
    return obj


async def _criar(session: AsyncSession, modelo, dados):
    obj = modelo(**dados.model_dump())
    session.add(obj)
    await session.flush()
    await session.refresh(obj)
    return obj


async def _atualizar(session: AsyncSession, modelo, id_: int, dados):
    obj = await _obter(session, modelo, id_)
    for campo, valor in dados.model_dump(exclude_unset=True).items():
        setattr(obj, campo, valor)
    await session.flush()
    await session.refresh(obj)
    return obj


async def _deletar(session: AsyncSession, modelo, id_: int) -> None:
    obj = await _obter(session, modelo, id_)
    await session.delete(obj)
    await session.flush()


# ── LLMs ────────────────────────────────────────────────────────────
@router.get("/llms", response_model=list[LLMOut], tags=["Config · LLMs"])
async def listar_llms(session: AsyncSession = Depends(get_session)):
    return await _listar(session, ConfigLLM)


@router.post("/llms", response_model=LLMOut, status_code=201, tags=["Config · LLMs"])
async def criar_llm(dados: LLMCreate, session: AsyncSession = Depends(get_session)):
    return await _criar(session, ConfigLLM, dados)


@router.patch("/llms/{id_}", response_model=LLMOut, tags=["Config · LLMs"])
async def atualizar_llm(id_: int, dados: LLMUpdate, session: AsyncSession = Depends(get_session)):
    return await _atualizar(session, ConfigLLM, id_, dados)


@router.delete("/llms/{id_}", status_code=204, tags=["Config · LLMs"])
async def deletar_llm(id_: int, session: AsyncSession = Depends(get_session)):
    await _deletar(session, ConfigLLM, id_)


# ── Prompts ─────────────────────────────────────────────────────────
@router.get("/prompts", response_model=list[PromptOut], tags=["Config · Prompts"])
async def listar_prompts(session: AsyncSession = Depends(get_session)):
    return await _listar(session, ConfigPrompt)


@router.post("/prompts", response_model=PromptOut, status_code=201, tags=["Config · Prompts"])
async def criar_prompt(dados: PromptCreate, session: AsyncSession = Depends(get_session)):
    return await _criar(session, ConfigPrompt, dados)


@router.patch("/prompts/{id_}", response_model=PromptOut, tags=["Config · Prompts"])
async def atualizar_prompt(id_: int, dados: PromptUpdate, session: AsyncSession = Depends(get_session)):
    return await _atualizar(session, ConfigPrompt, id_, dados)


@router.delete("/prompts/{id_}", status_code=204, tags=["Config · Prompts"])
async def deletar_prompt(id_: int, session: AsyncSession = Depends(get_session)):
    await _deletar(session, ConfigPrompt, id_)


# ── Tools ───────────────────────────────────────────────────────────
@router.get("/tools", response_model=list[ToolOut], tags=["Config · Tools"])
async def listar_tools_config(session: AsyncSession = Depends(get_session)):
    return await _listar(session, ConfigTool)


@router.get("/tools-registro", tags=["Config · Tools"])
async def tools_registradas():
    """Tools disponíveis no código (registro) — para escolher num agente."""
    return listar_tools()


@router.patch("/tools/{id_}", response_model=ToolOut, tags=["Config · Tools"])
async def atualizar_tool(id_: int, dados: ToolUpdate, session: AsyncSession = Depends(get_session)):
    return await _atualizar(session, ConfigTool, id_, dados)


# ── Agentes ─────────────────────────────────────────────────────────
@router.get("/agentes", response_model=list[AgenteOut], tags=["Config · Agentes"])
async def listar_agentes(session: AsyncSession = Depends(get_session)):
    return await _listar(session, ConfigAgente)


@router.post("/agentes", response_model=AgenteOut, status_code=201, tags=["Config · Agentes"])
async def criar_agente(dados: AgenteCreate, session: AsyncSession = Depends(get_session)):
    return await _criar(session, ConfigAgente, dados)


@router.patch("/agentes/{id_}", response_model=AgenteOut, tags=["Config · Agentes"])
async def atualizar_agente(id_: int, dados: AgenteUpdate, session: AsyncSession = Depends(get_session)):
    return await _atualizar(session, ConfigAgente, id_, dados)


@router.delete("/agentes/{id_}", status_code=204, tags=["Config · Agentes"])
async def deletar_agente(id_: int, session: AsyncSession = Depends(get_session)):
    await _deletar(session, ConfigAgente, id_)


# ── Workflows ───────────────────────────────────────────────────────
@router.get("/workflows", response_model=list[WorkflowOut], tags=["Config · Workflows"])
async def listar_workflows(session: AsyncSession = Depends(get_session)):
    return await _listar(session, ConfigWorkflow)


@router.post("/workflows", response_model=WorkflowOut, status_code=201, tags=["Config · Workflows"])
async def criar_workflow(dados: WorkflowCreate, session: AsyncSession = Depends(get_session)):
    return await _criar(session, ConfigWorkflow, dados)


@router.patch("/workflows/{id_}", response_model=WorkflowOut, tags=["Config · Workflows"])
async def atualizar_workflow(id_: int, dados: WorkflowUpdate, session: AsyncSession = Depends(get_session)):
    return await _atualizar(session, ConfigWorkflow, id_, dados)


@router.delete("/workflows/{id_}", status_code=204, tags=["Config · Workflows"])
async def deletar_workflow(id_: int, session: AsyncSession = Depends(get_session)):
    await _deletar(session, ConfigWorkflow, id_)
