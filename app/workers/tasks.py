"""
Tarefas agendadas do Taskiq.

Para rodar o worker:
    taskiq worker app.workers.tasks:broker

Para agendar periodicamente (via scheduler):
    taskiq scheduler app.workers.tasks:scheduler
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

from taskiq import TaskiqScheduler
from taskiq.schedule_sources import LabelScheduleSource

from app.config import get_settings
from app.workers.broker import broker

logger = logging.getLogger(__name__)
settings = get_settings()

# Scheduler com labels
scheduler = TaskiqScheduler(broker=broker, sources=[LabelScheduleSource(broker)])


def _cron_expr(minutos: int) -> str:
    """Monta um cron válido a partir de um intervalo em minutos.

    O campo de minutos do cron só aceita 0–59, então um intervalo de 180 min
    não pode ser `*/180 * * * *`. Para intervalos >= 60 min usamos o campo de
    horas; para 1440 min, rodamos uma vez por dia.
    """
    minutos = max(1, minutos)
    if minutos < 60:
        return f"*/{minutos} * * * *"
    if minutos >= 1440:
        return "0 0 * * *"
    horas = max(1, minutos // 60)
    return f"0 */{horas} * * *"


@broker.task(
    task_name="buscar_passagens_todas_rotas",
    schedule=[{"cron": _cron_expr(settings.SCRAPER_INTERVAL_MINUTES)}],
)
async def buscar_passagens_todas_rotas() -> dict:
    """
    Tarefa periódica: busca passagens para todas as rotas ativas.
    Salva no banco e notifica usuários sobre promoções.
    """
    from app.database import get_session_ctx
    from app.models.rota import RotaMonitorada
    from app.scrapers.manager import ScraperManager
    from app.services import (
        analise_service,
        notificacao_service,
        passagem_service,
        usuario_service,
    )

    from sqlalchemy import select

    logger.info("=== Iniciando busca de passagens para todas as rotas ===")

    manager = ScraperManager()
    total_passagens = 0
    total_promocoes = 0

    async with get_session_ctx() as session:
        # Busca rotas ativas
        result = await session.execute(
            select(RotaMonitorada).where(RotaMonitorada.ativa.is_(True))
        )
        rotas = result.scalars().all()
        logger.info("Rotas ativas encontradas: %d", len(rotas))

        todas_promocoes = []

        for rota in rotas:
            try:
                # Gera datas para buscar (cada dia na janela)
                datas = _gerar_datas(rota.data_inicio, rota.data_fim)

                for data_ida in datas:
                    resultados = await manager.buscar_todos(
                        origem=rota.origem,
                        destino=rota.destino,
                        data_ida=data_ida,
                    )

                    if not resultados:
                        continue

                    # Filtra por preço máximo se definido
                    if rota.preco_maximo:
                        resultados = [
                            r for r in resultados if r.preco <= rota.preco_maximo
                        ]

                    # Salva no banco
                    passagens_dict = [r.to_dict() for r in resultados]
                    novas = await passagem_service.salvar_passagens(
                        session, passagens_dict, rota.id
                    )

                    total_passagens += len(novas)
                    promos = [p for p in novas if p.eh_promocao]
                    total_promocoes += len(promos)
                    todas_promocoes.extend(promos)

                    # Agente analisa toda passagem recém-salva.
                    await session.flush()
                    await analise_service.analisar_passagens_ids(
                        session, [p.id for p in novas]
                    )

                    logger.info(
                        "Rota %s→%s (%s): %d passagens, %d promoções",
                        rota.origem, rota.destino, data_ida, len(novas), len(promos),
                    )

            except Exception as exc:
                logger.error("Erro na rota %s: %s", rota, exc, exc_info=True)
                continue

        # Notifica usuários sobre promoções encontradas
        if todas_promocoes:
            usuarios = await usuario_service.listar_usuarios(session, apenas_ativos=True)
            await notificacao_service.broadcast_promocoes(todas_promocoes, list(usuarios))

    resumo = {
        "rotas_processadas": len(rotas),
        "total_passagens": total_passagens,
        "total_promocoes": total_promocoes,
    }
    logger.info("=== Busca finalizada: %s ===", resumo)
    return resumo


@broker.task(
    task_name="processar_agendamentos_usuarios",
    schedule=[{"cron": "* * * * *"}],
)
async def processar_agendamentos_usuarios() -> dict:
    """
    Tarefa periódica: processa agendamentos de usuários cuja
    proxima_execucao já passou.
    """
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import select

    from app.database import get_session_ctx
    from app.models.agendamento import Agendamento
    from app.models.usuario import Usuario
    from app.scrapers.manager import ScraperManager
    from app.services import (
        analise_service,
        email_service,
        notificacao_service,
        passagem_service,
    )

    logger.info("=== Processando agendamentos de usuários ===")
    now = datetime.now(timezone.utc)
    manager = ScraperManager()
    processados = 0

    async with get_session_ctx() as session:
        result = await session.execute(
            select(Agendamento).where(
                Agendamento.ativo.is_(True),
                Agendamento.proxima_execucao <= now,
            )
        )
        agendamentos = result.scalars().all()
        logger.info("Agendamentos pendentes: %d", len(agendamentos))

        for ag in agendamentos:
            try:
                user = await session.get(Usuario, ag.user_id)
                resultados = await manager.buscar_todos(
                    origem=ag.origem,
                    destino=ag.destino,
                    data_ida=ag.data_ida,
                )
                if ag.preco_maximo:
                    resultados = [r for r in resultados if r.preco <= float(ag.preco_maximo)]

                if resultados:
                    passagens_dict = [r.to_dict() for r in resultados]
                    novas = await passagem_service.salvar_passagens(session, passagens_dict)
                    promos = [p for p in novas if p.eh_promocao]

                    # Agente analisa toda passagem recém-salva.
                    await session.flush()
                    await analise_service.analisar_passagens_ids(
                        session, [p.id for p in novas]
                    )

                    # Notificar usuário conforme preferências
                    passagens_notif = promos if (user and user.apenas_promocoes) else novas
                    if passagens_notif and user:
                        if user.notificar_email and user.email:
                            await email_service.enviar_notificacao_passagens(user.email, passagens_notif)
                        if user.notificar_telegram and user.telegram_id:
                            await notificacao_service.notificar_telegram_promocoes(
                                user.telegram_id, passagens_notif
                            )
                        if user.notificar_whatsapp and user.whatsapp_id:
                            await notificacao_service.notificar_whatsapp_promocoes(
                                user.whatsapp_id, passagens_notif
                            )

                # Atualizar proxima_execucao ou desativar se imediato
                if ag.tipo == "imediato":
                    ag.ativo = False
                else:
                    ag.proxima_execucao = now + timedelta(minutes=ag.frequencia)

                processados += 1
                logger.info("Agendamento %d processado: %s→%s", ag.id, ag.origem, ag.destino)
            except Exception as exc:
                logger.error("Erro no agendamento %d: %s", ag.id, exc, exc_info=True)
                continue

    logger.info("=== Agendamentos processados: %d ===", processados)
    return {"processados": processados}


@broker.task(task_name="buscar_agendamento_especifico")
async def buscar_agendamento_especifico(agendamento_id: int) -> dict:
    """Processa um agendamento específico sob demanda."""
    from app.database import get_session_ctx
    from app.models.agendamento import Agendamento
    from app.models.usuario import Usuario
    from app.scrapers.manager import ScraperManager
    from app.services import (
        analise_service,
        email_service,
        notificacao_service,
        passagem_service,
    )

    manager = ScraperManager()

    async with get_session_ctx() as session:
        ag = await session.get(Agendamento, agendamento_id)
        if not ag:
            return {"erro": f"Agendamento {agendamento_id} não encontrado"}

        user = await session.get(Usuario, ag.user_id)
        resultados = await manager.buscar_todos(
            origem=ag.origem, destino=ag.destino, data_ida=ag.data_ida,
        )
        if ag.preco_maximo:
            resultados = [r for r in resultados if r.preco <= float(ag.preco_maximo)]

        total = 0
        oportunidades: list = []
        if resultados:
            passagens_dict = [r.to_dict() for r in resultados]
            novas = await passagem_service.salvar_passagens(session, passagens_dict)
            total = len(novas)

            # Toda passagem recém-salva deve passar pelo agente — regra do
            # produto. O agente avalia score + classificação e persiste
            # como Oportunidade.
            await session.flush()
            oportunidades = await analise_service.analisar_passagens_ids(
                session, [p.id for p in novas]
            )

            if user and novas:
                passagens_notif = [p for p in novas if p.eh_promocao] if user.apenas_promocoes else novas
                if passagens_notif:
                    if user.notificar_email and user.email:
                        await email_service.enviar_notificacao_passagens(user.email, passagens_notif)
                    if user.notificar_telegram and user.telegram_id:
                        await notificacao_service.notificar_telegram_promocoes(user.telegram_id, passagens_notif)
                    if user.notificar_whatsapp and user.whatsapp_id:
                        await notificacao_service.notificar_whatsapp_promocoes(user.whatsapp_id, passagens_notif)

        if ag.tipo == "imediato":
            ag.ativo = False

    return {
        "agendamento_id": agendamento_id,
        "passagens_encontradas": total,
        "oportunidades_analisadas": len(oportunidades),
    }


@broker.task(task_name="buscar_rota_especifica")
async def buscar_rota_especifica(rota_id: int) -> dict:
    """Busca passagens para uma rota específica (sob demanda)."""
    from app.database import get_session_ctx
    from app.services import analise_service, passagem_service, rota_service
    from app.scrapers.manager import ScraperManager

    manager = ScraperManager()

    async with get_session_ctx() as session:
        rota = await rota_service.obter_rota(session, rota_id)
        if not rota:
            return {"erro": f"Rota {rota_id} não encontrada"}

        datas = _gerar_datas(rota.data_inicio, rota.data_fim)
        total = 0
        oportunidades_total = 0

        for data_ida in datas:
            resultados = await manager.buscar_todos(
                origem=rota.origem,
                destino=rota.destino,
                data_ida=data_ida,
            )
            passagens_dict = [r.to_dict() for r in resultados]
            novas = await passagem_service.salvar_passagens(session, passagens_dict, rota.id)
            total += len(novas)

            # Agente analisa toda passagem recém-salva.
            await session.flush()
            oportunidades = await analise_service.analisar_passagens_ids(
                session, [p.id for p in novas]
            )
            oportunidades_total += len(oportunidades)

    return {
        "rota_id": rota_id,
        "passagens_encontradas": total,
        "oportunidades_analisadas": oportunidades_total,
    }


def _gerar_datas(inicio: date, fim: date, max_dias: int = 7) -> list[date]:
    """
    Gera lista de datas para buscar, limitando a max_dias por execução
    para não sobrecarregar os scrapers.
    """
    hoje = date.today()
    data_inicio = max(inicio, hoje)
    data_fim = min(fim, data_inicio + timedelta(days=max_dias - 1))

    datas = []
    atual = data_inicio
    while atual <= data_fim:
        datas.append(atual)
        atual += timedelta(days=1)

    return datas


@broker.task(
    task_name="buscar_hoteis_todos_destinos",
    schedule=[{"cron": _cron_expr(settings.HOTEL_SCRAPER_INTERVAL_MINUTES)}],
)
async def buscar_hoteis_todos_destinos() -> dict:
    """Tarefa periódica: busca ofertas de hotel para todos os destinos ativos."""
    from sqlalchemy import select

    from app.database import get_session_ctx
    from app.models.destino import DestinoMonitorado
    from app.scrapers.hoteis.manager import HotelScraperManager
    from app.services import analise_service, hotel_service

    logger.info("=== Iniciando busca de hotéis para todos os destinos ===")
    manager = HotelScraperManager()
    total_ofertas = 0
    destinos: list = []

    async with get_session_ctx() as session:
        result = await session.execute(
            select(DestinoMonitorado).where(DestinoMonitorado.ativo.is_(True))
        )
        destinos = list(result.scalars().all())
        logger.info("Destinos ativos encontrados: %d", len(destinos))

        for destino in destinos:
            try:
                for check_in in _gerar_datas(destino.check_in_inicio, destino.check_in_fim):
                    check_out = check_in + timedelta(days=destino.noites)
                    ofertas = await manager.buscar_todos(
                        cidade=destino.cidade,
                        check_in=check_in,
                        check_out=check_out,
                        hospedes=destino.hospedes,
                    )
                    if destino.preco_max_diaria:
                        ofertas = [
                            o for o in ofertas if o.preco_diaria <= destino.preco_max_diaria
                        ]
                    if not ofertas:
                        continue
                    novas = await hotel_service.salvar_ofertas(
                        session, [o.to_dict() for o in ofertas], destino.id
                    )
                    total_ofertas += len(novas)

                    # Agente analisa todo hotel recém-salvo.
                    await session.flush()
                    await analise_service.analisar_hoteis_ids(
                        session, [o.id for o in novas]
                    )

                    logger.info(
                        "Destino %s (%s): %d ofertas salvas",
                        destino.cidade, check_in, len(novas),
                    )
            except Exception as exc:
                logger.error("Erro no destino %s: %s", destino, exc, exc_info=True)
                continue

    resumo = {"destinos_processados": len(destinos), "total_ofertas": total_ofertas}
    logger.info("=== Busca de hotéis finalizada: %s ===", resumo)
    return resumo


@broker.task(task_name="buscar_hoteis_destino_especifico")
async def buscar_hoteis_destino_especifico(destino_id: int) -> dict:
    """Busca ofertas de hotel para um destino específico (sob demanda).

    Disparada quando um destino é criado: percorre toda a janela de check-in
    do destino e persiste as ofertas encontradas.
    """
    from app.database import get_session_ctx
    from app.models.destino import DestinoMonitorado
    from app.scrapers.hoteis.manager import HotelScraperManager
    from app.services import analise_service, hotel_service

    logger.info("=== Buscando hotéis para destino %d ===", destino_id)
    manager = HotelScraperManager()
    total = 0
    oportunidades_total = 0

    async with get_session_ctx() as session:
        destino = await session.get(DestinoMonitorado, destino_id)
        if not destino:
            return {"erro": f"Destino {destino_id} não encontrado"}

        for check_in in _gerar_datas(destino.check_in_inicio, destino.check_in_fim):
            check_out = check_in + timedelta(days=destino.noites)
            try:
                ofertas = await manager.buscar_todos(
                    cidade=destino.cidade,
                    check_in=check_in,
                    check_out=check_out,
                    hospedes=destino.hospedes,
                )
            except Exception as exc:
                logger.error(
                    "Erro buscando hotéis destino %d em %s: %s",
                    destino_id, check_in, exc,
                )
                continue

            if destino.preco_max_diaria:
                ofertas = [
                    o for o in ofertas if o.preco_diaria <= destino.preco_max_diaria
                ]
            if not ofertas:
                continue
            novas = await hotel_service.salvar_ofertas(
                session, [o.to_dict() for o in ofertas], destino.id
            )
            total += len(novas)

            # Agente analisa todo hotel recém-salvo.
            await session.flush()
            ops = await analise_service.analisar_hoteis_ids(
                session, [o.id for o in novas]
            )
            oportunidades_total += len(ops)

    logger.info(
        "=== Destino %d: %d ofertas salvas, %d analisadas ===",
        destino_id, total, oportunidades_total,
    )
    return {
        "destino_id": destino_id,
        "ofertas_encontradas": total,
        "oportunidades_analisadas": oportunidades_total,
    }


@broker.task(
    task_name="analisar_oportunidades",
    schedule=[{"cron": "*/15 * * * *"}],
)
async def analisar_oportunidades() -> dict:
    """Tarefa periódica: o agente analisa passagens e hotéis recém-coletados,
    registra as oportunidades e notifica os usuários sobre as novas."""
    from app.database import get_session_ctx
    from app.services import (
        analise_service,
        notificacao_service,
        oportunidade_service,
        usuario_service,
    )

    logger.info("=== Iniciando análise de oportunidades pelo agente ===")
    resumo = {"oportunidades_passagens": 0, "oportunidades_hoteis": 0, "notificadas": 0}

    async with get_session_ctx() as session:
        passagens_ops = await analise_service.analisar_passagens_pendentes(session)
        hoteis_ops = await analise_service.analisar_hoteis_pendentes(session)

        nao_notificadas = list(await oportunidade_service.listar_nao_notificadas(session))
        if nao_notificadas:
            usuarios = await usuario_service.listar_usuarios(session, apenas_ativos=True)
            await notificacao_service.broadcast_oportunidades(nao_notificadas, list(usuarios))
            await oportunidade_service.marcar_notificadas(
                session, [o.id for o in nao_notificadas]
            )

        resumo = {
            "oportunidades_passagens": len(passagens_ops),
            "oportunidades_hoteis": len(hoteis_ops),
            "notificadas": len(nao_notificadas),
        }

    logger.info("=== Análise de oportunidades finalizada: %s ===", resumo)
    return resumo
