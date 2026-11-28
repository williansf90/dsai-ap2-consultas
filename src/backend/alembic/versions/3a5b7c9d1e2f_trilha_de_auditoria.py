"""trilha de auditoria

Revision ID: 3a5b7c9d1e2f
Revises: a1b2c3d4e5f6
Create Date: 2026-11-28 18:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '3a5b7c9d1e2f'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('registros_auditoria',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('usuario_id', sa.Integer(), nullable=True),
        sa.Column('perfil', sa.String(length=20), nullable=False),
        sa.Column('acao', sa.String(length=60), nullable=False),
        sa.Column('entidade', sa.String(length=40), nullable=False),
        sa.Column('entidade_id', sa.Integer(), nullable=True),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('detalhes', postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(
            "perfil IN ('paciente','profissional','recepcao','admin','sistema')",
            name='ck_registros_auditoria_perfil',
        ),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_registros_auditoria_criado_em', 'registros_auditoria', ['criado_em'])
    op.create_index('ix_registros_auditoria_acao', 'registros_auditoria', ['acao'])
    op.create_index('ix_registros_auditoria_entidade', 'registros_auditoria', ['entidade'])
    op.create_index('ix_registros_auditoria_unidade_id', 'registros_auditoria', ['unidade_id'])
    op.create_index('ix_registros_auditoria_usuario_id', 'registros_auditoria', ['usuario_id'])


def downgrade() -> None:
    op.drop_index('ix_registros_auditoria_usuario_id', table_name='registros_auditoria')
    op.drop_index('ix_registros_auditoria_unidade_id', table_name='registros_auditoria')
    op.drop_index('ix_registros_auditoria_entidade', table_name='registros_auditoria')
    op.drop_index('ix_registros_auditoria_acao', table_name='registros_auditoria')
    op.drop_index('ix_registros_auditoria_criado_em', table_name='registros_auditoria')
    op.drop_table('registros_auditoria')
