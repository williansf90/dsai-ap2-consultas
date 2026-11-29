"""lembretes e confirmacao de presenca

Revision ID: b5c3a1d9e7f4
Revises: 3a5b7c9d1e2f
Create Date: 2026-11-28 21:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'b5c3a1d9e7f4'
down_revision = '3a5b7c9d1e2f'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('lembretes_consulta',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('consulta_id', sa.Integer(), nullable=False),
        sa.Column('tipo', sa.String(length=3), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("tipo IN ('24h','2h')", name='ck_lembretes_tipo'),
        sa.ForeignKeyConstraint(['consulta_id'], ['consultas.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('consulta_id', 'tipo', name='uq_lembretes_consulta'),
    )
    # RSVP do paciente: registro da confirmação de presença (sem mudar o status)
    op.add_column('consultas', sa.Column('confirmacao_em', sa.DateTime(timezone=True), nullable=True))
    # novo tipo de notificação: lembrete de consulta
    op.drop_constraint('ck_notificacoes_tipo', 'notificacoes', type_='check')
    op.create_check_constraint(
        'ck_notificacoes_tipo', 'notificacoes',
        "tipo IN ('consulta_marcada', 'consulta_remarcada', 'consulta_cancelada', 'consulta_realizada', "
        "'oportunidade_vaga', 'lembrete_consulta')",
    )


def downgrade() -> None:
    op.drop_constraint('ck_notificacoes_tipo', 'notificacoes', type_='check')
    op.create_check_constraint(
        'ck_notificacoes_tipo', 'notificacoes',
        "tipo IN ('consulta_marcada', 'consulta_remarcada', 'consulta_cancelada', 'consulta_realizada', "
        "'oportunidade_vaga')",
    )
    op.drop_column('consultas', 'confirmacao_em')
    op.drop_table('lembretes_consulta')
