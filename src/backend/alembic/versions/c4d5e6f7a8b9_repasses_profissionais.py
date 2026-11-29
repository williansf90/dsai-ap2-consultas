"""repasses e comissoes dos profissionais

Revision ID: c4d5e6f7a8b9
Revises: b5c3a1d9e7f4
Create Date: 2026-11-28 22:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'c4d5e6f7a8b9'
down_revision = 'b5c3a1d9e7f4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('regras_repasses',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('profissional_id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('tipo', sa.String(length=20), nullable=False),
        sa.Column('percentual', sa.Integer(), nullable=True),
        sa.Column('valor_fixo_centavos', sa.Integer(), nullable=True),
        sa.Column('vigencia_inicio', sa.Date(), nullable=False),
        sa.Column('vigencia_fim', sa.Date(), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("tipo IN ('percentual','fixo')", name='ck_regras_repasses_tipo'),
        sa.CheckConstraint('percentual IS NULL OR percentual BETWEEN 1 AND 100', name='ck_regras_repasses_percentual'),
        sa.CheckConstraint('valor_fixo_centavos IS NULL OR valor_fixo_centavos > 0', name='ck_regras_repasses_fixo'),
        sa.CheckConstraint("(tipo = 'percentual') = (percentual IS NOT NULL)", name='ck_regras_repasses_exclusivo_percentual'),
        sa.CheckConstraint("(tipo = 'fixo') = (valor_fixo_centavos IS NOT NULL)", name='ck_regras_repasses_exclusivo_fixo'),
        sa.CheckConstraint('vigencia_fim IS NULL OR vigencia_fim >= vigencia_inicio', name='ck_regras_repasses_vigencia'),
        sa.ForeignKeyConstraint(['profissional_id'], ['profissionais.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_regras_repasses_profissional_unidade', 'regras_repasses', ['profissional_id', 'unidade_id'])

    op.create_table('repasses',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('consulta_id', sa.Integer(), nullable=False),
        sa.Column('profissional_id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('regra_id', sa.Integer(), nullable=False),
        sa.Column('valor_recebido_centavos', sa.Integer(), nullable=False),
        sa.Column('tipo_aplicado', sa.String(length=20), nullable=False),
        sa.Column('percentual_aplicado', sa.Integer(), nullable=True),
        sa.Column('valor_fixo_aplicado_centavos', sa.Integer(), nullable=True),
        sa.Column('valor_repasse_centavos', sa.Integer(), nullable=False),
        sa.Column('situacao', sa.String(length=20), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('liquidado_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('liquidado_por_id', sa.Integer(), nullable=True),
        sa.Column('liquidado_valor_centavos', sa.Integer(), nullable=True),
        sa.Column('cancelado_em', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("situacao IN ('pendente','liquidado','cancelado')", name='ck_repasses_situacao'),
        sa.CheckConstraint("tipo_aplicado IN ('percentual','fixo')", name='ck_repasses_tipo_aplicado'),
        sa.CheckConstraint('valor_recebido_centavos >= 0', name='ck_repasses_valor_recebido'),
        sa.CheckConstraint('valor_repasse_centavos >= 0', name='ck_repasses_valor_repasse'),
        sa.ForeignKeyConstraint(['consulta_id'], ['consultas.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['profissional_id'], ['profissionais.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['regra_id'], ['regras_repasses.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['liquidado_por_id'], ['usuarios.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('consulta_id', name='uq_repasses_consulta'),
    )
    op.create_index('ix_repasses_profissional_criado', 'repasses', ['profissional_id', 'criado_em'])
    op.create_index('ix_repasses_unidade_criado', 'repasses', ['unidade_id', 'criado_em'])
    op.create_index('ix_repasses_situacao', 'repasses', ['situacao'])

    op.create_table('ajustes_repasses',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('repasse_id', sa.Integer(), nullable=False),
        sa.Column('tipo', sa.String(length=30), nullable=False),
        sa.Column('valor_centavos', sa.Integer(), nullable=False),
        sa.Column('situacao', sa.String(length=20), nullable=False),
        sa.Column('motivo', sa.String(length=200), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('compensado_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('compensado_por_id', sa.Integer(), nullable=True),
        sa.CheckConstraint("tipo IN ('debito_estorno')", name='ck_ajustes_repasses_tipo'),
        sa.CheckConstraint('valor_centavos > 0', name='ck_ajustes_repasses_valor'),
        sa.CheckConstraint("situacao IN ('pendente','compensado')", name='ck_ajustes_repasses_situacao'),
        sa.ForeignKeyConstraint(['repasse_id'], ['repasses.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['compensado_por_id'], ['usuarios.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_ajustes_repasses_repasse', 'ajustes_repasses', ['repasse_id'])


def downgrade() -> None:
    op.drop_table('ajustes_repasses')
    op.drop_table('repasses')
    op.drop_table('regras_repasses')
