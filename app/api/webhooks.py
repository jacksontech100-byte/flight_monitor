"""Webhooks para Telegram e WhatsApp."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_session
from app.schemas.webhook import TelegramUpdate, WhatsAppMessage
from app.services import notificacao_service, passagem_service, usuario_service

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter()


# ── Telegram ────────────────────────────────────────────────────────

@router.post("/telegram", summary="Webhook Telegram")
async def telegram_webhook(
    update: TelegramUpdate,
    session: AsyncSession = Depends(get_session),
):
    """Recebe updates do Telegram Bot API."""
    if not update.message or not update.message.text:
        return {"ok": True}

    chat_id = str(update.message.chat.id)
    texto = update.message.text.strip().lower()

    logger.info("Telegram msg de %s: %s", chat_id, texto)

    # Comandos básicos
    if texto in ("/start", "/ajuda", "/help"):
        await notificacao_service.enviar_telegram(
            chat_id,
            "✈️ <b>Monitor de Passagens Aéreas</b>\n\n"
            "Comandos:\n"
            "/promocoes – Ver promoções recentes\n"
            "/buscar GRU SSA – Buscar passagens\n"
            "/registrar – Se cadastrar para alertas",
        )

    elif texto == "/promocoes":
        promos = await passagem_service.obter_promocoes_recentes(session, 5)
        msg = notificacao_service.formatar_lista_passagens(promos)
        await notificacao_service.enviar_telegram(chat_id, msg)

    elif texto.startswith("/buscar"):
        partes = texto.split()
        if len(partes) >= 3:
            origem = partes[1].upper()
            destino = partes[2].upper()
            from app.schemas.passagem import PassagemFiltro
            filtro = PassagemFiltro(origem=origem, destino=destino, limite=5)
            resultados = await passagem_service.listar_passagens(session, filtro)
            msg = notificacao_service.formatar_lista_passagens(resultados)
            await notificacao_service.enviar_telegram(chat_id, msg)
        else:
            await notificacao_service.enviar_telegram(
                chat_id, "Uso: /buscar GRU SSA"
            )

    elif texto == "/registrar":
        user = await usuario_service.obter_por_telegram(session, chat_id)
        if user:
            await notificacao_service.enviar_telegram(chat_id, "Você já está registrado! ✅")
        else:
            from app.schemas.usuario import UsuarioCreate
            await usuario_service.criar_usuario(
                session, UsuarioCreate(telegram_id=chat_id)
            )
            await notificacao_service.enviar_telegram(
                chat_id, "Cadastro realizado! Você receberá alertas de promoções. 🎉"
            )

    return {"ok": True}


# ── WhatsApp ────────────────────────────────────────────────────────

@router.get("/whatsapp", summary="Verificação de webhook WhatsApp")
async def whatsapp_verify(
    hub_mode: str | None = Query(None, alias="hub.mode"),
    hub_challenge: str | None = Query(None, alias="hub.challenge"),
    hub_verify_token: str | None = Query(None, alias="hub.verify_token"),
):
    """Endpoint de verificação do webhook da Meta Cloud API."""
    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN:
        return Response(content=hub_challenge or "", media_type="text/plain")
    raise HTTPException(status_code=403, detail="Token de verificação inválido")


@router.post("/whatsapp", summary="Webhook WhatsApp")
async def whatsapp_webhook(
    payload: WhatsAppMessage,
    session: AsyncSession = Depends(get_session),
):
    """
    Recebe mensagens do WhatsApp.
    Suporta Meta Cloud API e provedores alternativos (Evolution API, Z-API).
    """
    logger.info("WhatsApp webhook recebido: %s", payload.model_dump_json()[:200])

    # Meta Cloud API format
    if payload.entry:
        for entry in payload.entry:
            changes = entry.get("changes", [])
            for change in changes:
                value = change.get("value", {})
                messages = value.get("messages", [])
                for msg in messages:
                    phone = msg.get("from", "")
                    text = msg.get("text", {}).get("body", "")
                    if text and phone:
                        await _processar_whatsapp(session, phone, text)

    # Formato alternativo (Evolution API, etc.)
    elif payload.data:
        phone = payload.data.get("from", payload.data.get("phone", ""))
        text = payload.data.get("text", payload.data.get("message", ""))
        if text and phone:
            await _processar_whatsapp(session, phone, text)

    return {"ok": True}


async def _processar_whatsapp(session: AsyncSession, phone: str, texto: str) -> None:
    """Processa mensagem recebida pelo WhatsApp."""
    texto = texto.strip().lower()
    logger.info("WhatsApp de %s: %s", phone, texto)

    if texto in ("oi", "olá", "ajuda", "menu"):
        await notificacao_service.enviar_whatsapp(
            phone,
            "✈️ *Monitor de Passagens Aéreas*\n\n"
            "Comandos:\n"
            "• *promocoes* – Ver promoções\n"
            "• *buscar GRU SSA* – Buscar passagens\n"
            "• *registrar* – Receber alertas",
        )

    elif texto == "promocoes":
        promos = await passagem_service.obter_promocoes_recentes(session, 5)
        msg = notificacao_service.formatar_lista_passagens(promos)
        await notificacao_service.enviar_whatsapp(phone, msg)

    elif texto.startswith("buscar"):
        partes = texto.split()
        if len(partes) >= 3:
            origem = partes[1].upper()
            destino = partes[2].upper()
            from app.schemas.passagem import PassagemFiltro
            filtro = PassagemFiltro(origem=origem, destino=destino, limite=5)
            resultados = await passagem_service.listar_passagens(session, filtro)
            msg = notificacao_service.formatar_lista_passagens(resultados)
            await notificacao_service.enviar_whatsapp(phone, msg)
        else:
            await notificacao_service.enviar_whatsapp(phone, "Uso: buscar GRU SSA")

    elif texto == "registrar":
        user = await usuario_service.obter_por_whatsapp(session, phone)
        if user:
            await notificacao_service.enviar_whatsapp(phone, "Você já está registrado! ✅")
        else:
            from app.schemas.usuario import UsuarioCreate
            await usuario_service.criar_usuario(
                session, UsuarioCreate(whatsapp_id=phone)
            )
            await notificacao_service.enviar_whatsapp(
                phone, "Cadastro realizado! Você receberá alertas de promoções. 🎉"
            )
