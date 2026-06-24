"""Configurações centrais da aplicação."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Banco de Dados ──────────────────────────────────────────────
    DATABASE_URL: str = (
        "postgresql+asyncpg://flight_monitor:flight_monitor_secret"
        "@localhost:5432/flight_monitor"
    )

    # ── Redis ───────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Telegram ────────────────────────────────────────────────────
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_WEBHOOK_SECRET: str = ""

    # ── WhatsApp ────────────────────────────────────────────────────
    WHATSAPP_API_URL: str = ""
    WHATSAPP_API_TOKEN: str = ""
    WHATSAPP_VERIFY_TOKEN: str = ""

    # ── App ─────────────────────────────────────────────────────────
    APP_ENV: str = "development"
    APP_DEBUG: bool = True
    APP_SECRET_KEY: str = "chave-secreta-mudar-em-producao"
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000

    # ── Admin (seed via scripts/create_admin.py) ────────────────────
    ADMIN_EMAIL: str = ""
    ADMIN_PASSWORD: str = ""
    ADMIN_NOME: str = "Admin"

    # ── JWT ──────────────────────────────────────────────────────────
    JWT_SECRET_KEY: str = "jwt-secret-mudar-em-producao"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── SMTP / Email ────────────────────────────────────────────────
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_USE_TLS: bool = True

    # ── Scraper (voos) ──────────────────────────────────────────────
    # Intervalo mínimo permitido entre buscas: 180 min (3 horas). Nunca menos.
    SCRAPER_INTERVAL_MINUTES: int = 180
    SCRAPER_USER_AGENT: str = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "Chrome/120.0.0.0 Safari/537.36"
    )
    PROMO_THRESHOLD_PERCENT: float = 20.0
    SERPAPI_KEY: str = ""
    # Token gratuito da API de preços do TravelPayouts (preços de voo reais).
    TRAVELPAYOUTS_TOKEN: str = ""
    # Fonte única de voos: Google Flights via biblioteca `fast-flights`.
    FLIGHT_SCRAPER_FONTES: str = "google_flights"
    # Frequência mínima (em minutos) permitida em qualquer agendamento de busca.
    FREQUENCIA_MINIMA_MINUTOS: int = 180

    # ── Scraper – Anti-bot ──────────────────────────────────────────
    # Parâmetros para reduzir a chance de bloqueio/identificação como bot.
    SCRAPER_USE_PLAYWRIGHT: bool = False
    SCRAPER_MIN_DELAY_SECONDS: float = 1.5
    SCRAPER_MAX_DELAY_SECONDS: float = 5.0
    SCRAPER_MAX_RETRIES: int = 3
    SCRAPER_TIMEOUT_SECONDS: float = 30.0
    SCRAPER_PROXY_URL: str = ""
    SCRAPER_RESPECT_ROBOTS: bool = False

    # ── Scraper – LATAM (Akamai Bot Manager) ────────────────────────
    # A LATAM usa Akamai; só o Chrome *real* em modo visível (headed),
    # controlado via CDP (não pelo launcher de automação), resolve o
    # sensor. Requer um display X — no host use o display real; em
    # servidor headless rode sob Xvfb e aponte LATAM_DISPLAY p/ ele.
    LATAM_CHROME_PATH: str = "/usr/bin/google-chrome"
    LATAM_HEADLESS: bool = False
    LATAM_DISPLAY: str = ":0"
    # Perfil persistente do Chrome. Vazio = perfil temporário a cada busca
    # (sempre começa "frio" e precisa re-resolver o sensor Akamai). Apontar para
    # um diretório fixo faz o cookie _abck já validado sobreviver entre buscas,
    # aumentando muito a taxa de sucesso. Use um dir exclusivo do scraper.
    LATAM_PROFILE_DIR: str = ""
    # Tempo de "aquecimento" na home p/ o sensor Akamai validar o _abck.
    LATAM_WARMUP_SECONDS: float = 18.0
    # Porta de debug remoto do Chrome (0 = escolhe uma porta livre).
    LATAM_DEBUG_PORT: int = 0
    # O sensor Akamai é probabilístico: cada cabine é tentada até N vezes,
    # re-aquecendo na home entre as tentativas bloqueadas (403).
    LATAM_MAX_TENTATIVAS: int = 4

    # ── Hotéis ──────────────────────────────────────────────────────
    HOTEL_SCRAPER_INTERVAL_MINUTES: int = 60
    HOTEL_SCRAPER_FONTES: str = "booking,google_hotels,trivago,decolar"

    # ── Agente de Oportunidades ─────────────────────────────────────
    AGENT_ENABLED: bool = True
    AGENT_PROVIDER: str = "gemini"  # gemini | anthropic | openai | ollama
    AGENT_MODEL: str = "gemini-2.5-flash"
    AGENT_MIN_SCORE: int = 70
    AGENT_TIMEOUT_SECONDS: float = 30.0
    AGENT_MAX_CANDIDATOS_POR_CICLO: int = 40

    ANTHROPIC_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434"

    # ── Detecção estatística de oportunidades ───────────────────────
    OPORTUNIDADE_PERCENTIL_MAX: float = 25.0
    OPORTUNIDADE_ZSCORE_MAX: float = -1.0
    OPORTUNIDADE_MIN_AMOSTRAS: int = 10
    OPORTUNIDADE_JANELA_AMOSTRAS: int = 100

    @property
    def database_url_sync(self) -> str:
        """URL síncrona para Alembic."""
        return self.DATABASE_URL.replace("+asyncpg", "+psycopg2")

    @property
    def hotel_scraper_fontes(self) -> list[str]:
        """Lista de fontes de hotel ativas, derivada de HOTEL_SCRAPER_FONTES."""
        return [f.strip().lower() for f in self.HOTEL_SCRAPER_FONTES.split(",") if f.strip()]

    @property
    def flight_scraper_fontes(self) -> list[str]:
        """Lista de fontes de voo ativas, derivada de FLIGHT_SCRAPER_FONTES."""
        return [f.strip().lower() for f in self.FLIGHT_SCRAPER_FONTES.split(",") if f.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
