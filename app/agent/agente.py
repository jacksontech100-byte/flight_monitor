"""Orquestrador híbrido do agente de oportunidades (sobre o Agno).

Fluxo para cada item:
    1. Triagem estatística (`analisador.triar`) — barata, sem chamada externa.
    2. Se for candidato e o agente estiver ligado, consulta o LLM — via um
       workflow configurado ou um agente único, conforme a configuração.
    3. Se o LLM falhar (ou estiver desligado), faz *fallback* para um score
       puramente estatístico — o pipeline nunca quebra por causa do LLM.

A configuração (agente/workflow) é resolvida pelo `config_service` e passada
para `analisar()`; sem configuração, usa o agente padrão do `.env`.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re

from pydantic import BaseModel, ValidationError

from app.agent import analisador, prompts
from app.agent import workflow as wf
from app.agent.agno_factory import (
    LLMIndisponivel,
    agente_padrao_do_env,
    construir_agente_de,
)
from app.agent.analisador import Estatisticas
from app.agent.schemas import CLASSIFICACOES, AnaliseSaida, ItemAnalise, ResultadoAnalise
from app.config import get_settings
from app.services.config_service import AgenteResolvido, WorkflowResolvido

logger = logging.getLogger(__name__)

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _classificar(score: int) -> str:
    if score >= 85:
        return "imperdivel"
    if score >= 70:
        return "boa"
    if score >= 50:
        return "razoavel"
    return "ignorar"


def _score_estatistico(est: Estatisticas) -> int:
    """Score 0–100 derivado só das estatísticas (fallback sem LLM)."""
    score = 50.0
    score += est.desconto_pct * 1.8
    score += (50.0 - est.percentil_atual) * 0.4
    if est.zscore < 0:
        score += min(15.0, -est.zscore * 5.0)
    if est.preco_atual <= est.minimo:
        score += 15.0
    if est.tendencia == "subindo":
        score += 5.0
    elif est.tendencia == "caindo":
        score -= 8.0
    return max(0, min(100, round(score)))


def _extrair_saida(resposta) -> AnaliseSaida:
    """Normaliza a resposta do Agno (ou de um workflow) para uma `AnaliseSaida`."""
    conteudo = getattr(resposta, "content", resposta)

    if isinstance(conteudo, AnaliseSaida):
        return conteudo
    if isinstance(conteudo, BaseModel):
        return AnaliseSaida(**conteudo.model_dump())
    if isinstance(conteudo, dict):
        return AnaliseSaida(**conteudo)
    if isinstance(conteudo, str):
        texto = _FENCE_RE.sub("", conteudo.strip())
        inicio, fim = texto.find("{"), texto.rfind("}")
        if inicio != -1 and fim != -1:
            texto = texto[inicio : fim + 1]
        return AnaliseSaida(**json.loads(texto))
    raise ValueError(f"Tipo de resposta inesperado do agente: {type(conteudo)!r}")


async def _consultar_llm(
    item: ItemAnalise,
    est: Estatisticas,
    agente: AgenteResolvido | None,
    workflow: WorkflowResolvido | None,
) -> tuple[AnaliseSaida, str, str]:
    """Roda o workflow ou o agente único. Devolve (saída, provider, modelo)."""
    prompt = prompts.montar_user_prompt(item, est)

    if workflow is not None:
        bruto = await wf.executar_workflow(workflow, prompt)
        return _extrair_saida(bruto), f"workflow:{workflow.nome}", "-"

    config = agente or agente_padrao_do_env()
    agno = construir_agente_de(config, com_schema=True)
    resposta = await asyncio.wait_for(
        agno.arun(prompt), timeout=max(5, config.timeout)
    )
    return _extrair_saida(resposta), config.provider, config.modelo


async def analisar(
    item: ItemAnalise,
    historico: list[float],
    *,
    agente: AgenteResolvido | None = None,
    workflow: WorkflowResolvido | None = None,
    pular_triagem: bool = False,
) -> ResultadoAnalise:
    """Analisa um único item e devolve o veredito do agente.

    Args:
        pular_triagem: quando True, ignora o filtro estatístico barato e
            envia o item direto para o LLM. Usado pelas tasks de busca
            (regra: toda busca deve passar pelo agente).
    """
    s = get_settings()
    triagem = analisador.triar(
        item.preco,
        historico,
        percentil_max=s.OPORTUNIDADE_PERCENTIL_MAX,
        zscore_max=s.OPORTUNIDADE_ZSCORE_MAX,
        min_amostras=s.OPORTUNIDADE_MIN_AMOSTRAS,
    )
    est = triagem.estatisticas

    # Score mínimo para "oportunidade": parâmetro do agente ou do .env.
    min_score = s.AGENT_MIN_SCORE
    if agente and isinstance(agente.parametros, dict):
        try:
            min_score = int(agente.parametros.get("min_score", min_score))
        except (TypeError, ValueError):
            pass

    # Não passou na triagem → nem chega ao LLM (a menos que o caller force).
    if not triagem.eh_candidato and not pular_triagem:
        return ResultadoAnalise(
            eh_oportunidade=False,
            score=min(49, _score_estatistico(est)),
            classificacao="ignorar",
            justificativa=triagem.motivo,
            estatisticas=est,
            provider="estatistico",
            modelo="-",
            motivo_triagem=triagem.motivo,
        )

    # Candidato → consulta o agente/workflow.
    if s.AGENT_ENABLED:
        try:
            saida, provider, modelo = await _consultar_llm(item, est, agente, workflow)
            score = max(0, min(100, int(saida.score)))
            classificacao = saida.classificacao.strip().lower()
            if classificacao not in CLASSIFICACOES:
                classificacao = _classificar(score)
            return ResultadoAnalise(
                eh_oportunidade=score >= min_score,
                score=score,
                classificacao=classificacao,
                justificativa=saida.justificativa.strip() or triagem.motivo,
                estatisticas=est,
                provider=provider,
                modelo=modelo,
                motivo_triagem=triagem.motivo,
            )
        except asyncio.TimeoutError:
            logger.warning("Agente: timeout — fallback estatístico.")
        except (LLMIndisponivel, ValidationError, ValueError, json.JSONDecodeError) as exc:
            logger.warning("Agente indisponível — fallback estatístico: %s", exc)
        except Exception as exc:  # robustez: erro do LLM não derruba o pipeline
            logger.warning("Agente: erro inesperado — fallback estatístico: %s", exc)

    # Fallback: score puramente estatístico.
    score = _score_estatistico(est)
    return ResultadoAnalise(
        eh_oportunidade=score >= min_score,
        score=score,
        classificacao=_classificar(score),
        justificativa=f"{triagem.motivo} (análise estatística — agente LLM indisponível).",
        estatisticas=est,
        provider="estatistico",
        modelo="-",
        motivo_triagem=triagem.motivo,
    )
