"""integracoes: central de integracoes e automacoes

Revision ID: 1a2b3c4d5e6f7a8b
Revises: f7a1b2c3d4e5f6a7
Create Date: 2026-11-30 12:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '1a2b3c4d5e6f7a8b'
down_revision = 'f7a1b2c3d4e5f6a7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ---------- configuracoes ----------
    op.create_table(
        'integracoes_configuracao',
        sa.Column('chave', sa.String(length=100), nullable=False),
        sa.Column('valor', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('chave', name='pk_integracoes_configuracao'),
    )

    # ---------- tokens de API ----------
    op.create_table(
        'integracoes_token_api',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('usuario_id', sa.Integer(), nullable=True),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('nome', sa.String(length=120), nullable=False),
        sa.Column('finalidade', sa.String(length=120), nullable=False),
        sa.Column('escopos', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('expira_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('revogado_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('ultimo_uso_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('ativo', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ondelete='CASCADE', name='fk_integracoes_token_api_usuario_id'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE', name='fk_integracoes_token_api_unidade_id'),
        sa.PrimaryKeyConstraint('id', name='pk_integracoes_token_api'),
        sa.UniqueConstraint('token_hash', name='uq_integracoes_token_api_token_hash'),
    )
    op.create_index('ix_integracoes_token_api_token_hash', 'integracoes_token_api', ['token_hash'])
    op.create_index('ix_integracoes_token_api_usuario_id', 'integracoes_token_api', ['usuario_id'])
    op.create_index('ix_integracoes_token_api_unidade_id', 'integracoes_token_api', ['unidade_id'])
    op.create_index('ix_integracoes_token_api_ativo', 'integracoes_token_api', ['ativo'])

    # ---------- webhooks ----------
    op.create_table(
        'integracoes_webhook',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('nome', sa.String(length=120), nullable=False),
        sa.Column('descricao', sa.String(length=255), nullable=True),
        sa.Column('url', sa.String(length=500), nullable=False),
        sa.Column('eventos', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('segredo_criptografado', sa.String(length=500), nullable=False),
        sa.Column('ativo', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('ultimo_envio_em', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE', name='fk_integracoes_webhook_unidade_id'),
        sa.PrimaryKeyConstraint('id', name='pk_integracoes_webhook'),
    )
    op.create_index('ix_integracoes_webhook_unidade_id', 'integracoes_webhook', ['unidade_id'])
    op.create_index('ix_integracoes_webhook_ativo', 'integracoes_webhook', ['ativo'])

    # ---------- eventos de saida (outbox) ----------
    op.create_table(
        'integracoes_evento_saida',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nome_evento', sa.String(length=100), nullable=False),
        sa.Column('versao_contrato', sa.String(length=20), nullable=False, server_default=sa.text("'1.0'")),
        sa.Column('ocorrido_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('entidade_origem_id', sa.Integer(), nullable=True),
        sa.Column('tipo_entidade_origem', sa.String(length=60), nullable=True),
        sa.Column('correlacao_id', sa.String(length=100), nullable=True, index=True),
        sa.Column('causalidade_id', sa.String(length=100), nullable=True),
        sa.Column('chave_idempotencia', sa.String(length=100), nullable=True, index=True),
        sa.Column('dados', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('metadados', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('situacao', sa.String(length=30), nullable=False, server_default=sa.text("'pendente'")),
        sa.Column('processado_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('tentativas', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('erro_tecnico', sa.Text(), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='SET NULL', name='fk_integracoes_evento_saida_unidade_id'),
        sa.PrimaryKeyConstraint('id', name='pk_integracoes_evento_saida'),
        sa.CheckConstraint("situacao IN ('pendente','processado','falho')", name='ck_integracoes_evento_saida_situacao'),
    )
    op.create_index('ix_integracoes_evento_saida_situacao', 'integracoes_evento_saida', ['situacao'])
    op.create_index('ix_integracoes_evento_saida_nome_evento', 'integracoes_evento_saida', ['nome_evento'])
    op.create_index('ix_integracoes_evento_saida_unidade_id', 'integracoes_evento_saida', ['unidade_id'])
    op.create_index('ix_integracoes_evento_saida_criado_em', 'integracoes_evento_saida', ['criado_em'])

    # ---------- entregas de webhook ----------
    op.create_table(
        'integracoes_entrega_webhook',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('webhook_id', sa.Integer(), nullable=False),
        sa.Column('evento_saida_id', sa.Integer(), nullable=False),
        sa.Column('status_http', sa.Integer(), nullable=True),
        sa.Column('resposta_resumo', sa.Text(), nullable=True),
        sa.Column('duracao_ms', sa.Integer(), nullable=True),
        sa.Column('quantidade_tentativas', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('proxima_tentativa_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('erro_tecnico', sa.Text(), nullable=True),
        sa.Column('situacao', sa.String(length=30), nullable=False, server_default=sa.text("'pendente'")),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['webhook_id'], ['integracoes_webhook.id'], ondelete='CASCADE', name='fk_integracoes_entrega_webhook_webhook_id'),
        sa.ForeignKeyConstraint(['evento_saida_id'], ['integracoes_evento_saida.id'], ondelete='CASCADE', name='fk_integracoes_entrega_webhook_evento_saida_id'),
        sa.PrimaryKeyConstraint('id', name='pk_integracoes_entrega_webhook'),
        sa.CheckConstraint("situacao IN ('pendente','em_processamento','entregue','falhou','aguardando_nova_tentativa','suspenso','cancelado')",
                           name='ck_integracoes_entrega_webhook_situacao'),
    )
    op.create_index('ix_integracoes_entrega_webhook_webhook_id', 'integracoes_entrega_webhook', ['webhook_id'])
    op.create_index('ix_integracoes_entrega_webhook_evento_saida_id', 'integracoes_entrega_webhook', ['evento_saida_id'])
    op.create_index('ix_integracoes_entrega_webhook_situacao', 'integracoes_entrega_webhook', ['situacao'])
    op.create_index('ix_integracoes_entrega_webhook_proxima_tentativa', 'integracoes_entrega_webhook', ['proxima_tentativa_em'])

    # ---------- tentativas de entrega ----------
    op.create_table(
        'integracoes_tentativa_entrega',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('entrega_id', sa.Integer(), nullable=False),
        sa.Column('status_http', sa.Integer(), nullable=True),
        sa.Column('duracao_ms', sa.Integer(), nullable=True),
        sa.Column('erro_tecnico', sa.Text(), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['entrega_id'], ['integracoes_entrega_webhook.id'], ondelete='CASCADE', name='fk_integracoes_tentativa_entrega_entrega_id'),
        sa.PrimaryKeyConstraint('id', name='pk_integracoes_tentativa_entrega'),
    )
    op.create_index('ix_integracoes_tentativa_entrega_entrega_id', 'integracoes_tentativa_entrega', ['entrega_id'])

    # ---------- automacoes ----------
    op.create_table(
        'integracoes_automacao',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('nome', sa.String(length=120), nullable=False),
        sa.Column('descricao', sa.String(length=255), nullable=True),
        sa.Column('evento_disparador', sa.String(length=100), nullable=False),
        sa.Column('ativo', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE', name='fk_integracoes_automacao_unidade_id'),
        sa.PrimaryKeyConstraint('id', name='pk_integracoes_automacao'),
    )
    op.create_index('ix_integracoes_automacao_unidade_id', 'integracoes_automacao', ['unidade_id'])
    op.create_index('ix_integracoes_automacao_evento_disparador', 'integracoes_automacao', ['evento_disparador'])
    op.create_index('ix_integracoes_automacao_ativo', 'integracoes_automacao', ['ativo'])

    # ---------- condicoes de automacao ----------
    op.create_table(
        'integracoes_condicao_automacao',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('automacao_id', sa.Integer(), nullable=False),
        sa.Column('campo', sa.String(length=100), nullable=False),
        sa.Column('operador', sa.String(length=30), nullable=False),
        sa.Column('valor', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'null'::jsonb")),
        sa.Column('ordenacao', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.ForeignKeyConstraint(['automacao_id'], ['integracoes_automacao.id'], ondelete='CASCADE', name='fk_integracoes_condicao_automacao_automacao_id'),
        sa.PrimaryKeyConstraint('id', name='pk_integracoes_condicao_automacao'),
    )
    op.create_index('ix_integracoes_condicao_automacao_automacao_id', 'integracoes_condicao_automacao', ['automacao_id'])

    # ---------- acoes de automacao ----------
    op.create_table(
        'integracoes_acao_automacao',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('automacao_id', sa.Integer(), nullable=False),
        sa.Column('tipo', sa.String(length=60), nullable=False),
        sa.Column('parametros', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('ordenacao', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.ForeignKeyConstraint(['automacao_id'], ['integracoes_automacao.id'], ondelete='CASCADE', name='fk_integracoes_acao_automacao_automacao_id'),
        sa.PrimaryKeyConstraint('id', name='pk_integracoes_acao_automacao'),
    )
    op.create_index('ix_integracoes_acao_automacao_automacao_id', 'integracoes_acao_automacao', ['automacao_id'])

    # ---------- execucoes de automacao ----------
    op.create_table(
        'integracoes_execucao_automacao',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('automacao_id', sa.Integer(), nullable=False),
        sa.Column('evento_saida_id', sa.Integer(), nullable=True),
        sa.Column('inicio_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('fim_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('situacao', sa.String(length=30), nullable=False, server_default=sa.text("'em_processamento'")),
        sa.Column('condicoes_avaliadas', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('acoes_executadas', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('resultados', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('erros', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('tentativas', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('duracao_ms', sa.Integer(), nullable=True),
        sa.Column('correlacao_id', sa.String(length=100), nullable=True),
        sa.ForeignKeyConstraint(['automacao_id'], ['integracoes_automacao.id'], ondelete='CASCADE', name='fk_integracoes_execucao_automacao_automacao_id'),
        sa.ForeignKeyConstraint(['evento_saida_id'], ['integracoes_evento_saida.id'], ondelete='SET NULL', name='fk_integracoes_execucao_automacao_evento_saida_id'),
        sa.PrimaryKeyConstraint('id', name='pk_integracoes_execucao_automacao'),
        sa.CheckConstraint("situacao IN ('em_processamento','concluida','falhou')", name='ck_integracoes_execucao_automacao_situacao'),
    )
    op.create_index('ix_integracoes_execucao_automacao_automacao_id', 'integracoes_execucao_automacao', ['automacao_id'])
    op.create_index('ix_integracoes_execucao_automacao_evento_saida_id', 'integracoes_execucao_automacao', ['evento_saida_id'])
    op.create_index('ix_integracoes_execucao_automacao_situacao', 'integracoes_execucao_automacao', ['situacao'])

    # ---------- tarefas assincronas (fila do worker) ----------
    op.create_table(
        'integracoes_tarefa_assincrona',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('tipo', sa.String(length=60), nullable=False),
        sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'pendente'")),
        sa.Column('reservada_por', sa.String(length=100), nullable=True),
        sa.Column('reservada_ate', sa.DateTime(timezone=True), nullable=True),
        sa.Column('tentativas', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('proxima_execucao_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('erro', sa.Text(), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('concluida_em', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id', name='pk_integracoes_tarefa_assincrona'),
        sa.CheckConstraint("status IN ('pendente','em_processamento','concluida','falhou')",
                           name='ck_integracoes_tarefa_assincrona_status'),
    )
    op.create_index('ix_integracoes_tarefa_assincrona_tipo', 'integracoes_tarefa_assincrona', ['tipo'])
    op.create_index('ix_integracoes_tarefa_assincrona_status', 'integracoes_tarefa_assincrona', ['status'])
    op.create_index('ix_integracoes_tarefa_assincrona_proxima_execucao', 'integracoes_tarefa_assincrona', ['proxima_execucao_em'])


def downgrade() -> None:
    op.drop_table('integracoes_tarefa_assincrona')
    op.drop_table('integracoes_execucao_automacao')
    op.drop_table('integracoes_acao_automacao')
    op.drop_table('integracoes_condicao_automacao')
    op.drop_table('integracoes_automacao')
    op.drop_table('integracoes_tentativa_entrega')
    op.drop_table('integracoes_entrega_webhook')
    op.drop_table('integracoes_evento_saida')
    op.drop_table('integracoes_webhook')
    op.drop_table('integracoes_token_api')
    op.drop_table('integracoes_configuracao')
