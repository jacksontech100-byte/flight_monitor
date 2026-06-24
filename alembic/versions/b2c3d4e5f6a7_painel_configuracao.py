"""painel de configuracao

Cria as tabelas de configuração editáveis pelo painel admin
(`config_llm`, `config_prompt`, `config_tool`, `config_agente`,
`config_workflow`) e adiciona `usuarios.is_admin`.

A migração é **idempotente**: cada tabela/coluna só é criada se ainda não
existir — assim convive com o schema criado por `init_db()` (`create_all`).

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-05-20
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "b2c3d4e5f6a7"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def _inspector():
    return sa.inspect(op.get_bind())


def _tabelas() -> set[str]:
    return set(_inspector().get_table_names())


def _colunas(tabela: str) -> set[str]:
    return {c["name"] for c in _inspector().get_columns(tabela)}


def _colunas_base() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
    ]


def upgrade() -> None:
    tabelas = _tabelas()

    if "config_llm" not in tabelas:
        op.create_table(
            "config_llm",
            *_colunas_base(),
            sa.Column("nome", sa.String(length=80), nullable=False, unique=True),
            sa.Column("provider", sa.String(length=20), nullable=False),
            sa.Column("modelo", sa.String(length=100), nullable=False),
            sa.Column("api_key", sa.String(length=255), nullable=True),
            sa.Column("base_url", sa.String(length=255), nullable=True),
            sa.Column("temperatura", sa.Float(), nullable=False, server_default="0.3"),
            sa.Column("max_tokens", sa.Integer(), nullable=False, server_default="1024"),
            sa.Column("timeout", sa.Integer(), nullable=False, server_default="30"),
            sa.Column("ativo", sa.Boolean(), nullable=False, server_default="true"),
        )

    if "config_prompt" not in tabelas:
        op.create_table(
            "config_prompt",
            *_colunas_base(),
            sa.Column("nome", sa.String(length=80), nullable=False, unique=True),
            sa.Column("descricao", sa.String(length=255), nullable=True),
            sa.Column("conteudo", sa.Text(), nullable=False),
            sa.Column("ativo", sa.Boolean(), nullable=False, server_default="true"),
        )

    if "config_tool" not in tabelas:
        op.create_table(
            "config_tool",
            *_colunas_base(),
            sa.Column("nome", sa.String(length=80), nullable=False, unique=True),
            sa.Column("descricao", sa.String(length=255), nullable=True),
            sa.Column("habilitada", sa.Boolean(), nullable=False, server_default="true"),
            sa.Column("parametros", sa.JSON(), nullable=False),
        )

    if "config_agente" not in tabelas:
        op.create_table(
            "config_agente",
            *_colunas_base(),
            sa.Column("nome", sa.String(length=80), nullable=False, unique=True),
            sa.Column("descricao", sa.String(length=255), nullable=True),
            sa.Column("papel", sa.String(length=50), nullable=False, server_default="analise_oportunidade"),
            sa.Column("llm_id", sa.Integer(), sa.ForeignKey("config_llm.id", ondelete="SET NULL"), nullable=True),
            sa.Column("prompt_id", sa.Integer(), sa.ForeignKey("config_prompt.id", ondelete="SET NULL"), nullable=True),
            sa.Column("parametros", sa.JSON(), nullable=False),
            sa.Column("tools", sa.JSON(), nullable=False),
            sa.Column("ativo", sa.Boolean(), nullable=False, server_default="true"),
        )

    if "config_workflow" not in tabelas:
        op.create_table(
            "config_workflow",
            *_colunas_base(),
            sa.Column("nome", sa.String(length=80), nullable=False, unique=True),
            sa.Column("descricao", sa.String(length=255), nullable=True),
            sa.Column("papel", sa.String(length=50), nullable=False, server_default="analise_oportunidade"),
            sa.Column("etapas", sa.JSON(), nullable=False),
            sa.Column("ativo", sa.Boolean(), nullable=False, server_default="false"),
        )

    # Coluna nova numa tabela pré-existente — create_all não a adiciona.
    if "usuarios" in tabelas and "is_admin" not in _colunas("usuarios"):
        op.add_column(
            "usuarios",
            sa.Column("is_admin", sa.Boolean(), nullable=False, server_default="false"),
        )


def downgrade() -> None:
    tabelas = _tabelas()
    if "usuarios" in tabelas and "is_admin" in _colunas("usuarios"):
        op.drop_column("usuarios", "is_admin")
    for tabela in ("config_workflow", "config_agente", "config_tool", "config_prompt", "config_llm"):
        if tabela in tabelas:
            op.drop_table(tabela)
