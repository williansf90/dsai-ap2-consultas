"""anamnese digital pré-consulta

Revision ID: a2b7c4d9e1f5
Revises: f3a9c2b1d4e5
Create Date: 2026-11-29 12:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = 'a2b7c4d9e1f5'
down_revision = 'f3a9c2b1d4e5'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'anamneses',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('consulta_id', sa.Integer(), nullable=False),
        sa.Column('versao', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='rascunho'),
        sa.Column('respostas', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('respondido_por_id', sa.Integer(), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('submetida_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('revisada_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('revisada_por_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['consulta_id'], ['consultas.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['respondido_por_id'], ['usuarios.id']),
        sa.ForeignKeyConstraint(['revisada_por_id'], ['usuarios.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('consulta_id', 'versao', name='uq_anamneses_consulta_versao'),
        sa.CheckConstraint("status IN ('rascunho','submetida')", name='ck_anamneses_status'),
        sa.CheckConstraint('versao >= 1', name='ck_anamneses_versao'),
        sa.CheckConstraint("jsonb_typeof(respostas) = 'object'", name='ck_anamneses_respostas_obj'),
    )
    op.create_index('ix_anamneses_consulta_id', 'anamneses', ['consulta_id'], unique=False)
    op.create_index(
        'uq_anamneses_consulta_rascunho', 'anamneses', ['consulta_id'], unique=True,
        postgresql_where=sa.text("status = 'rascunho'"),
    )


def downgrade() -> None:
    op.drop_index('uq_anamneses_consulta_rascunho', table_name='anamneses')
    op.drop_index('ix_anamneses_consulta_id', table_name='anamneses')
    op.drop_table('anamneses')
