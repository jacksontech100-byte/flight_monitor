"""Extração de voos com IA — fallback resiliente e auto-reparável.

Quando o parser estruturado de um scraper não consegue extrair nada (o contrato
da API mudou, ou a página só renderizou os voos no DOM/HTML), este módulo
entrega o **conteúdo bruto** a um LLM (via Agno), que devolve os voos em formato
estruturado. Assim o scraper sobrevive a mudanças de layout/JSON sem alteração
de código — é o componente de "auto-reparo" do pipeline de scraping.

Uso típico (no scraper):

    from app.agent import extracao
    voos = await extracao.extrair_voos_ia(conteudo, origem="GRU", destino="GIG")

Nunca lança: em qualquer falha (LLM indisponível, timeout, JSON inválido)
devolve lista vazia e registra o motivo — o scraper segue normalmente.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, List

from pydantic import BaseModel, Field, ValidationError

from app.agent.agno_factory import (
    LLMIndisponivel,
    agente_padrao_do_env,
    construir_agente_custom,
)
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)

# Limite de caracteres do conteúdo enviado ao LLM (controle de custo/tokens).
_MAX_CONTEUDO = 16000

_INSTRUCOES = """Você é um extrator de dados de voos preciso e literal.

Receberá o conteúdo BRUTO de uma busca de passagens — pode ser um JSON de API,
um trecho de HTML ou o texto visível de uma página. Sua tarefa é localizar os
voos e devolvê-los de forma estruturada.

Regras rígidas:
- Extraia SOMENTE dados realmente presentes no conteúdo. NUNCA invente preços,
  horários ou companhias. Se um campo não aparece, deixe-o nulo.
- `preco`: somente o número (ex.: 1234.56). Ignore símbolos de moeda e milhar.
  Use ponto como separador decimal. Não confunda número de voo, duração ou
  quantidade de assentos com preço.
- `horario_partida`: no formato "HH:MM" (24h), o horário de PARTIDA do voo.
- `cabine`: normalize para uma de: "Econômica", "Econômica Premium",
  "Executiva", "Primeira Classe" — ou nulo se não der para inferir.
- `companhia`: nome da companhia aérea, se houver.
- Cada combinação distinta de voo/tarifa vira um item. Não duplique.
- Se o conteúdo for uma página de erro/bloqueio (sem voos), devolva lista vazia."""


class VooExtraido(BaseModel):
    """Um voo extraído pelo LLM a partir de conteúdo bruto."""

    horario_partida: str | None = Field(
        default=None, description='Horário de partida "HH:MM" (24h), ou nulo'
    )
    preco: float = Field(..., description="Preço numérico (só o número)")
    cabine: str | None = Field(default=None, description="Cabine normalizada ou nulo")
    companhia: str | None = Field(default=None, description="Companhia aérea ou nulo")
    moeda: str = Field(default="BRL", description="Código da moeda")


class VoosExtraidos(BaseModel):
    """Saída estruturada do extrator: a lista de voos encontrados."""

    voos: List[VooExtraido] = Field(default_factory=list)


def _preparar_conteudo(conteudo: Any) -> str:
    """Serializa e trunca o conteúdo para um tamanho seguro de prompt."""
    if not isinstance(conteudo, str):
        try:
            conteudo = json.dumps(conteudo, ensure_ascii=False, default=str)
        except (TypeError, ValueError):
            conteudo = str(conteudo)
    conteudo = conteudo.strip()
    if len(conteudo) > _MAX_CONTEUDO:
        conteudo = conteudo[:_MAX_CONTEUDO] + "\n…(conteúdo truncado)"
    return conteudo


def _normalizar(resposta: Any) -> VoosExtraidos:
    """Converte a resposta do Agno em `VoosExtraidos`, tolerando texto livre."""
    conteudo = getattr(resposta, "content", resposta)

    if isinstance(conteudo, VoosExtraidos):
        return conteudo
    if isinstance(conteudo, BaseModel):
        return VoosExtraidos(**conteudo.model_dump())
    if isinstance(conteudo, dict):
        return VoosExtraidos(**conteudo)
    if isinstance(conteudo, list):
        return VoosExtraidos(voos=conteudo)
    if isinstance(conteudo, str):
        texto = _FENCE_RE.sub("", conteudo.strip())
        inicio, fim = texto.find("{"), texto.rfind("}")
        if inicio != -1 and fim != -1:
            texto = texto[inicio : fim + 1]
        return VoosExtraidos(**json.loads(texto))
    raise ValueError(f"Tipo de resposta inesperado do extrator: {type(conteudo)!r}")


async def extrair_voos_ia(
    conteudo: Any,
    *,
    origem: str,
    destino: str,
    contexto: str = "",
) -> List[VooExtraido]:
    """Extrai voos de um conteúdo bruto via LLM. Devolve [] em qualquer falha.

    Args:
        conteudo: JSON (dict/list), HTML ou texto visível da página.
        origem/destino: códigos IATA, usados para orientar o LLM.
        contexto: dica adicional opcional (ex.: data, cabine buscada).
    """
    if not settings.AGENT_ENABLED:
        logger.debug("[extracao] AGENT_ENABLED=false — fallback de IA desativado.")
        return []

    corpo = _preparar_conteudo(conteudo)
    if not corpo:
        return []

    cfg = agente_padrao_do_env()
    # Curto-circuito: provedores de nuvem exigem chave. Sem ela o SDK não só
    # falha como deixa exceções asyncio órfãs (ex.: cliente Gemini sem
    # `_async_httpx_client`). Saímos limpos antes de instanciar o agente.
    if (cfg.provider or "").lower() in ("gemini", "anthropic", "openai") and not cfg.api_key:
        logger.info(
            "[extracao] Provider '%s' sem API key configurada — fallback de IA "
            "ignorado (defina a chave correspondente no .env/painel).",
            cfg.provider,
        )
        return []

    prompt = (
        f"Rota: {origem} → {destino}."
        f"{(' ' + contexto) if contexto else ''}\n\n"
        f"Extraia todos os voos do conteúdo bruto a seguir:\n\n{corpo}"
    )

    try:
        agente = construir_agente_custom(
            cfg, instrucoes=_INSTRUCOES, output_schema=VoosExtraidos
        )
        resposta = await asyncio.wait_for(
            agente.arun(prompt), timeout=max(10, int(settings.AGENT_TIMEOUT_SECONDS))
        )
        saida = _normalizar(resposta)
        voos = [v for v in saida.voos if v.preco and v.preco > 0]
        logger.info(
            "[extracao] IA extraiu %d voo(s) de %s→%s a partir de conteúdo bruto.",
            len(voos), origem, destino,
        )
        return voos
    except asyncio.TimeoutError:
        logger.warning("[extracao] Timeout do LLM na extração de %s→%s.", origem, destino)
    except (LLMIndisponivel, ValidationError, ValueError, json.JSONDecodeError) as exc:
        logger.warning("[extracao] Extração por IA indisponível: %s", exc)
    except Exception as exc:  # robustez: nunca derruba o scraper
        logger.warning("[extracao] Erro inesperado na extração por IA: %s", exc)
    return []
