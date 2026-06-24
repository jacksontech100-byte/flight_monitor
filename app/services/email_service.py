"""Serviço de envio de e-mail via SMTP."""

from __future__ import annotations

import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


async def enviar_email(destinatario: str, assunto: str, corpo_html: str) -> bool:
    """Envia e-mail via SMTP. Retorna True se enviado com sucesso."""
    if not settings.SMTP_HOST or not settings.SMTP_USER:
        logger.warning("SMTP não configurado; e-mail ignorado.")
        return False

    msg = MIMEMultipart("alternative")
    msg["Subject"] = assunto
    msg["From"] = settings.SMTP_FROM_EMAIL or settings.SMTP_USER
    msg["To"] = destinatario
    msg.attach(MIMEText(corpo_html, "html", "utf-8"))

    try:
        if settings.SMTP_USE_TLS:
            server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT)
            server.starttls()
        else:
            server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT)

        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.sendmail(msg["From"], [destinatario], msg.as_string())
        server.quit()
        logger.info("E-mail enviado para %s", destinatario)
        return True
    except Exception as exc:
        logger.error("Erro ao enviar e-mail: %s", exc)
        return False


async def enviar_notificacao_passagens(destinatario: str, passagens: list) -> bool:
    """Envia notificação de passagens encontradas por e-mail com detalhes aprimorados."""
    if not passagens:
        return False

    linhas = []
    for p in passagens[:10]:
        promo = " <span style='background-color:#FFD700;color:#000;padding:2px 6px;border-radius:4px;font-size:11px;font-weight:bold;'>🔥 PROMOÇÃO</span>" if getattr(p, "eh_promocao", False) else ""
        
        # Determina a classe com base na URL ou rota se disponível
        url = getattr(p, "url", "") or ""
        classe = "Econômica"
        if "premium" in url.lower():
            classe = "Econômica Premium"
        elif "business" in url.lower() or "executiva" in url.lower():
            classe = "Executiva"
        elif "first" in url.lower() or "primeira" in url.lower():
            classe = "Primeira Classe"

        link_compra = f"<a href='{url}' style='background-color:#007BFF;color:#fff;padding:4px 8px;text-decoration:none;border-radius:4px;font-size:12px;font-weight:bold;'>Buscar Voo</a>" if url else "-"

        linhas.append(
            f"<tr style='border-bottom: 1px solid #eee;'>"
            f"<td style='padding:12px; font-weight:bold; color:#333;'>{p.origem} → {p.destino}{promo}</td>"
            f"<td style='padding:12px; color:#28a745; font-weight:bold;'>R$ {p.preco:,.2f}</td>"
            f"<td style='padding:12px; color:#555;'>{p.companhia}</td>"
            f"<td style='padding:12px; color:#555;'>{p.data_partida.strftime('%d/%m/%Y') if p.data_partida else '-'}</td>"
            f"<td style='padding:12px; color:#555;'>{classe}</td>"
            f"<td style='padding:12px;'>{link_compra}</td>"
            f"</tr>"
        )

    corpo = f"""
    <html>
    <body style="font-family: 'Segoe UI', Arial, sans-serif; background-color: #f8f9fa; padding: 20px; margin: 0;">
      <div style="max-width: 650px; background-color: #ffffff; border-radius: 8px; padding: 24px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); margin: auto;">
        <h2 style="color: #007BFF; border-bottom: 2px solid #eef2f3; padding-bottom: 10px; margin-top: 0; display: flex; align-items: center; gap: 8px;">
          ✈️ Passagens Encontradas!
        </h2>
        <p style="color: #666; font-size: 14px;">O monitor localizou novas passagens de acordo com os critérios definidos:</p>
        <table border="0" cellpadding="0" cellspacing="0" style="width: 100%; border-collapse: collapse; font-size: 14px; margin-top: 15px;">
          <thead>
            <tr style="background-color: #f1f3f5; border-bottom: 2px solid #dee2e6; text-align: left; font-weight: bold; color: #495057;">
              <th style="padding:10px;">Rota</th>
              <th style="padding:10px;">Preço</th>
              <th style="padding:10px;">Cia Aérea</th>
              <th style="padding:10px;">Data</th>
              <th style="padding:10px;">Classe</th>
              <th style="padding:10px;">Ação</th>
            </tr>
          </thead>
          <tbody>
            {"".join(linhas)}
          </tbody>
        </table>
        <br>
        <hr style="border: 0; border-top: 1px solid #eef2f3; margin: 20px 0;">
        <p style="color: #888; font-size: 12px; text-align: center; margin-bottom: 0;">Flight Monitor Brasil &middot; Caçando as melhores tarifas automatizado</p>
      </div>
    </body>
    </html>
    """
    return await enviar_email(destinatario, "✈️ Passagens encontradas – Flight Monitor", corpo)


async def enviar_notificacao_oportunidades(destinatario: str, oportunidades: list) -> bool:
    """Envia por e-mail as oportunidades analisadas de forma detalhada pelo agente."""
    if not oportunidades:
        return False

    cartoes = []
    for op in list(oportunidades)[:10]:
        icone = "✈️" if getattr(op, "tipo", "") == "passagem" else "🏨"
        
        # Mapeamento estético para as classificações
        bg_color = "#fdf2f2" if op.classificacao == "imperdivel" else "#f3faf7" if op.classificacao == "boa" else "#fdfaf2" if op.classificacao == "razoavel" else "#f8f9fa"
        border_color = "#f05252" if op.classificacao == "imperdivel" else "#0e9f6e" if op.classificacao == "boa" else "#c27803" if op.classificacao == "razoavel" else "#e5e7eb"
        text_color = "#c81e1e" if op.classificacao == "imperdivel" else "#03543f" if op.classificacao == "boa" else "#723b13" if op.classificacao == "razoavel" else "#4b5563"
        badge_label = "🔥 IMPERDÍVEL" if op.classificacao == "imperdivel" else "✅ BOA OFERTA" if op.classificacao == "boa" else "👍 RAZOÁVEL" if op.classificacao == "razoavel" else "IGNORAR"

        url = getattr(op, "url", "") or ""
        classe = "Econômica"
        if "premium" in url.lower():
            classe = "Econômica Premium"
        elif "business" in url.lower() or "executiva" in url.lower():
            classe = "Executiva"
        elif "first" in url.lower() or "primeira" in url.lower():
            classe = "Primeira Classe"

        botao_acao = f"<div style='margin-top:10px;'><a href='{url}' style='background-color:#1a56db;color:#fff;padding:6px 14px;text-decoration:none;border-radius:4px;font-size:12px;font-weight:bold;display:inline-block;'>Aproveitar Oportunidade</a></div>" if url else ""

        cartoes.append(
            f"""
            <div style="border:1px solid {border_color}; border-left: 5px solid {border_color}; border-radius:8px; padding:16px; margin:14px 0; background-color: {bg_color}; font-family: 'Segoe UI', Arial, sans-serif;">
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                <h3 style="margin:0; color:#111827; font-size:16px;">{icone} {op.titulo}</h3>
                <span style="background-color:{border_color}; color:#fff; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:bold;">{badge_label}</span>
              </div>
              <p style="margin:4px 0; font-size: 15px;">
                Preço Caçado: <strong style="color: {text_color}; font-size: 18px;">R$ {op.preco:,.2f}</strong> &middot; 
                Score de Oportunidade: <strong>{op.score}/100</strong>
              </p>
              <p style="margin:4px 0; font-size: 13px; color:#555;">
                Classe: <strong>{classe}</strong>
              </p>
              <div style="background-color:rgba(255,255,255,0.6); padding:10px; border-radius:6px; border: 1px dashed {border_color}; margin:10px 0 6px; font-size:13px; color:#1f2937;">
                <strong>🕵️ Veredito do Caçador:</strong> {op.justificativa}
              </div>
              {botao_acao}
            </div>
            """
        )

    corpo = f"""
    <html>
    <body style="font-family: 'Segoe UI', Arial, sans-serif; background-color: #f3f4f6; padding: 20px; margin: 0;">
      <div style="max-width: 650px; background-color: #ffffff; border-radius: 10px; padding: 24px; box-shadow: 0 4px 10px rgba(0,0,0,0.06); margin: auto;">
        <div style="text-align: center; margin-bottom: 20px;">
          <h1 style="color: #1a56db; margin: 0; font-size: 24px;">🎯 Travel Deal Agent</h1>
          <p style="color: #4b5563; font-size: 14px; margin-top: 4px;">Relatório de oportunidades selecionadas a dedo pelo nosso caçador inteligente</p>
        </div>
        <p style="color: #1f2937; font-size: 14px;">Olá, nosso agente caçador de tarifas analisou o histórico de preços e encontrou excelentes ofertas para você:</p>
        
        {"".join(cartoes)}
        
        <br>
        <hr style="border: 0; border-top: 1px solid #e5e7eb; margin: 20px 0;">
        <p style="color: #9ca3af; font-size: 11px; text-align: center; margin-bottom: 0;">Travel Deal Agent &middot; Oportunidades Reais Baseadas em Estatística e IA</p>
      </div>
    </body>
    </html>
    """
    return await enviar_email(
        destinatario, "🎯 Oportunidades de viagem caçadas pelo Agente – Travel Deal Agent", corpo
    )
