"""Agente de análise de oportunidades de viagem (passagens e hotéis).

Pipeline híbrido:
    1. `analisador`  → camada estatística barata (percentil, z-score, tendência)
    2. `agente`      → orquestra a triagem e chama o LLM para os candidatos
    3. `providers`   → backends de LLM plugáveis (Gemini, Anthropic, OpenAI, Ollama)
"""

from app.agent.analisador import Estatisticas, ResultadoTriagem, calcular, triar
from app.agent.schemas import ItemAnalise, ResultadoAnalise

__all__ = [
    "Estatisticas",
    "ResultadoTriagem",
    "calcular",
    "triar",
    "ItemAnalise",
    "ResultadoAnalise",
]
