"""Serviço de análise — liga as buscas (voos e hotéis) ao agente.

Para cada item ainda não analisado:
    1. faz a triagem estatística barata;
    2. envia apenas os candidatos ao agente (camada cara);
    3. persiste o veredito como `Oportunidade`.

O processo é idempotente: itens que já possuem uma `Oportunidade` registrada
não são reanalisados.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import agente, analisador
from app.agent.schemas import ItemAnalise
from app.config import get_settings
from app.models.hotel import OfertaHotel
from app.models.oportunidade import Oportunidade
from app.models.passagem import Passagem
from app.services import (
    config_service,
    hotel_service,
    oportunidade_service,
    passagem_service,
)

logger = logging.getLogger(__name__)
settings = get_settings()


def _antecedencia_dias(data_viagem: date) -> int:
    return max(0, (data_viagem - date.today()).days)


async def _ids_ja_analisados(session: AsyncSession, tipo: str) -> set[int]:
    stmt = select(Oportunidade.ref_id).where(
        Oportunidade.tipo == tipo, Oportunidade.ref_id.isnot(None)
    )
    result = await session.execute(stmt)
    return {rid for rid in result.scalars().all() if rid is not None}


def _item_passagem(p: Passagem) -> ItemAnalise:
    return ItemAnalise(
        tipo="passagem",
        titulo=f"{p.origem} → {p.destino} em {p.data_partida:%d/%m/%Y}",
        preco=float(p.preco),
        fonte=p.fonte,
        ref_id=p.id,
        contexto={
            "companhia": p.companhia,
            "data_partida": p.data_partida.isoformat(),
            "antecedencia_dias": _antecedencia_dias(p.data_partida),
            "url": p.url,
        },
    )


def _item_hotel(o: OfertaHotel) -> ItemAnalise:
    return ItemAnalise(
        tipo="hotel",
        titulo=f"{o.nome_hotel} — {o.cidade} ({o.check_in:%d/%m} a {o.check_out:%d/%m})",
        preco=float(o.preco_diaria),
        fonte=o.fonte,
        ref_id=o.id,
        contexto={
            "cidade": o.cidade,
            "noites": o.noites,
            "preco_total": float(o.preco_total),
            "estrelas": float(o.estrelas) if o.estrelas is not None else None,
            "avaliacao": float(o.avaliacao) if o.avaliacao is not None else None,
            "antecedencia_dias": _antecedencia_dias(o.check_in),
            "url": o.url,
        },
    )


async def analisar_passagens_pendentes(
    session: AsyncSession, limite: int = 200
) -> list[Oportunidade]:
    """Analisa passagens recentes que ainda não têm oportunidade registrada."""
    analisados = await _ids_ja_analisados(session, "passagem")
    stmt = select(Passagem).order_by(Passagem.data_busca.desc()).limit(limite)
    passagens = [p for p in (await session.execute(stmt)).scalars().all() if p.id not in analisados]

    return await _analisar(
        session,
        itens=[(_item_passagem(p), p.origem, p.destino) for p in passagens],
        historico_fn=lambda chave: passagem_service.obter_historico_precos(
            session, chave[0], chave[1], settings.OPORTUNIDADE_JANELA_AMOSTRAS
        ),
    )


async def analisar_passagens_ids(
    session: AsyncSession, ids: Sequence[int]
) -> list[Oportunidade]:
    """Roda o agente em passagens específicas (todas, sem triagem).

    Usado direto pelas tasks de busca: garante que toda passagem recém-salva
    seja submetida ao agente, conforme a regra "sempre deve passar pelo
    agente para fazer as análises".
    """
    if not ids:
        return []
    analisados = await _ids_ja_analisados(session, "passagem")
    pendentes_ids = [i for i in ids if i not in analisados]
    if not pendentes_ids:
        return []

    stmt = select(Passagem).where(Passagem.id.in_(pendentes_ids))
    passagens = list((await session.execute(stmt)).scalars().all())

    return await _analisar(
        session,
        itens=[(_item_passagem(p), p.origem, p.destino) for p in passagens],
        historico_fn=lambda chave: passagem_service.obter_historico_precos(
            session, chave[0], chave[1], settings.OPORTUNIDADE_JANELA_AMOSTRAS
        ),
        forcar_todos=True,
    )


async def analisar_hoteis_pendentes(
    session: AsyncSession, limite: int = 200
) -> list[Oportunidade]:
    """Analisa ofertas de hotel recentes ainda não analisadas."""
    analisados = await _ids_ja_analisados(session, "hotel")
    stmt = select(OfertaHotel).order_by(OfertaHotel.data_busca.desc()).limit(limite)
    ofertas = [o for o in (await session.execute(stmt)).scalars().all() if o.id not in analisados]

    return await _analisar(
        session,
        itens=[(_item_hotel(o), o.nome_hotel, o.cidade) for o in ofertas],
        historico_fn=lambda chave: hotel_service.obter_historico_diarias(
            session, chave[0], chave[1], settings.OPORTUNIDADE_JANELA_AMOSTRAS
        ),
    )


async def analisar_hoteis_ids(
    session: AsyncSession, ids: Sequence[int]
) -> list[Oportunidade]:
    """Roda o agente em ofertas de hotel específicas (sem triagem).

    Mesma semântica de `analisar_passagens_ids`: a chamada direta das tasks
    de busca para garantir que todo hotel recém-salvo passe pelo agente.
    """
    if not ids:
        return []
    analisados = await _ids_ja_analisados(session, "hotel")
    pendentes_ids = [i for i in ids if i not in analisados]
    if not pendentes_ids:
        return []

    stmt = select(OfertaHotel).where(OfertaHotel.id.in_(pendentes_ids))
    ofertas = list((await session.execute(stmt)).scalars().all())

    return await _analisar(
        session,
        itens=[(_item_hotel(o), o.nome_hotel, o.cidade) for o in ofertas],
        historico_fn=lambda chave: hotel_service.obter_historico_diarias(
            session, chave[0], chave[1], settings.OPORTUNIDADE_JANELA_AMOSTRAS
        ),
        forcar_todos=True,
    )


async def _analisar(session, itens, historico_fn, *, forcar_todos: bool = False) -> list[Oportunidade]:
    """Pipeline: (triagem opcional) → agente → persistência das oportunidades.

    Args:
        forcar_todos: se True, pula a triagem estatística — todos os itens
            vão para o agente. Usado quando a chamada vem direto de uma
            busca (regra: toda busca deve passar pelo agente).
    """
    candidatos: list[tuple[ItemAnalise, list[float]]] = []
    for item, chave_a, chave_b in itens:
        historico = await historico_fn((chave_a, chave_b))
        if forcar_todos:
            candidatos.append((item, historico))
            continue
        triagem = analisador.triar(
            item.preco,
            historico,
            percentil_max=settings.OPORTUNIDADE_PERCENTIL_MAX,
            zscore_max=settings.OPORTUNIDADE_ZSCORE_MAX,
            min_amostras=settings.OPORTUNIDADE_MIN_AMOSTRAS,
        )
        if triagem.eh_candidato:
            candidatos.append((item, historico))

    # Resolve a configuração do agente/workflow uma única vez por ciclo.
    workflow = await config_service.resolver_workflow(session)
    agente_cfg = None if workflow else await config_service.resolver_agente(session)

    capados = candidatos[: settings.AGENT_MAX_CANDIDATOS_POR_CICLO]
    oportunidades: list[Oportunidade] = []
    for item, historico in capados:
        resultado = await agente.analisar(
            item, historico,
            agente=agente_cfg, workflow=workflow,
            pular_triagem=forcar_todos,
        )
        oportunidade = await oportunidade_service.registrar(session, item, resultado)
        oportunidades.append(oportunidade)

    logger.info(
        "Análise concluída: %d itens, %d candidatos, %d analisados pelo agente (forcar_todos=%s).",
        len(itens), len(candidatos), len(capados), forcar_todos,
    )
    return oportunidades
