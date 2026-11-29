"""painel de chamadas da recepcao

Revision ID: f3a9c2b1d4e5
Revises: e7f5b1d2c3a4
Create Date: 2026-11-28 23:30:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'f3a9c2b1d4e5'
down_revision = 'e7f5b1d2c3a4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('senhas_atendimento',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('consulta_id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('dia', sa.Date(), nullable=False),
        sa.Column('senha', sa.String(length=10), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['consulta_id'], ['consultas.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('consulta_id', name='uq_senhas_atendimento_consulta'),
        sa.UniqueConstraint('unidade_id', 'dia', 'senha', name='uq_senhas_atendimento_unidade_dia'),
    )
    op.create_index('ix_senhas_atendimento_unidade_dia', 'senhas_atendimento', ['unidade_id', 'dia'])

    op.create_table('chamadas_painel',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('consulta_id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('sala_id', sa.Integer(), nullable=True),
        sa.Column('senha', sa.String(length=10), nullable=True),
        sa.Column('chamado_por_id', sa.Integer(), nullable=False),
        sa.Column('chamado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['consulta_id'], ['consultas.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['sala_id'], ['salas.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['chamado_por_id'], ['usuarios.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_chamadas_painel_consulta_id', 'chamadas_painel', ['consulta_id'])
    op.create_index('ix_chamadas_painel_unidade_em', 'chamadas_painel', ['unidade_id', 'chamado_em'])


def downgrade() -> None:
    op.drop_index('ix_chamadas_painel_unidade_em', table_name='chamadas_painel')
    op.drop_index('ix_chamadas_painel_consulta_id', table_name='chamadas_painel')
    op.drop_table('chamadas_painel')
    op.drop_index('ix_senhas_atendimento_unidade_dia', table_name='senhas_atendimento')
    op.drop_table('senhas_atendimento')
