"""Runner de workflow sequencial de agentes.

Um workflow encadeia agentes em etapas ordenadas: a saída de cada etapa é
anexada ao contexto da próxima. A última etapa usa `output_schema`, devolvendo
uma `AnaliseSaida` estruturada; as intermediárias produzem texto livre.
"""

from __future__ import annotations

import asyncio
import logging

from app.agent.agno_factory import construir_agente_de
from app.services.config_service import WorkflowResolvido

logger = logging.getLogger(__name__)


async def executar_workflow(workflow: WorkflowResolvido, prompt_inicial: str):
    """Executa as etapas do workflow em sequência.

    Devolve o `content` da última etapa (uma `AnaliseSaida` quando o LLM
    respeita o schema). Lança exceção se alguma etapa falhar — o chamador
    trata com *fallback* estatístico.
    """
    if not workflow.etapas:
        raise RuntimeError(f"Workflow '{workflow.nome}' sem etapas.")

    total = len(workflow.etapas)
    contexto = prompt_inicial
    saida = None

    for indice, agente_cfg in enumerate(workflow.etapas):
        eh_final = indice == total - 1
        agente_agno = construir_agente_de(agente_cfg, com_schema=eh_final)
        logger.info(
            "Workflow '%s' — etapa %d/%d (%s)",
            workflow.nome, indice + 1, total, agente_cfg.nome,
        )
        resposta = await asyncio.wait_for(
            agente_agno.arun(contexto), timeout=max(5, agente_cfg.timeout)
        )
        saida = getattr(resposta, "content", resposta)

        if not eh_final:
            # A saída textual desta etapa entra no contexto da próxima.
            contexto = (
                f"{prompt_inicial}\n\n"
                f"--- Conclusão da etapa anterior ({agente_cfg.nome}) ---\n{saida}"
            )

    return saida
