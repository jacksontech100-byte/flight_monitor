"""Serviço de notificações – Telegram e WhatsApp."""

from __future__ import annotations

import logging
from typing import Sequence

import httpx

from app.config import get_settings
from app.models.passagem import Passagem

logger = logging.getLogger(__name__)
settings = get_settings()


def _formatar_passagem(p: Passagem) -> str:
    promo_tag = " 🔥 PROMOÇÃO!" if p.eh_promocao else ""
    horario_str = p.horario.strftime("%H:%M") if p.horario else "—"
    return (
        f"✈️ {p.origem} → {p.destino}{promo_tag}\n"
        f"📅 {p.data_partida.strftime('%d/%m/%Y')} às {horario_str}\n"
        f"🏢 {p.companhia}\n"
        f"💰 R$ {p.preco:,.2f}\n"
        f"🔗 {p.url or 'sem link'}"
    )


def formatar_lista_passagens(passagens: Sequence[Passagem]) -> str:
    if not passagens:
        return "Nenhuma passagem encontrada no momento."
    linhas = [_formatar_passagem(p) for p in passagens[:10]]
    return "\n\n".join(linhas)


# ── Telegram ────────────────────────────────────────────────────────

async def enviar_telegram(chat_id: str | int, texto: str) -> bool:
    if not settings.TELEGRAM_BOT_TOKEN:
        logger.warning("TELEGRAM_BOT_TOKEN não configurado; notificação ignorada.")
        return False

    url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": texto,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            logger.info("Telegram enviado para chat_id=%s", chat_id)
            return True
    except httpx.HTTPError as exc:
        logger.error("Erro ao enviar Telegram: %s", exc)
        return False


async def notificar_telegram_promocoes(chat_id: str | int, passagens: Sequence[Passagem]) -> bool:
    texto = "🎯 <b>Promoções encontradas!</b>\n\n" + formatar_lista_passagens(passagens)
    return await enviar_telegram(chat_id, texto)


# ── WhatsApp ────────────────────────────────────────────────────────

async def enviar_whatsapp(phone: str, texto: str) -> bool:
    if not settings.WHATSAPP_API_URL or not settings.WHATSAPP_API_TOKEN:
        logger.warning("WhatsApp API não configurada; notificação ignorada.")
        return False

    url = f"{settings.WHATSAPP_API_URL}/messages"
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_API_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "text",
        "text": {"body": texto},
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            logger.info("WhatsApp enviado para %s", phone)
            return True
    except httpx.HTTPError as exc:
        logger.error("Erro ao enviar WhatsApp: %s", exc)
        return False


async def notificar_whatsapp_promocoes(phone: str, passagens: Sequence[Passagem]) -> bool:
    texto = "🎯 *Promoções encontradas!*\n\n" + formatar_lista_passagens(passagens)
    return await enviar_whatsapp(phone, texto)


# ── Broadcast para todos os usuários ativos ─────────────────────────

async def broadcast_promocoes(passagens: Sequence[Passagem], usuarios: list) -> None:
    """Envia promoções para todos os usuários ativos com canais configurados."""
    for user in usuarios:
        if user.telegram_id:
            await notificar_telegram_promocoes(user.telegram_id, passagens)
        if user.whatsapp_id:
            await notificar_whatsapp_promocoes(user.whatsapp_id, passagens)
    logger.info("Broadcast de promoções enviado para %d usuários.", len(usuarios))


# ── Oportunidades analisadas pelo agente ────────────────────────────

_EMOJI_CLASSIFICACAO = {
    "imperdivel": "🔥",
    "boa": "✅",
    "razoavel": "👍",
    "ignorar": "•",
}


def _formatar_oportunidade(op) -> str:
    emoji = _EMOJI_CLASSIFICACAO.get(op.classificacao, "•")
    icone = "✈️" if op.tipo == "passagem" else "🏨"
    return (
        f"{icone} <b>{op.titulo}</b> {emoji}\n"
        f"💰 R$ {op.preco:,.2f}  ·  score {op.score}/100 ({op.classificacao})\n"
        f"💡 {op.justificativa}\n"
        f"🔗 {op.url or 'sem link'}"
    )


def formatar_lista_oportunidades(oportunidades: Sequence) -> str:
    if not oportunidades:
        return "Nenhuma oportunidade encontrada no momento."
    linhas = [_formatar_oportunidade(o) for o in list(oportunidades)[:10]]
    return "\n\n".join(linhas)


async def notificar_telegram_oportunidades(chat_id: str | int, oportunidades: Sequence) -> bool:
    texto = "🎯 <b>Oportunidades encontradas pelo agente!</b>\n\n" + formatar_lista_oportunidades(
        oportunidades
    )
    return await enviar_telegram(chat_id, texto)


async def notificar_whatsapp_oportunidades(phone: str, oportunidades: Sequence) -> bool:
    texto = "🎯 *Oportunidades encontradas pelo agente!*\n\n" + formatar_lista_oportunidades(
        oportunidades
    )
    return await enviar_whatsapp(phone, texto)


async def broadcast_oportunidades(oportunidades: Sequence, usuarios: list) -> None:
    """Envia oportunidades aos usuários, respeitando as preferências de canal."""
    if not oportunidades:
        return
    from app.services import email_service  # import tardio evita ciclo

    for user in usuarios:
        if getattr(user, "notificar_email", False) and user.email:
            await email_service.enviar_notificacao_oportunidades(user.email, oportunidades)
        if getattr(user, "notificar_telegram", False) and user.telegram_id:
            await notificar_telegram_oportunidades(user.telegram_id, oportunidades)
        if getattr(user, "notificar_whatsapp", False) and user.whatsapp_id:
            await notificar_whatsapp_oportunidades(user.whatsapp_id, oportunidades)
    logger.info(
        "Broadcast de %d oportunidade(s) enviado para %d usuário(s).",
        len(list(oportunidades)), len(usuarios),
    )
