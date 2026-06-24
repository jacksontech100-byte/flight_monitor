"""Construção de agentes Agno a partir da configuração resolvida.

A configuração (provider, modelo, prompt, tools) vem do banco — resolvida pelo
`config_service` — ou, como fallback, do `.env`. Este módulo só transforma
essa configuração num `agno.agent.Agent` pronto para uso.
"""

from __future__ import annotations

import logging

from app.agent.prompts import SYSTEM_PROMPT
from app.agent.schemas import AnaliseSaida
from app.agent.tools import tools_por_nomes
from app.config import get_settings
from app.services.config_service import AgenteResolvido

logger = logging.getLogger(__name__)

PROVIDERS_SUPORTADOS = ("gemini", "anthropic", "openai", "ollama")


class LLMIndisponivel(RuntimeError):
    """O agente LLM não pôde ser usado (SDK ausente, provider inválido, etc.).

    O orquestrador trata isso fazendo *fallback* para a análise estatística.
    """


def _construir_modelo(ag: AgenteResolvido):
    """Instancia o modelo Agno correspondente ao provider do agente."""
    provider = (ag.provider or "gemini").strip().lower()
    try:
        if provider == "gemini":
            from agno.models.google import Gemini

            return Gemini(id=ag.modelo, api_key=ag.api_key or None, temperature=ag.temperatura)
        if provider == "anthropic":
            from agno.models.anthropic import Claude

            return Claude(id=ag.modelo, api_key=ag.api_key or None, temperature=ag.temperatura)
        if provider == "openai":
            from agno.models.openai import OpenAIChat

            return OpenAIChat(id=ag.modelo, api_key=ag.api_key or None, temperature=ag.temperatura)
        if provider == "ollama":
            from agno.models.ollama import Ollama

            return Ollama(id=ag.modelo, host=ag.base_url or "http://localhost:11434")
    except ImportError as exc:
        raise LLMIndisponivel(
            f"Dependência do provider '{provider}' ausente ({exc})."
        ) from exc

    raise LLMIndisponivel(
        f"Provider '{provider}' inválido. Use um de: {', '.join(PROVIDERS_SUPORTADOS)}."
    )


def construir_agente_custom(
    ag: AgenteResolvido,
    *,
    instrucoes: str,
    output_schema: type | None = None,
    tools: list | None = None,
):
    """Monta um `Agent` do Agno genérico, com instruções e schema próprios.

    Base reutilizável para usos além da análise de oportunidades — ex.:
    extração de voos e geração de resumos. Reaproveita a resolução de modelo
    (provider, chave, temperatura) de uma `AgenteResolvido`.
    """
    try:
        from agno.agent import Agent
    except ImportError as exc:
        raise LLMIndisponivel("Pacote 'agno' não instalado (pip install agno).") from exc

    kwargs: dict = {
        "name": ag.nome,
        "model": _construir_modelo(ag),
        "instructions": instrucoes,
        "tools": tools if tools is not None else [],
        "markdown": False,
    }
    if output_schema is not None:
        kwargs["output_schema"] = output_schema
    return Agent(**kwargs)


def construir_agente_de(ag: AgenteResolvido, *, com_schema: bool = True):
    """Monta um `Agent` do Agno a partir de uma configuração resolvida.

    `com_schema`: quando True, fixa `output_schema=AnaliseSaida` (etapa final
    de um workflow ou agente único). Etapas intermediárias usam False.
    """
    return construir_agente_custom(
        ag,
        instrucoes=ag.instrucoes or SYSTEM_PROMPT,
        output_schema=AnaliseSaida if com_schema else None,
        tools=tools_por_nomes(ag.tools),
    )


def agente_padrao_do_env() -> AgenteResolvido:
    """Configuração de agente derivada do `.env` — fallback quando não há
    nada no banco (ex.: seed ainda não rodou)."""
    s = get_settings()
    chaves = {
        "gemini": s.GEMINI_API_KEY,
        "anthropic": s.ANTHROPIC_API_KEY,
        "openai": s.OPENAI_API_KEY,
        "ollama": "",
    }
    return AgenteResolvido(
        id=0,
        nome="Agente padrão (.env)",
        provider=s.AGENT_PROVIDER,
        modelo=s.AGENT_MODEL,
        api_key=(chaves.get(s.AGENT_PROVIDER) or None),
        base_url=s.OLLAMA_BASE_URL,
        temperatura=0.3,
        max_tokens=1024,
        timeout=int(s.AGENT_TIMEOUT_SECONDS),
        instrucoes=SYSTEM_PROMPT,
        tools=[],
        parametros={"min_score": s.AGENT_MIN_SCORE},
    )
