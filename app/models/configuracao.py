"""Modelos de configuração do agente — editáveis pelo painel administrativo.

Toda a configuração do agente (LLMs, prompts, tools, agentes e workflows) vive
no banco para poder ser alterada em runtime pelo painel, sem deploy. O `.env`
serve apenas de *seed* inicial / fallback.
"""

from __future__ import annotations

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

# Papel padrão do agente no sistema: análise de oportunidades de viagem.
PAPEL_ANALISE = "analise_oportunidade"


class ConfigLLM(Base):
    """Perfil de um modelo de linguagem (provider + modelo + credencial)."""

    __tablename__ = "config_llm"

    nome: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    provider: Mapped[str] = mapped_column(
        String(20), nullable=False, comment="gemini | anthropic | openai | ollama"
    )
    modelo: Mapped[str] = mapped_column(String(100), nullable=False)
    api_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    base_url: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="usado pelo Ollama")
    temperatura: Mapped[float] = mapped_column(Float, default=0.3, server_default="0.3")
    max_tokens: Mapped[int] = mapped_column(Integer, default=1024, server_default="1024")
    timeout: Mapped[int] = mapped_column(Integer, default=30, server_default="30")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    def __repr__(self) -> str:
        return f"<ConfigLLM {self.nome} ({self.provider}/{self.modelo})>"


class ConfigPrompt(Base):
    """Texto de instruções (system prompt) reaproveitável pelos agentes."""

    __tablename__ = "config_prompt"

    nome: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    descricao: Mapped[str | None] = mapped_column(String(255), nullable=True)
    conteudo: Mapped[str] = mapped_column(Text, nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    def __repr__(self) -> str:
        return f"<ConfigPrompt {self.nome}>"


class ConfigTool(Base):
    """Ativação/parametrização de uma tool registrada no código.

    `nome` deve coincidir com uma chave do registro `app.agent.tools`.
    """

    __tablename__ = "config_tool"

    nome: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    descricao: Mapped[str | None] = mapped_column(String(255), nullable=True)
    habilitada: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    parametros: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    def __repr__(self) -> str:
        return f"<ConfigTool {self.nome} habilitada={self.habilitada}>"


class ConfigAgente(Base):
    """Definição de um agente: LLM + prompt + tools + parâmetros."""

    __tablename__ = "config_agente"

    nome: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    descricao: Mapped[str | None] = mapped_column(String(255), nullable=True)
    papel: Mapped[str] = mapped_column(
        String(50), nullable=False, default=PAPEL_ANALISE, server_default=PAPEL_ANALISE,
        comment="Função do agente no sistema",
    )
    llm_id: Mapped[int | None] = mapped_column(
        ForeignKey("config_llm.id", ondelete="SET NULL"), nullable=True
    )
    prompt_id: Mapped[int | None] = mapped_column(
        ForeignKey("config_prompt.id", ondelete="SET NULL"), nullable=True
    )
    parametros: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    tools: Mapped[list] = mapped_column(
        JSON, nullable=False, default=list, comment="Nomes das tools habilitadas"
    )
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    def __repr__(self) -> str:
        return f"<ConfigAgente {self.nome} papel={self.papel}>"


class ConfigWorkflow(Base):
    """Workflow sequencial: encadeia agentes em etapas ordenadas."""

    __tablename__ = "config_workflow"

    nome: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    descricao: Mapped[str | None] = mapped_column(String(255), nullable=True)
    papel: Mapped[str] = mapped_column(
        String(50), nullable=False, default=PAPEL_ANALISE, server_default=PAPEL_ANALISE
    )
    etapas: Mapped[list] = mapped_column(
        JSON, nullable=False, default=list,
        comment="Lista ordenada: [{'ordem': 1, 'agente_id': 2, 'nome': '...'}]",
    )
    ativo: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    def __repr__(self) -> str:
        return f"<ConfigWorkflow {self.nome} etapas={len(self.etapas or [])}>"
