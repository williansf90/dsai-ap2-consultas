"""agendamentos recorrentes

Revision ID: d9e8f7a6b5c4
Revises: c3d4e5f6a7b8
Create Date: 2026-11-29 20:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'd9e8f7a6b5c4'
down_revision: Union[str, None] = 'c3d4e5f6a7b8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'series_recorrentes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('paciente_id', sa.Integer(), nullable=False),
        sa.Column('profissional_id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('tipo_consulta_id', sa.Integer(), nullable=False),
        sa.Column('sala_id', sa.Integer(), nullable=True),
        sa.Column('data_inicial', sa.Date(), nullable=False),
        sa.Column('data_final', sa.Date(), nullable=True),
        sa.Column('quantidade_sessoes', sa.Integer(), nullable=True),
        sa.Column('periodicidade', sa.String(length=20), nullable=False),
        sa.Column('dias_semana', postgresql.ARRAY(sa.Integer()), nullable=True),
        sa.Column('horario', sa.Time(), nullable=False),
        sa.Column('duracao_min', sa.Integer(), nullable=False),
        sa.Column('observacao', sa.Text(), nullable=True),
        sa.Column('ativa', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('criado_por_id', sa.Integer(), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['paciente_id'], ['usuarios.id']),
        sa.ForeignKeyConstraint(['profissional_id'], ['profissionais.id']),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id']),
        sa.ForeignKeyConstraint(['tipo_consulta_id'], ['tipos_consulta.id']),
        sa.ForeignKeyConstraint(['sala_id'], ['salas.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['criado_por_id'], ['usuarios.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("periodicidade IN ('diaria','semanal','quinzenal','mensal')", name='ck_series_periodicidade'),
        sa.CheckConstraint('quantidade_sessoes IS NULL OR quantidade_sessoes >= 1', name='ck_series_quantidade_sessoes'),
        sa.CheckConstraint('data_final IS NULL OR quantidade_sessoes IS NOT NULL OR data_final IS NOT NULL', name='ck_series_encerramento'),
        sa.CheckConstraint(
            "(periodicidade NOT IN ('semanal','quinzenal')) OR (dias_semana IS NOT NULL AND array_length(dias_semana, 1) > 0)",
            name='ck_series_dias_semana_semanal_quinzenal',
        ),
    )
    op.create_index('ix_series_recorrentes_paciente_id', 'series_recorrentes', ['paciente_id'], unique=False)
    op.create_index('ix_series_recorrentes_profissional_id', 'series_recorrentes', ['profissional_id'], unique=False)
    op.create_index('ix_series_recorrentes_unidade_id', 'series_recorrentes', ['unidade_id'], unique=False)
    op.create_index('ix_series_recorrentes_ativa', 'series_recorrentes', ['ativa'], unique=False)

    op.add_column('consultas', sa.Column('serie_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'fk_consultas_serie_id_series_recorrentes', 'consultas', 'series_recorrentes', ['serie_id'], ['id'],
        ondelete='SET NULL',
    )
    op.create_index('ix_consultas_serie_id', 'consultas', ['serie_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_consultas_serie_id', table_name='consultas')
    op.drop_constraint('fk_consultas_serie_id_series_recorrentes', 'consultas', type_='foreignkey')
    op.drop_column('consultas', 'serie_id')
    op.drop_index('ix_series_recorrentes_ativa', table_name='series_recorrentes')
    op.drop_index('ix_series_recorrentes_unidade_id', table_name='series_recorrentes')
    op.drop_index('ix_series_recorrentes_profissional_id', table_name='series_recorrentes')
    op.drop_index('ix_series_recorrentes_paciente_id', table_name='series_recorrentes')
    op.drop_table('series_recorrentes')
