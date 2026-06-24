"""Serviço de configuração do agente.

Responsável por:
- **resolver** o agente/workflow ativo a partir das tabelas de configuração;
- **semear** (`seed_inicial`) a configuração padrão na primeira execução,
  a partir do `.env`, para o sistema funcionar sem precisar do painel.

O CRUD propriamente dito das entidades de configuração fica na API do painel.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.configuracao import (
    PAPEL_ANALISE,
    ConfigAgente,
    ConfigLLM,
    ConfigPrompt,
    ConfigTool,
    ConfigWorkflow,
)
from app.models.usuario import Usuario

logger = logging.getLogger(__name__)


@dataclass
class AgenteResolvido:
    """Configuração completa de um agente, pronta para montar no Agno."""

    id: int
    nome: str
    provider: str
    modelo: str
    api_key: str | None
    base_url: str | None
    temperatura: float
    max_tokens: int
    timeout: int
    instrucoes: str
    tools: list[str] = field(default_factory=list)
    parametros: dict = field(default_factory=dict)


@dataclass
class WorkflowResolvido:
    """Workflow ativo com seus agentes já resolvidos, em ordem."""

    id: int
    nome: str
    etapas: list[AgenteResolvido] = field(default_factory=list)


# ── Resolução ───────────────────────────────────────────────────────

async def resolver_agente(
    session: AsyncSession,
    papel: str = PAPEL_ANALISE,
    agente_id: int | None = None,
) -> AgenteResolvido | None:
    """Resolve um agente (por id ou pelo papel ativo) com LLM e prompt."""
    if agente_id is not None:
        agente = await session.get(ConfigAgente, agente_id)
    else:
        stmt = (
            select(ConfigAgente)
            .where(ConfigAgente.papel == papel, ConfigAgente.ativo.is_(True))
            .order_by(ConfigAgente.id)
        )
        agente = (await session.execute(stmt)).scalars().first()

    if not agente:
        return None

    llm = await session.get(ConfigLLM, agente.llm_id) if agente.llm_id else None
    if not llm or not llm.ativo:
        logger.warning("Agente '%s' sem LLM ativo associado.", agente.nome)
        return None

    prompt = await session.get(ConfigPrompt, agente.prompt_id) if agente.prompt_id else None

    return AgenteResolvido(
        id=agente.id,
        nome=agente.nome,
        provider=llm.provider,
        modelo=llm.modelo,
        api_key=llm.api_key,
        base_url=llm.base_url,
        temperatura=llm.temperatura,
        max_tokens=llm.max_tokens,
        timeout=llm.timeout,
        instrucoes=(prompt.conteudo if prompt else ""),
        tools=list(agente.tools or []),
        parametros=dict(agente.parametros or {}),
    )


async def resolver_workflow(
    session: AsyncSession,
    papel: str = PAPEL_ANALISE,
) -> WorkflowResolvido | None:
    """Resolve o workflow ativo do papel, com as etapas em ordem."""
    stmt = (
        select(ConfigWorkflow)
        .where(ConfigWorkflow.papel == papel, ConfigWorkflow.ativo.is_(True))
        .order_by(ConfigWorkflow.id)
    )
    wf = (await session.execute(stmt)).scalars().first()
    if not wf or not wf.etapas:
        return None

    etapas_ordenadas = sorted(wf.etapas, key=lambda e: e.get("ordem", 0))
    resolvidas: list[AgenteResolvido] = []
    for etapa in etapas_ordenadas:
        agente = await resolver_agente(session, agente_id=etapa.get("agente_id"))
        if agente:
            resolvidas.append(agente)

    if not resolvidas:
        logger.warning("Workflow '%s' ativo mas sem etapas válidas.", wf.nome)
        return None

    return WorkflowResolvido(id=wf.id, nome=wf.nome, etapas=resolvidas)


# ── Seed inicial ─────────────────────────────────────────────────────

async def seed_inicial(session: AsyncSession) -> None:
    """Cria a configuração padrão na primeira execução (idempotente).

    Usa o `.env` como base, garante que as tools registradas no código
    apareçam na tabela e promove o primeiro usuário a administrador.
    """
    s = get_settings()

    # ── LLM padrão ──────────────────────────────────────────────────
    llm = (await session.execute(select(ConfigLLM).order_by(ConfigLLM.id))).scalars().first()
    if not llm:
        chaves = {
            "gemini": s.GEMINI_API_KEY,
            "anthropic": s.ANTHROPIC_API_KEY,
            "openai": s.OPENAI_API_KEY,
            "ollama": "",
        }
        llm = ConfigLLM(
            nome=f"Padrão ({s.AGENT_PROVIDER})",
            provider=s.AGENT_PROVIDER,
            modelo=s.AGENT_MODEL,
            api_key=(chaves.get(s.AGENT_PROVIDER) or None),
            base_url=(s.OLLAMA_BASE_URL if s.AGENT_PROVIDER == "ollama" else None),
            temperatura=0.3,
            timeout=int(s.AGENT_TIMEOUT_SECONDS),
        )
        session.add(llm)
        await session.flush()
        logger.info("Seed: ConfigLLM padrão criada (%s).", llm.nome)

    # ── Prompt padrão ───────────────────────────────────────────────
    prompt = (await session.execute(select(ConfigPrompt).order_by(ConfigPrompt.id))).scalars().first()
    if not prompt:
        from app.agent.prompts import SYSTEM_PROMPT

        prompt = ConfigPrompt(
            nome="Analista de Oportunidades",
            descricao="Instruções padrão do agente de análise.",
            conteudo=SYSTEM_PROMPT,
        )
        session.add(prompt)
        await session.flush()
        logger.info("Seed: ConfigPrompt padrão criado.")

    # ── Tools (sincroniza o registro do código) ─────────────────────
    from app.agent.tools import listar_tools

    existentes = {
        t for (t,) in (await session.execute(select(ConfigTool.nome))).all()
    }
    for tool in listar_tools():
        if tool["nome"] not in existentes:
            session.add(ConfigTool(nome=tool["nome"], descricao=tool["descricao"], parametros={}))
            logger.info("Seed: ConfigTool '%s' registrada.", tool["nome"])

    # ── Agente padrão ───────────────────────────────────────────────
    existe_agente = (await session.execute(select(func.count(ConfigAgente.id)))).scalar()
    if not existe_agente:
        session.add(
            ConfigAgente(
                nome="Agente de Oportunidades",
                descricao="Agente padrão de análise de oportunidades de viagem.",
                papel=PAPEL_ANALISE,
                llm_id=llm.id,
                prompt_id=prompt.id,
                parametros={"min_score": s.AGENT_MIN_SCORE},
                tools=[],
            )
        )
        logger.info("Seed: ConfigAgente padrão criado.")

    # ── Primeiro usuário vira admin ─────────────────────────────────
    tem_admin = (
        await session.execute(select(func.count(Usuario.id)).where(Usuario.is_admin.is_(True)))
    ).scalar()
    if not tem_admin:
        primeiro = (await session.execute(select(Usuario).order_by(Usuario.id))).scalars().first()
        if primeiro:
            primeiro.is_admin = True
            logger.info("Seed: usuário '%s' promovido a administrador.", primeiro.email)

    await session.flush()
