"""documentos e exames do prontuário

Revision ID: b8d2e6f0a1c3
Revises: a2b7c4d9e1f5
Create Date: 2026-11-29 18:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'b8d2e6f0a1c3'
down_revision = 'a2b7c4d9e1f5'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'documentos',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('paciente_id', sa.Integer(), nullable=False),
        sa.Column('consulta_id', sa.Integer(), nullable=True),
        sa.Column('titulo', sa.String(length=200), nullable=False),
        sa.Column('categoria', sa.String(length=30), nullable=False),
        sa.Column('nome_arquivo', sa.String(length=255), nullable=False),
        sa.Column('mime', sa.String(length=30), nullable=False),
        sa.Column('tamanho', sa.Integer(), nullable=False),
        sa.Column('conteudo', sa.LargeBinary(), nullable=False),
        sa.Column('enviado_por_id', sa.Integer(), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['consulta_id'], ['consultas.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['enviado_por_id'], ['usuarios.id']),
        sa.ForeignKeyConstraint(['paciente_id'], ['usuarios.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint(
            "categoria IN ('exames','laudos','encaminhamentos','receitas_externas','outros')",
            name='ck_documentos_categoria',
        ),
        sa.CheckConstraint(
            "mime IN ('application/pdf','image/jpeg','image/png')", name='ck_documentos_mime'
        ),
        sa.CheckConstraint('tamanho BETWEEN 1 AND 10485760', name='ck_documentos_tamanho'),
        sa.CheckConstraint('char_length(titulo) >= 1', name='ck_documentos_titulo'),
    )
    op.create_index('ix_documentos_paciente_id', 'documentos', ['paciente_id'], unique=False)
    op.create_index('ix_documentos_consulta_id', 'documentos', ['consulta_id'], unique=False)
    op.create_index('ix_documentos_criado_em', 'documentos', ['criado_em'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_documentos_criado_em', table_name='documentos')
    op.drop_index('ix_documentos_consulta_id', table_name='documentos')
    op.drop_index('ix_documentos_paciente_id', table_name='documentos')
    op.drop_table('documentos')
