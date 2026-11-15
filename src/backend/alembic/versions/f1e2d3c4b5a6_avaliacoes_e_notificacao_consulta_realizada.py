"""avaliacoes e notificacao consulta_realizada

Revision ID: f1e2d3c4b5a6
Revises: d4a8c1e6b3f2
Create Date: 2026-11-15 14:30:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'f1e2d3c4b5a6'
down_revision = 'd4a8c1e6b3f2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('avaliacoes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('consulta_id', sa.Integer(), nullable=False),
        sa.Column('nota', sa.Integer(), nullable=False),
        sa.Column('comentario', sa.Text(), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('nota BETWEEN 1 AND 5', name='ck_avaliacoes_nota'),
        sa.CheckConstraint('comentario IS NULL OR char_length(comentario) <= 1000', name='ck_avaliacoes_comentario'),
        sa.ForeignKeyConstraint(['consulta_id'], ['consultas.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('consulta_id', name='uq_avaliacoes_consulta'),
    )
    # novo tipo de notificação: convite para avaliar após a conclusão do atendimento
    op.drop_constraint('ck_notificacoes_tipo', 'notificacoes', type_='check')
    op.create_check_constraint(
        'ck_notificacoes_tipo', 'notificacoes',
        "tipo IN ('consulta_marcada', 'consulta_remarcada', 'consulta_cancelada', 'consulta_realizada')",
    )


def downgrade() -> None:
    op.drop_constraint('ck_notificacoes_tipo', 'notificacoes', type_='check')
    op.create_check_constraint(
        'ck_notificacoes_tipo', 'notificacoes',
        "tipo IN ('consulta_marcada', 'consulta_remarcada', 'consulta_cancelada')",
    )
    op.drop_table('avaliacoes')
