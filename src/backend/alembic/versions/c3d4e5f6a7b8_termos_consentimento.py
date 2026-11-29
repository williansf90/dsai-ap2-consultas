"""termos de consentimento

Revision ID: c3d4e5f6a7b8
Revises: b8d2e6f0a1c3
Create Date: 2026-11-29 19:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3d4e5f6a7b8'
down_revision: Union[str, None] = 'b8d2e6f0a1c3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. termos_consentimento (sem FK de versao_atual_id ainda — referência cíclica)
    op.create_table(
        'termos_consentimento',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('versao_atual_id', sa.Integer(), nullable=True),
        sa.Column('ativo', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('criado_por_id', sa.Integer(), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_termos_consentimento_unidade_id', 'termos_consentimento', ['unidade_id'], unique=False)

    # 2. versoes_termos_consentimento (termo_id FK para termos_consentimento)
    op.create_table(
        'versoes_termos_consentimento',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('termo_id', sa.Integer(), nullable=False),
        sa.Column('numero_versao', sa.String(length=20), nullable=False),
        sa.Column('titulo', sa.String(length=200), nullable=False),
        sa.Column('categoria', sa.String(length=50), nullable=False),
        sa.Column('conteudo', sa.Text(), nullable=False),
        sa.Column('criado_por_id', sa.Integer(), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['termo_id'], ['termos_consentimento.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("char_length(numero_versao) >= 1", name='ck_versoes_numero_versao'),
        sa.CheckConstraint("char_length(titulo) >= 1", name='ck_versoes_titulo'),
        sa.CheckConstraint("char_length(categoria) >= 1", name='ck_versoes_categoria'),
        sa.CheckConstraint("char_length(conteudo) >= 1", name='ck_versoes_conteudo'),
    )
    op.create_index('ix_versoes_termo_id', 'versoes_termos_consentimento', ['termo_id'], unique=False)

    # 3. FK cíclica: versao_atual_id -> versoes_termos_consentimento.id
    op.create_foreign_key(
        'fk_termos_consentimento_versao_atual',
        'termos_consentimento', 'versoes_termos_consentimento',
        ['versao_atual_id'], ['id'],
        ondelete='SET NULL',
    )

    # 4. solicitacoes_aceite
    op.create_table(
        'solicitacoes_aceite',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('paciente_id', sa.Integer(), nullable=False),
        sa.Column('versao_termo_id', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default=sa.text("'pendente'")),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('data_expiracao', sa.DateTime(timezone=True), nullable=False),
        sa.Column('data_resposta', sa.DateTime(timezone=True), nullable=True),
        sa.Column('ip', sa.String(length=45), nullable=True),
        sa.Column('user_agent', sa.String(length=255), nullable=True),
        sa.Column('nome_declarado', sa.String(length=120), nullable=True),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['paciente_id'], ['usuarios.id']),
        sa.ForeignKeyConstraint(['versao_termo_id'], ['versoes_termos_consentimento.id']),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("status IN ('pendente','aceito','recusado','expirado')", name='ck_solicitacoes_status'),
    )
    op.create_index('ix_solicitacoes_aceite_paciente_id', 'solicitacoes_aceite', ['paciente_id'], unique=False)
    op.create_index('ix_solicitacoes_aceite_versao_termo_id', 'solicitacoes_aceite', ['versao_termo_id'], unique=False)
    op.create_index('ix_solicitacoes_aceite_token_hash', 'solicitacoes_aceite', ['token_hash'], unique=True)
    op.create_index('ix_solicitacoes_aceite_data_expiracao', 'solicitacoes_aceite', ['data_expiracao'], unique=False)
    op.create_index('ix_solicitacoes_aceite_criado_em', 'solicitacoes_aceite', ['criado_em'], unique=False)
    op.create_index('ix_solicitacoes_aceite_unidade_id', 'solicitacoes_aceite', ['unidade_id'], unique=False)
    op.create_index(
        'uq_solicitacao_pendente_por_paciente_versao',
        'solicitacoes_aceite',
        ['paciente_id', 'versao_termo_id'],
        unique=True,
        postgresql_where=sa.text("status = 'pendente'"),
    )


def downgrade() -> None:
    op.drop_constraint('fk_termos_consentimento_versao_atual', 'termos_consentimento', type_='foreignkey')
    op.drop_index('uq_solicitacao_pendente_por_paciente_versao', table_name='solicitacoes_aceite')
    op.drop_index('ix_solicitacoes_aceite_unidade_id', table_name='solicitacoes_aceite')
    op.drop_index('ix_solicitacoes_aceite_criado_em', table_name='solicitacoes_aceite')
    op.drop_index('ix_solicitacoes_aceite_data_expiracao', table_name='solicitacoes_aceite')
    op.drop_index('ix_solicitacoes_aceite_token_hash', table_name='solicitacoes_aceite')
    op.drop_index('ix_solicitacoes_aceite_versao_termo_id', table_name='solicitacoes_aceite')
    op.drop_index('ix_solicitacoes_aceite_paciente_id', table_name='solicitacoes_aceite')
    op.drop_table('solicitacoes_aceite')
    op.drop_index('ix_versoes_termo_id', table_name='versoes_termos_consentimento')
    op.drop_table('versoes_termos_consentimento')
    op.drop_index('ix_termos_consentimento_unidade_id', table_name='termos_consentimento')
    op.drop_table('termos_consentimento')
