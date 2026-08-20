"""adiciona categoria em transacoes

Revision ID: 5c3566c74428
Revises: 3f13926a1d30
Create Date: 2026-08-19 12:00:00.000000

Fase 1 — Central Financeira: adiciona o campo `categoria` às transações
para permitir o resumo de gastos por categoria e os filtros do extrato
inteligente. Transações existentes (sem categoria) recebem "Outros"
automaticamente via server_default, preservando 100% dos dados atuais.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '5c3566c74428'
down_revision = '3f13926a1d30'
branch_labels = None
depends_on = None

CATEGORIA_PADRAO = "Outros"


def upgrade():
    with op.batch_alter_table('transacoes', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('categoria', sa.String(length=30), nullable=False,
                      server_default=CATEGORIA_PADRAO)
        )
        batch_op.create_index(batch_op.f('ix_transacoes_categoria'), ['categoria'], unique=False)

    # Backfill explícito (redundante com o server_default, mas deixa claro
    # e garante compatibilidade com bancos que já tinham linhas nulas).
    transacoes = sa.table('transacoes', sa.column('categoria', sa.String))
    op.execute(
        transacoes.update()
        .where(transacoes.c.categoria.is_(None))
        .values(categoria=CATEGORIA_PADRAO)
    )


def downgrade():
    with op.batch_alter_table('transacoes', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_transacoes_categoria'))
        batch_op.drop_column('categoria')
