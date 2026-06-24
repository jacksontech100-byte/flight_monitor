"""Schemas Pydantic para as entidades de configuração do painel admin."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

_PROVIDER = "^(gemini|anthropic|openai|ollama)$"


# ── LLM ─────────────────────────────────────────────────────────────
class LLMBase(BaseModel):
    nome: str = Field(..., min_length=2, max_length=80)
    provider: str = Field(..., pattern=_PROVIDER)
    modelo: str = Field(..., min_length=1, max_length=100)
    api_key: str | None = Field(None, max_length=255)
    base_url: str | None = Field(None, max_length=255)
    temperatura: float = Field(0.3, ge=0, le=2)
    max_tokens: int = Field(1024, ge=1, le=32000)
    timeout: int = Field(30, ge=1, le=300)
    ativo: bool = True


class LLMCreate(LLMBase):
    pass


class LLMUpdate(BaseModel):
    nome: str | None = Field(None, min_length=2, max_length=80)
    provider: str | None = Field(None, pattern=_PROVIDER)
    modelo: str | None = Field(None, min_length=1, max_length=100)
    api_key: str | None = None
    base_url: str | None = None
    temperatura: float | None = Field(None, ge=0, le=2)
    max_tokens: int | None = Field(None, ge=1, le=32000)
    timeout: int | None = Field(None, ge=1, le=300)
    ativo: bool | None = None


class LLMOut(LLMBase):
    id: int
    criado_em: datetime
    model_config = {"from_attributes": True}


# ── Prompt ──────────────────────────────────────────────────────────
class PromptBase(BaseModel):
    nome: str = Field(..., min_length=2, max_length=80)
    descricao: str | None = Field(None, max_length=255)
    conteudo: str = Field(..., min_length=1)
    ativo: bool = True


class PromptCreate(PromptBase):
    pass


class PromptUpdate(BaseModel):
    nome: str | None = Field(None, min_length=2, max_length=80)
    descricao: str | None = None
    conteudo: str | None = Field(None, min_length=1)
    ativo: bool | None = None


class PromptOut(PromptBase):
    id: int
    criado_em: datetime
    model_config = {"from_attributes": True}


# ── Tool ────────────────────────────────────────────────────────────
class ToolUpdate(BaseModel):
    descricao: str | None = None
    habilitada: bool | None = None
    parametros: dict | None = None


class ToolOut(BaseModel):
    id: int
    nome: str
    descricao: str | None = None
    habilitada: bool
    parametros: dict
    model_config = {"from_attributes": True}


# ── Agente ──────────────────────────────────────────────────────────
class AgenteBase(BaseModel):
    nome: str = Field(..., min_length=2, max_length=80)
    descricao: str | None = Field(None, max_length=255)
    papel: str = Field("analise_oportunidade", max_length=50)
    llm_id: int | None = None
    prompt_id: int | None = None
    parametros: dict = Field(default_factory=dict)
    tools: list[str] = Field(default_factory=list)
    ativo: bool = True


class AgenteCreate(AgenteBase):
    pass


class AgenteUpdate(BaseModel):
    nome: str | None = Field(None, min_length=2, max_length=80)
    descricao: str | None = None
    papel: str | None = Field(None, max_length=50)
    llm_id: int | None = None
    prompt_id: int | None = None
    parametros: dict | None = None
    tools: list[str] | None = None
    ativo: bool | None = None


class AgenteOut(AgenteBase):
    id: int
    criado_em: datetime
    model_config = {"from_attributes": True}


# ── Workflow ────────────────────────────────────────────────────────
class WorkflowBase(BaseModel):
    nome: str = Field(..., min_length=2, max_length=80)
    descricao: str | None = Field(None, max_length=255)
    papel: str = Field("analise_oportunidade", max_length=50)
    etapas: list[dict] = Field(default_factory=list)
    ativo: bool = False


class WorkflowCreate(WorkflowBase):
    pass


class WorkflowUpdate(BaseModel):
    nome: str | None = Field(None, min_length=2, max_length=80)
    descricao: str | None = None
    papel: str | None = Field(None, max_length=50)
    etapas: list[dict] | None = None
    ativo: bool | None = None


class WorkflowOut(WorkflowBase):
    id: int
    criado_em: datetime
    model_config = {"from_attributes": True}
