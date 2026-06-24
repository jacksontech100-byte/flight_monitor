"""hoteis e oportunidades

Cria as tabelas do domínio de hotéis (`destinos_monitorados`, `ofertas_hotel`)
e a tabela `oportunidades` (vereditos do agente). Também torna
`passagens.rota_id` anulável — buscas vindas de agendamentos não têm rota.

A migração é **idempotente**: como o projeto também pode criar o schema via
`init_db()` (`create_all`), cada objeto só é criado se ainda não existir.

Revision ID: a1b2c3d4e5f6
Revises:
Create Date: 2026-05-20
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "a1b2c3d4e5f6"
down_revision = None
branch_labels = None
depends_on = None


def _inspector():
    return sa.inspect(op.get_bind())


def _tabelas() -> set[str]:
    return set(_inspector().get_table_names())


def _colunas(tabela: str) -> dict:
    return {c["name"]: c for c in _inspector().get_columns(tabela)}


def upgrade() -> None:
    tabelas = _tabelas()

    # ── destinos_monitorados ────────────────────────────────────────
    if "destinos_monitorados" not in tabelas:
        op.create_table(
            "destinos_monitorados",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("atualizado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("cidade", sa.String(length=120), nullable=False),
            sa.Column("pais", sa.String(length=60), nullable=False, server_default="Brasil"),
            sa.Column("check_in_inicio", sa.Date(), nullable=False),
            sa.Column("check_in_fim", sa.Date(), nullable=False),
            sa.Column("noites", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("hospedes", sa.Integer(), nullable=False, server_default="2"),
            sa.Column("preco_max_diaria", sa.Numeric(10, 2), nullable=True),
            sa.Column("ativo", sa.Boolean(), nullable=False, server_default="true"),
        )
        op.create_index("ix_destinos_monitorados_cidade", "destinos_monitorados", ["cidade"])

    # ── ofertas_hotel ───────────────────────────────────────────────
    if "ofertas_hotel" not in tabelas:
        op.create_table(
            "ofertas_hotel",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("atualizado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column(
                "destino_id", sa.Integer(),
                sa.ForeignKey("destinos_monitorados.id", ondelete="CASCADE"), nullable=True,
            ),
            sa.Column("nome_hotel", sa.String(length=200), nullable=False),
            sa.Column("cidade", sa.String(length=120), nullable=False),
            sa.Column("check_in", sa.Date(), nullable=False),
            sa.Column("check_out", sa.Date(), nullable=False),
            sa.Column("noites", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("hospedes", sa.Integer(), nullable=False, server_default="2"),
            sa.Column("preco_total", sa.Numeric(10, 2), nullable=False),
            sa.Column("preco_diaria", sa.Numeric(10, 2), nullable=False),
            sa.Column("estrelas", sa.Numeric(2, 1), nullable=True),
            sa.Column("avaliacao", sa.Numeric(3, 1), nullable=True),
            sa.Column("fonte", sa.String(length=50), nullable=False, server_default="booking"),
            sa.Column("url", sa.Text(), nullable=True),
            sa.Column("data_busca", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("eh_oportunidade", sa.Boolean(), nullable=False, server_default="false"),
        )
        op.create_index("ix_ofertas_hotel_destino_id", "ofertas_hotel", ["destino_id"])
        op.create_index("ix_ofertas_hotel_nome_hotel", "ofertas_hotel", ["nome_hotel"])
        op.create_index("ix_ofertas_hotel_cidade", "ofertas_hotel", ["cidade"])
        op.create_index("ix_ofertas_hotel_check_in", "ofertas_hotel", ["check_in"])
        op.create_index("ix_ofertas_hotel_preco_total", "ofertas_hotel", ["preco_total"])
        op.create_index("ix_ofertas_hotel_preco_diaria", "ofertas_hotel", ["preco_diaria"])

    # ── oportunidades ───────────────────────────────────────────────
    if "oportunidades" not in tabelas:
        op.create_table(
            "oportunidades",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("atualizado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("tipo", sa.String(length=20), nullable=False),
            sa.Column("ref_id", sa.Integer(), nullable=True),
            sa.Column("titulo", sa.String(length=255), nullable=False),
            sa.Column("descricao", sa.Text(), nullable=True),
            sa.Column("preco", sa.Numeric(10, 2), nullable=False),
            sa.Column("fonte", sa.String(length=50), nullable=False, server_default="-"),
            sa.Column("url", sa.Text(), nullable=True),
            sa.Column("score", sa.Integer(), nullable=False),
            sa.Column("classificacao", sa.String(length=20), nullable=False),
            sa.Column("justificativa", sa.Text(), nullable=False, server_default=""),
            sa.Column("estatisticas", sa.JSON(), nullable=False),
            sa.Column("provider", sa.String(length=30), nullable=False, server_default="estatistico"),
            sa.Column("modelo", sa.String(length=60), nullable=False, server_default="-"),
            sa.Column("notificada", sa.Boolean(), nullable=False, server_default="false"),
        )
        op.create_index("ix_oportunidades_tipo", "oportunidades", ["tipo"])
        op.create_index("ix_oportunidades_ref_id", "oportunidades", ["ref_id"])
        op.create_index("ix_oportunidades_score", "oportunidades", ["score"])
        op.create_index("ix_oportunidades_classificacao", "oportunidades", ["classificacao"])
        op.create_index("ix_oportunidades_notificada", "oportunidades", ["notificada"])

    # ── passagens.rota_id → anulável ────────────────────────────────
    if "passagens" in tabelas:
        cols = _colunas("passagens")
        if "rota_id" in cols and not cols["rota_id"]["nullable"]:
            op.alter_column("passagens", "rota_id", existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    tabelas = _tabelas()
    if "passagens" in tabelas:
        op.alter_column("passagens", "rota_id", existing_type=sa.Integer(), nullable=False)
    for tabela in ("oportunidades", "ofertas_hotel", "destinos_monitorados"):
        if tabela in tabelas:
            op.drop_table(tabela)
