"""Tools de contexto de viagem para os agentes.

Cada tool é uma função simples que o LLM pode chamar via Agno. Devem ser
robustas — sempre devolvem uma string, nunca lançam exceção para o agente.
"""

from __future__ import annotations

import datetime as _dt
import logging

import httpx

logger = logging.getLogger(__name__)

_TIMEOUT = 8.0


def cotacao_dolar() -> str:
    """Retorna a cotação atual do dólar americano em reais (USD-BRL).

    Útil para avaliar oportunidades de viagens internacionais.
    """
    try:
        resp = httpx.get("https://economia.awesomeapi.com.br/last/USD-BRL", timeout=_TIMEOUT)
        resp.raise_for_status()
        d = resp.json()["USDBRL"]
        return (
            f"Cotação USD-BRL: compra R$ {d['bid']}, venda R$ {d['ask']} "
            f"(atualizado em {d['create_date']})."
        )
    except Exception as exc:  # nunca propaga erro ao agente
        logger.warning("Tool cotacao_dolar falhou: %s", exc)
        return "Não foi possível obter a cotação do dólar agora."


def feriados_nacionais(ano: int) -> str:
    """Lista os feriados nacionais do Brasil para o `ano` informado.

    Útil para avaliar sazonalidade e demanda de viagens.
    """
    try:
        resp = httpx.get(f"https://brasilapi.com.br/api/feriados/v1/{ano}", timeout=_TIMEOUT)
        resp.raise_for_status()
        feriados = resp.json()
        itens = "; ".join(f"{f['date']} {f['name']}" for f in feriados)
        return f"Feriados nacionais de {ano}: {itens}"
    except Exception as exc:
        logger.warning("Tool feriados_nacionais falhou: %s", exc)
        return f"Não foi possível obter os feriados de {ano}."


def dias_ate(data_iso: str) -> str:
    """Calcula quantos dias faltam até a data informada (formato AAAA-MM-DD).

    Útil para avaliar a antecedência de uma viagem.
    """
    try:
        alvo = _dt.date.fromisoformat(data_iso.strip())
        dias = (alvo - _dt.date.today()).days
        return f"Faltam {dias} dia(s) até {data_iso}."
    except Exception as exc:
        logger.warning("Tool dias_ate falhou: %s", exc)
        return f"Data inválida: {data_iso!r}. Use o formato AAAA-MM-DD."
