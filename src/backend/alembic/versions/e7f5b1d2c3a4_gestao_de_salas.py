"""gestao de salas e recursos

Revision ID: e7f5b1d2c3a4
Revises: c4d5e6f7a8b9
Create Date: 2026-11-28 23:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'e7f5b1d2c3a4'
down_revision = 'c4d5e6f7a8b9'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('salas',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('nome', sa.String(length=120), nullable=False),
        sa.Column('codigo', sa.String(length=20), nullable=False),
        sa.Column('tipo', sa.String(length=20), nullable=False),
        sa.Column('ativa', sa.Boolean(), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("tipo IN ('consultorio','procedimento','outro')", name='ck_salas_tipo'),
        sa.CheckConstraint('char_length(nome) <= 120', name='ck_salas_nome'),
        sa.CheckConstraint('char_length(codigo) <= 20', name='ck_salas_codigo'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('unidade_id', 'codigo', name='uq_salas_unidade_codigo'),
    )
    op.add_column('consultas', sa.Column('sala_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'fk_consultas_sala_id_salas', 'consultas', 'salas', ['sala_id'], ['id'], ondelete='SET NULL'
    )
    op.create_index('ix_consultas_sala_id', 'consultas', ['sala_id'], unique=False)
    op.create_index(
        'uq_consultas_sala_inicio_ativa', 'consultas', ['sala_id', 'inicio'], unique=True,
        postgresql_where=sa.text("sala_id IS NOT NULL AND status IN ('marcada', 'confirmada', 'em_atendimento')"),
    )


def downgrade() -> None:
    op.drop_index('uq_consultas_sala_inicio_ativa', table_name='consultas',
                  postgresql_where=sa.text("sala_id IS NOT NULL AND status IN ('marcada', 'confirmada', 'em_atendimento')"))
    op.drop_index('ix_consultas_sala_id', table_name='consultas')
    op.drop_constraint('fk_consultas_sala_id_salas', 'consultas', type_='foreignkey')
    op.drop_column('consultas', 'sala_id')
    op.drop_table('salas')
