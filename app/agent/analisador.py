"""Camada estatística do agente de oportunidades.

Módulo puro (sem I/O): recebe o preço atual e o histórico de preços de uma
rota/hotel e devolve métricas que descrevem o quão atrativo é o preço.
A triagem feita aqui é barata e filtra os candidatos antes de qualquer
chamada paga a um LLM.
"""

from __future__ import annotations

import logging
import statistics
from dataclasses import asdict, dataclass
from typing import Sequence

logger = logging.getLogger(__name__)


@dataclass
class Estatisticas:
    """Resumo estatístico do preço atual frente ao histórico."""

    amostras: int
    preco_atual: float
    media: float
    mediana: float
    desvio_padrao: float
    minimo: float
    maximo: float
    percentil_atual: float        # 0–100: posição do preço atual no histórico
    zscore: float                 # nº de desvios-padrão acima/abaixo da média
    desconto_pct: float           # % abaixo da média (positivo = mais barato)
    tendencia: str                # "subindo" | "caindo" | "estavel"
    tendencia_slope: float        # inclinação da reta por amostra
    confiavel: bool               # se há amostras suficientes

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ResultadoTriagem:
    """Veredito da triagem estatística."""

    eh_candidato: bool
    motivo: str
    estatisticas: Estatisticas


def _percentil_do_valor(valor: float, dados: Sequence[float]) -> float:
    """Percentil (0–100) ocupado por `valor` dentro de `dados`.

    0 → mais barato que todo o histórico; 100 → mais caro que todo o histórico.
    """
    if not dados:
        return 50.0
    abaixo = sum(1 for d in dados if d < valor)
    iguais = sum(1 for d in dados if d == valor)
    return round((abaixo + 0.5 * iguais) / len(dados) * 100, 2)


def _slope(valores: Sequence[float]) -> float:
    """Inclinação da regressão linear simples sobre o índice (tendência)."""
    n = len(valores)
    if n < 2:
        return 0.0
    media_x = (n - 1) / 2
    media_y = sum(valores) / n
    num = sum((i - media_x) * (v - media_y) for i, v in enumerate(valores))
    den = sum((i - media_x) ** 2 for i in range(n))
    return num / den if den else 0.0


def calcular(preco_atual: float, historico: Sequence[float], min_amostras: int = 10) -> Estatisticas:
    """Calcula as estatísticas do `preco_atual` frente ao `historico`.

    `historico` deve estar em ordem cronológica (mais antigo → mais recente)
    para que a tendência seja medida corretamente.
    """
    dados = [float(p) for p in historico if p is not None and p > 0]
    n = len(dados)
    preco_atual = float(preco_atual)

    if n == 0:
        return Estatisticas(
            amostras=0, preco_atual=preco_atual, media=preco_atual,
            mediana=preco_atual, desvio_padrao=0.0, minimo=preco_atual,
            maximo=preco_atual, percentil_atual=50.0, zscore=0.0,
            desconto_pct=0.0, tendencia="estavel", tendencia_slope=0.0,
            confiavel=False,
        )

    media = statistics.fmean(dados)
    mediana = statistics.median(dados)
    desvio = statistics.pstdev(dados) if n >= 2 else 0.0
    zscore = (preco_atual - media) / desvio if desvio > 0 else 0.0
    desconto = ((media - preco_atual) / media * 100) if media > 0 else 0.0

    slope = _slope(dados)
    # Tendência: significativa se o slope move >0,5% da média por amostra.
    limiar = abs(media) * 0.005
    if slope > limiar:
        tendencia = "subindo"
    elif slope < -limiar:
        tendencia = "caindo"
    else:
        tendencia = "estavel"

    return Estatisticas(
        amostras=n,
        preco_atual=preco_atual,
        media=round(media, 2),
        mediana=round(mediana, 2),
        desvio_padrao=round(desvio, 2),
        minimo=round(min(dados), 2),
        maximo=round(max(dados), 2),
        percentil_atual=_percentil_do_valor(preco_atual, dados),
        zscore=round(zscore, 3),
        desconto_pct=round(desconto, 2),
        tendencia=tendencia,
        tendencia_slope=round(slope, 4),
        confiavel=n >= min_amostras,
    )


def triar(
    preco_atual: float,
    historico: Sequence[float],
    *,
    percentil_max: float = 25.0,
    zscore_max: float = -1.0,
    min_amostras: int = 10,
) -> ResultadoTriagem:
    """Decide se o preço atual é candidato a oportunidade.

    É candidato quando há histórico confiável, o preço está abaixo da média e
    fica abaixo do percentil-limite OU tem z-score suficientemente negativo.
    """
    est = calcular(preco_atual, historico, min_amostras=min_amostras)

    if not est.confiavel:
        return ResultadoTriagem(
            eh_candidato=False,
            motivo=f"Histórico insuficiente ({est.amostras} amostras; mínimo {min_amostras}).",
            estatisticas=est,
        )

    if est.desconto_pct <= 0:
        return ResultadoTriagem(
            eh_candidato=False,
            motivo="Preço igual ou acima da média histórica.",
            estatisticas=est,
        )

    abaixo_percentil = est.percentil_atual <= percentil_max
    zscore_baixo = est.zscore <= zscore_max

    if abaixo_percentil or zscore_baixo:
        partes = []
        if abaixo_percentil:
            partes.append(f"percentil {est.percentil_atual:.0f} (≤ {percentil_max:.0f})")
        if zscore_baixo:
            partes.append(f"z-score {est.zscore:.2f} (≤ {zscore_max:.1f})")
        return ResultadoTriagem(
            eh_candidato=True,
            motivo=f"Preço {est.desconto_pct:.1f}% abaixo da média — " + " e ".join(partes) + ".",
            estatisticas=est,
        )

    return ResultadoTriagem(
        eh_candidato=False,
        motivo=f"Abaixo da média ({est.desconto_pct:.1f}%), mas sem força estatística suficiente.",
        estatisticas=est,
    )
