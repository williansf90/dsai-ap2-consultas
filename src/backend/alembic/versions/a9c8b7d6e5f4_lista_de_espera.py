"""lista de espera

Revision ID: a9c8b7d6e5f4
Revises: f1e2d3c4b5a6
Create Date: 2026-11-15 21:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'a9c8b7d6e5f4'
down_revision = 'f1e2d3c4b5a6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('inscricoes_espera',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('paciente_id', sa.Integer(), nullable=False),
        sa.Column('especialidade_id', sa.Integer(), nullable=False),
        sa.Column('tipo_consulta_id', sa.Integer(), nullable=True),
        sa.Column('profissional_id', sa.Integer(), nullable=True),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('data_inicio', sa.Date(), nullable=False),
        sa.Column('data_fim', sa.Date(), nullable=False),
        sa.Column('periodo', sa.String(length=10), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("status IN ('ativa', 'cancelada', 'expirada')", name='ck_inscricoes_status'),
        sa.CheckConstraint("periodo IS NULL OR periodo IN ('manha', 'tarde', 'noite')", name='ck_inscricoes_periodo'),
        sa.CheckConstraint('data_inicio <= data_fim', name='ck_inscricoes_datas'),
        sa.ForeignKeyConstraint(['especialidade_id'], ['especialidades.id'], ),
        sa.ForeignKeyConstraint(['paciente_id'], ['usuarios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['profissional_id'], ['profissionais.id'], ),
        sa.ForeignKeyConstraint(['tipo_consulta_id'], ['tipos_consulta.id'], ),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_inscricoes_espera_paciente_id', 'inscricoes_espera', ['paciente_id'], unique=False)
    op.create_index('ix_inscricoes_espera_status_data_fim', 'inscricoes_espera', ['status', 'data_fim'], unique=False)
    op.create_index('ix_inscricoes_espera_especialidade_status', 'inscricoes_espera', ['especialidade_id', 'status'], unique=False)
    op.create_index(
        'uq_inscricoes_ativas', 'inscricoes_espera',
        ['paciente_id', 'especialidade_id', sa.text('COALESCE(tipo_consulta_id, 0)'),
         sa.text('COALESCE(profissional_id, 0)'), sa.text('COALESCE(unidade_id, 0)'),
         'data_inicio', 'data_fim', 'periodo'],
        unique=True, postgresql_where=sa.text("status = 'ativa'"),
    )

    op.create_table('ofertas_vaga',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('inscricao_id', sa.Integer(), nullable=False),
        sa.Column('consulta_origem_id', sa.Integer(), nullable=False),
        sa.Column('consulta_criada_id', sa.Integer(), nullable=True),
        sa.Column('profissional_id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('tipo_consulta_id', sa.Integer(), nullable=False),
        sa.Column('inicio', sa.DateTime(timezone=True), nullable=False),
        sa.Column('fim', sa.DateTime(timezone=True), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('expira_em', sa.DateTime(timezone=True), nullable=False),
        sa.Column('respondida_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("status IN ('pendente', 'aceita', 'recusada', 'expirada', 'indisponivel')", name='ck_ofertas_status'),
        sa.CheckConstraint('inicio < fim', name='ck_ofertas_intervalo'),
        sa.ForeignKeyConstraint(['consulta_criada_id'], ['consultas.id'], ),
        sa.ForeignKeyConstraint(['consulta_origem_id'], ['consultas.id'], ),
        sa.ForeignKeyConstraint(['inscricao_id'], ['inscricoes_espera.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['profissional_id'], ['profissionais.id'], ),
        sa.ForeignKeyConstraint(['tipo_consulta_id'], ['tipos_consulta.id'], ),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('inscricao_id', 'consulta_origem_id', name='uq_ofertas_inscricao_vaga'),
    )
    op.create_index('ix_ofertas_vaga_inscricao_id', 'ofertas_vaga', ['inscricao_id'], unique=False)
    op.create_index('ix_ofertas_vaga_status_expiracao', 'ofertas_vaga', ['status', 'expira_em'], unique=False)
    op.create_index('ix_ofertas_vaga_consulta_origem_id', 'ofertas_vaga', ['consulta_origem_id'], unique=False)
    op.create_index('ix_ofertas_vaga_profissional_id', 'ofertas_vaga', ['profissional_id'], unique=False)
    op.create_index(
        'uq_ofertas_pendentes_inicio', 'ofertas_vaga', ['profissional_id', 'inicio'],
        unique=True, postgresql_where=sa.text("status = 'pendente'"),
    )

    # notificações: referência opcional à oferta + novo tipo de notificação
    op.add_column('notificacoes', sa.Column('oferta_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_notificacoes_oferta_id', 'notificacoes', 'ofertas_vaga', ['oferta_id'], ['id'], ondelete='SET NULL')
    op.drop_constraint('ck_notificacoes_tipo', 'notificacoes', type_='check')
    op.create_check_constraint(
        'ck_notificacoes_tipo', 'notificacoes',
        "tipo IN ('consulta_marcada', 'consulta_remarcada', 'consulta_cancelada', 'consulta_realizada', 'oportunidade_vaga')",
    )


def downgrade() -> None:
    op.drop_constraint('ck_notificacoes_tipo', 'notificacoes', type_='check')
    op.create_check_constraint(
        'ck_notificacoes_tipo', 'notificacoes',
        "tipo IN ('consulta_marcada', 'consulta_remarcada', 'consulta_cancelada', 'consulta_realizada')",
    )
    op.drop_constraint('fk_notificacoes_oferta_id', 'notificacoes', type_='foreignkey')
    op.drop_column('notificacoes', 'oferta_id')
    op.drop_index('uq_ofertas_pendentes_inicio', table_name='ofertas_vaga')
    op.drop_index('ix_ofertas_vaga_profissional_id', table_name='ofertas_vaga')
    op.drop_index('ix_ofertas_vaga_consulta_origem_id', table_name='ofertas_vaga')
    op.drop_index('ix_ofertas_vaga_status_expiracao', table_name='ofertas_vaga')
    op.drop_index('ix_ofertas_vaga_inscricao_id', table_name='ofertas_vaga')
    op.drop_table('ofertas_vaga')
    op.drop_index('uq_inscricoes_ativas', table_name='inscricoes_espera')
    op.drop_index('ix_inscricoes_espera_especialidade_status', table_name='inscricoes_espera')
    op.drop_index('ix_inscricoes_espera_status_data_fim', table_name='inscricoes_espera')
    op.drop_index('ix_inscricoes_espera_paciente_id', table_name='inscricoes_espera')
    op.drop_table('inscricoes_espera')
