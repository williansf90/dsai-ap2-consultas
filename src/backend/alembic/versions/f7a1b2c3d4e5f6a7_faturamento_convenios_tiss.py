"""faturamento: convênios, TISS, autorizações, guias, lotes, glosas, recursos

Revision ID: f7a1b2c3d4e5f6a7
Revises: e55e862ebd14
Create Date: 2026-11-30 10:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'f7a1b2c3d4e5f6a7'
down_revision = 'e55e862ebd14'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ---------- tabelas de honorários ----------
    op.create_table(
        'faturamento_tabelas_honorario',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('convenio_id', sa.Integer(), nullable=False),
        sa.Column('plano_id', sa.Integer(), nullable=False),
        sa.Column('nome', sa.String(length=150), nullable=False),
        sa.Column('versao', sa.String(length=30), nullable=False),
        sa.Column('vigencia_inicial', sa.Date(), nullable=False),
        sa.Column('vigencia_final', sa.Date(), nullable=True),
        sa.Column('ativo', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['convenio_id'], ['convenios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['plano_id'], ['planos_convenio.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('convenio_id', 'plano_id', 'unidade_id', 'versao',
                            name='uq_tabela_honorario_convenio_plano_unidade_versao'),
    )
    op.create_index('ix_faturamento_tabelas_honorario_ativo', 'faturamento_tabelas_honorario', ['ativo'])
    op.create_index('ix_faturamento_tabelas_honorario_convenio_id', 'faturamento_tabelas_honorario', ['convenio_id'])
    op.create_index('ix_faturamento_tabelas_honorario_plano_id', 'faturamento_tabelas_honorario', ['plano_id'])
    op.create_index('ix_faturamento_tabelas_honorario_unidade_id', 'faturamento_tabelas_honorario', ['unidade_id'])
    op.create_index('ix_faturamento_tabelas_honorario_vigencia', 'faturamento_tabelas_honorario',
                    ['vigencia_inicial', 'vigencia_final'])

    op.create_table(
        'faturamento_item_honorario',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('tabela_honorario_id', sa.Integer(), nullable=False),
        sa.Column('codigo_tuss', sa.String(length=20), nullable=False),
        sa.Column('descricao', sa.String(length=200), nullable=False),
        sa.Column('valor_centavos', sa.Integer(), nullable=False),
        sa.Column('quantidade_maxima', sa.Integer(), nullable=True),
        sa.Column('limite_periodo_dias', sa.Integer(), nullable=True),
        sa.Column('aplica_plano', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('aplica_profissional', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('aplica_unidade', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('aplica_especialidade', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('ativo', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.ForeignKeyConstraint(['tabela_honorario_id'], ['faturamento_tabelas_honorario.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('tabela_honorario_id', 'codigo_tuss',
                            name='uq_item_honorario_tabela_codigo_tuss'),
        sa.CheckConstraint('valor_centavos >= 0', name='ck_item_honorario_valor_nao_negativo'),
        sa.CheckConstraint('quantidade_maxima IS NULL OR quantidade_maxima > 0',
                           name='ck_item_honorario_qtd_maxima'),
    )
    op.create_index('ix_faturamento_item_honorario_codigo_tuss', 'faturamento_item_honorario', ['codigo_tuss'])
    op.create_index('ix_faturamento_item_honorario_tabela_id', 'faturamento_item_honorario', ['tabela_honorario_id'])

    # ---------- catálogo TUSS ----------
    op.create_table(
        'faturamento_catalogo_tuss',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('codigo_tuss', sa.String(length=20), nullable=False),
        sa.Column('descricao', sa.String(length=200), nullable=False),
        sa.Column('grupo', sa.String(length=50), nullable=True),
        sa.Column('subgrupo', sa.String(length=50), nullable=True),
        sa.Column('versao_origem', sa.String(length=20), nullable=False),
        sa.Column('vigencia_inicial', sa.Date(), nullable=True),
        sa.Column('vigencia_final', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default=sa.text("'ativo'")),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('length(codigo_tuss) >= 1', name='ck_catalogo_tuss_codigo_nao_vazio'),
        sa.UniqueConstraint('codigo_tuss', 'versao_origem', name='uq_catalogo_tuss_codigo_versao'),
    )
    op.create_index('ix_faturamento_catalogo_tuss_codigo_tuss', 'faturamento_catalogo_tuss', ['codigo_tuss'])
    op.create_index('ix_faturamento_catalogo_tuss_grupo_subgrupo', 'faturamento_catalogo_tuss', ['grupo', 'subgrupo'])
    op.create_index('ix_faturamento_catalogo_tuss_status', 'faturamento_catalogo_tuss', ['status'])
    op.create_index('ix_faturamento_catalogo_tuss_versao_origem', 'faturamento_catalogo_tuss', ['versao_origem'])

    # ---------- autorizações ----------
    op.create_table(
        'faturamento_autorizacao',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('convenio_id', sa.Integer(), nullable=False),
        sa.Column('plano_id', sa.Integer(), nullable=True),
        sa.Column('carteirinha_id', sa.Integer(), nullable=True),
        sa.Column('paciente_id', sa.Integer(), nullable=False),
        sa.Column('profissional_solicitante_id', sa.Integer(), nullable=True),
        sa.Column('profissional_executante_id', sa.Integer(), nullable=True),
        sa.Column('consulta_id', sa.Integer(), nullable=True),
        sa.Column('numero_solicitacao', sa.String(length=50), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default=sa.text("'rascunho'")),
        sa.Column('protocolo', sa.String(length=100), nullable=True),
        sa.Column('prazo_resposta', sa.Date(), nullable=True),
        sa.Column('resposta_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancelado_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('expirado_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['carteirinha_id'], ['carteirinhas.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['consulta_id'], ['consultas.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['convenio_id'], ['convenios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['paciente_id'], ['usuarios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['plano_id'], ['planos_convenio.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['profissional_executante_id'], ['profissionais.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['profissional_solicitante_id'], ['profissionais.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('numero_solicitacao', name='uq_autorizacao_numero_solicitacao'),
        sa.CheckConstraint("status IN ('rascunho','pendente_envio','enviada','em_analise','pendente_documentacao','autorizada','parcialmente_autorizada','recusada','cancelada','expirada')",
                           name='ck_autorizacao_status'),
    )
    op.create_index('ix_faturamento_autorizacao_convenio_id', 'faturamento_autorizacao', ['convenio_id'])
    op.create_index('ix_faturamento_autorizacao_consulta_id', 'faturamento_autorizacao', ['consulta_id'])
    op.create_index('ix_faturamento_autorizacao_criado_em', 'faturamento_autorizacao', ['criado_em'])
    op.create_index('ix_faturamento_autorizacao_paciente_id', 'faturamento_autorizacao', ['paciente_id'])
    op.create_index('ix_faturamento_autorizacao_plano_id', 'faturamento_autorizacao', ['plano_id'])
    op.create_index('ix_faturamento_autorizacao_protocolo', 'faturamento_autorizacao', ['protocolo'])
    op.create_index('ix_faturamento_autorizacao_status', 'faturamento_autorizacao', ['status'])
    op.create_index('ix_faturamento_autorizacao_unidade_id', 'faturamento_autorizacao', ['unidade_id'])

    op.create_table(
        'faturamento_item_autorizacao',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('autorizacao_id', sa.Integer(), nullable=False),
        sa.Column('codigo_tuss', sa.String(length=20), nullable=False),
        sa.Column('descricao', sa.String(length=200), nullable=False),
        sa.Column('quantidade', sa.Integer(), nullable=False),
        sa.Column('valor_solicitado_centavos', sa.Integer(), nullable=False),
        sa.Column('status_item', sa.String(length=20), nullable=False, server_default=sa.text("'solicitado'")),
        sa.ForeignKeyConstraint(['autorizacao_id'], ['faturamento_autorizacao.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('quantidade > 0', name='ck_item_autorizacao_quantidade_positiva'),
        sa.CheckConstraint('valor_solicitado_centavos >= 0', name='ck_item_autorizacao_valor_nao_negativo'),
    )
    op.create_index('ix_faturamento_item_autorizacao_autorizacao_id', 'faturamento_item_autorizacao', ['autorizacao_id'])
    op.create_index('ix_faturamento_item_autorizacao_codigo_tuss', 'faturamento_item_autorizacao', ['codigo_tuss'])

    # ---------- guias ----------
    op.create_table(
        'faturamento_guia',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('convenio_id', sa.Integer(), nullable=False),
        sa.Column('plano_id', sa.Integer(), nullable=True),
        sa.Column('carteirinha_id', sa.Integer(), nullable=True),
        sa.Column('paciente_id', sa.Integer(), nullable=False),
        sa.Column('profissional_solicitante_id', sa.Integer(), nullable=True),
        sa.Column('profissional_executante_id', sa.Integer(), nullable=True),
        sa.Column('consulta_id', sa.Integer(), nullable=True),
        sa.Column('autorizacao_id', sa.Integer(), nullable=True),
        sa.Column('numero_guia', sa.String(length=50), nullable=False),
        sa.Column('tipo_guia', sa.String(length=20), nullable=False),
        sa.Column('data_atendimento', sa.Date(), nullable=False),
        sa.Column('data_emissao', sa.Date(), nullable=False),
        sa.Column('situacao', sa.String(length=20), nullable=False, server_default=sa.text("'aberta'")),
        sa.Column('valor_bruto_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('valor_aprovado_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('valor_glosado_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('cancelado_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancelado_por_id', sa.Integer(), nullable=True),
        sa.Column('motivo_cancelamento', sa.Text(), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['autorizacao_id'], ['faturamento_autorizacao.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['carteirinha_id'], ['carteirinhas.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['consulta_id'], ['consultas.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['convenio_id'], ['convenios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['cancelado_por_id'], ['usuarios.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['paciente_id'], ['usuarios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['plano_id'], ['planos_convenio.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['profissional_executante_id'], ['profissionais.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['profissional_solicitante_id'], ['profissionais.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('numero_guia', name='uq_guia_numero_guia'),
        sa.CheckConstraint("tipo_guia IN ('consulta','sp_sadt')", name='ck_guia_tipo_guia'),
        sa.CheckConstraint("situacao IN ('aberta','faturada','cancelada','transmissao')", name='ck_guia_situacao'),
    )
    op.create_index('ix_faturamento_guia_autorizacao_id', 'faturamento_guia', ['autorizacao_id'])
    op.create_index('ix_faturamento_guia_convenio_id', 'faturamento_guia', ['convenio_id'])
    op.create_index('ix_faturamento_guia_data_atendimento', 'faturamento_guia', ['data_atendimento'])
    op.create_index('ix_faturamento_guia_data_emissao', 'faturamento_guia', ['data_emissao'])
    op.create_index('ix_faturamento_guia_numero_guia', 'faturamento_guia', ['numero_guia'])
    op.create_index('ix_faturamento_guia_paciente_id', 'faturamento_guia', ['paciente_id'])
    op.create_index('ix_faturamento_guia_plano_id', 'faturamento_guia', ['plano_id'])
    op.create_index('ix_faturamento_guia_situacao', 'faturamento_guia', ['situacao'])
    op.create_index('ix_faturamento_guia_tipo_guia', 'faturamento_guia', ['tipo_guia'])
    op.create_index('ix_faturamento_guia_unidade_id', 'faturamento_guia', ['unidade_id'])

    op.create_table(
        'faturamento_item_guia',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('guia_id', sa.Integer(), nullable=False),
        sa.Column('codigo_tuss', sa.String(length=20), nullable=False),
        sa.Column('descricao', sa.String(length=200), nullable=False),
        sa.Column('versao_tabela', sa.String(length=30), nullable=True),
        sa.Column('quantidade', sa.Integer(), nullable=False),
        sa.Column('valor_unitario_centavos', sa.Integer(), nullable=False),
        sa.Column('valor_total_centavos', sa.Integer(), nullable=False),
        sa.Column('valor_aprovado_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('valor_glosado_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.ForeignKeyConstraint(['guia_id'], ['faturamento_guia.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('quantidade > 0', name='ck_item_guia_quantidade_positiva'),
        sa.CheckConstraint('valor_aprovado_centavos >= 0', name='ck_item_guia_aprovado_nao_negativo'),
        sa.CheckConstraint('valor_glosado_centavos >= 0', name='ck_item_guia_glosado_nao_negativo'),
        sa.CheckConstraint('valor_total_centavos >= 0', name='ck_item_guia_total_nao_negativo'),
        sa.CheckConstraint('valor_unitario_centavos >= 0', name='ck_item_guia_unitario_nao_negativo'),
    )
    op.create_index('ix_faturamento_item_guia_codigo_tuss', 'faturamento_item_guia', ['codigo_tuss'])
    op.create_index('ix_faturamento_item_guia_guia_id', 'faturamento_item_guia', ['guia_id'])

    # ---------- lotes ----------
    op.create_table(
        'faturamento_lote',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('convenio_id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('numero_lote', sa.String(length=50), nullable=False),
        sa.Column('competencia', sa.String(length=7), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default=sa.text("'aberto'")),
        sa.Column('total_guias', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('total_itens', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('valor_bruto_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('valor_aprovado_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('valor_glosado_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('tiss_versao', sa.String(length=20), nullable=True),
        sa.Column('arquivo_transmissao', sa.String(length=500), nullable=True),
        sa.Column('hash_arquivo', sa.String(length=128), nullable=True),
        sa.Column('protocolo_envio', sa.String(length=100), nullable=True),
        sa.Column('data_envio', sa.DateTime(timezone=True), nullable=True),
        sa.Column('data_retorno', sa.DateTime(timezone=True), nullable=True),
        sa.Column('aceite_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('rejeicao_motivo', sa.Text(), nullable=True),
        sa.Column('fechado_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('reaberto_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['convenio_id'], ['convenios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('numero_lote', name='uq_lote_numero_lote'),
        sa.CheckConstraint("status IN ('aberto','fechado','transmitido','aceito','rejeitado','reaberto')",
                           name='ck_lote_status'),
    )
    op.create_index('ix_faturamento_lote_competencia', 'faturamento_lote', ['competencia'])
    op.create_index('ix_faturamento_lote_convenio_id', 'faturamento_lote', ['convenio_id'])
    op.create_index('ix_faturamento_lote_fechado_em', 'faturamento_lote', ['fechado_em'])
    op.create_index('ix_faturamento_lote_numero_lote', 'faturamento_lote', ['numero_lote'])
    op.create_index('ix_faturamento_lote_status', 'faturamento_lote', ['status'])
    op.create_index('ix_faturamento_lote_unidade_id', 'faturamento_lote', ['unidade_id'])

    op.create_table(
        'faturamento_guia_lote',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('lote_id', sa.Integer(), nullable=False),
        sa.Column('guia_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['guia_id'], ['faturamento_guia.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['lote_id'], ['faturamento_lote.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('lote_id', 'guia_id', name='uq_guia_lote_lote_guia'),
    )
    op.create_index('ix_faturamento_guia_lote_guia_id', 'faturamento_guia_lote', ['guia_id'])
    op.create_index('ix_faturamento_guia_lote_lote_id', 'faturamento_guia_lote', ['lote_id'])

    # ---------- glosas ----------
    op.create_table(
        'faturamento_glosa',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('guia_id', sa.Integer(), nullable=False),
        sa.Column('item_guia_id', sa.Integer(), nullable=True),
        sa.Column('lote_id', sa.Integer(), nullable=True),
        sa.Column('tipo_glosa', sa.String(length=10), nullable=False),
        sa.Column('valor_apresentado_centavos', sa.Integer(), nullable=False),
        sa.Column('valor_aprovado_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('valor_glosado_centavos', sa.Integer(), nullable=False),
        sa.Column('codigo_motivo', sa.String(length=20), nullable=False),
        sa.Column('descricao_motivo', sa.String(length=200), nullable=False),
        sa.Column('responsabilidade', sa.String(length=10), nullable=False, server_default=sa.text("'externa'")),
        sa.Column('responsavel_analise_id', sa.Integer(), nullable=True),
        sa.Column('data_recebimento', sa.Date(), nullable=False),
        sa.Column('prazo_contestacao', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'recebida'")),
        sa.Column('decisao', sa.String(length=200), nullable=True),
        sa.Column('observacoes', sa.Text(), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['guia_id'], ['faturamento_guia.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['item_guia_id'], ['faturamento_item_guia.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['lote_id'], ['faturamento_lote.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['responsavel_analise_id'], ['usuarios.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("responsabilidade IN ('interna','externa')", name='ck_glosa_responsabilidade'),
        sa.CheckConstraint("status IN ('recebida','em_analise','aguardando_documentacao','recurso_preparado','recurso_enviado','recurso_parcialmente_aceito','recurso_aceito','recurso_recusado','prazo_expirado','encerrada')",
                           name='ck_glosa_status'),
        sa.CheckConstraint("tipo_glosa IN ('parcial','total')", name='ck_glosa_tipo_glosa'),
        sa.CheckConstraint('valor_aprovado_centavos >= 0', name='ck_glosa_aprovado_nao_negativo'),
        sa.CheckConstraint('valor_apresentado_centavos >= 0', name='ck_glosa_apresentado_nao_negativo'),
        sa.CheckConstraint('valor_glosado_centavos >= 0', name='ck_glosa_glosado_nao_negativo'),
    )
    op.create_index('ix_faturamento_glosa_codigo_motivo', 'faturamento_glosa', ['codigo_motivo'])
    op.create_index('ix_faturamento_glosa_data_recebimento', 'faturamento_glosa', ['data_recebimento'])
    op.create_index('ix_faturamento_glosa_guia_id', 'faturamento_glosa', ['guia_id'])
    op.create_index('ix_faturamento_glosa_item_guia_id', 'faturamento_glosa', ['item_guia_id'])
    op.create_index('ix_faturamento_glosa_lote_id', 'faturamento_glosa', ['lote_id'])
    op.create_index('ix_faturamento_glosa_status', 'faturamento_glosa', ['status'])
    op.create_index('ix_faturamento_glosa_unidade_id', 'faturamento_glosa', ['unidade_id'])

    # ---------- recursos ----------
    op.create_table(
        'faturamento_recurso',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('glosa_id', sa.Integer(), nullable=False),
        sa.Column('guia_id', sa.Integer(), nullable=False),
        sa.Column('lote_id', sa.Integer(), nullable=True),
        sa.Column('protocolo', sa.String(length=100), nullable=True),
        sa.Column('destinatario', sa.String(length=150), nullable=True),
        sa.Column('data_envio', sa.DateTime(timezone=True), nullable=True),
        sa.Column('fundamentacao', sa.Text(), nullable=True),
        sa.Column('valor_solicitado_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('valor_recuperado_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('saldo_glosado_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('status', sa.String(length=20), nullable=False, server_default=sa.text("'preparado'")),
        sa.Column('decisao', sa.String(length=200), nullable=True),
        sa.Column('data_decisao', sa.DateTime(timezone=True), nullable=True),
        sa.Column('responsavel_id', sa.Integer(), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['glosa_id'], ['faturamento_glosa.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['guia_id'], ['faturamento_guia.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['lote_id'], ['faturamento_lote.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['responsavel_id'], ['usuarios.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("status IN ('preparado','enviado','parcialmente_aceito','aceito','recusado','vencido')",
                           name='ck_recurso_status'),
        sa.CheckConstraint('saldo_glosado_centavos >= 0', name='ck_recurso_saldo_nao_negativo'),
        sa.CheckConstraint('valor_recuperado_centavos >= 0', name='ck_recurso_recuperado_nao_negativo'),
        sa.CheckConstraint('valor_solicitado_centavos >= 0', name='ck_recurso_solicitado_nao_negativo'),
    )
    op.create_index('ix_faturamento_recurso_data_envio', 'faturamento_recurso', ['data_envio'])
    op.create_index('ix_faturamento_recurso_glosa_id', 'faturamento_recurso', ['glosa_id'])
    op.create_index('ix_faturamento_recurso_guia_id', 'faturamento_recurso', ['guia_id'])
    op.create_index('ix_faturamento_recurso_lote_id', 'faturamento_recurso', ['lote_id'])
    op.create_index('ix_faturamento_recurso_protocolo', 'faturamento_recurso', ['protocolo'])
    op.create_index('ix_faturamento_recurso_status', 'faturamento_recurso', ['status'])
    op.create_index('ix_faturamento_recurso_unidade_id', 'faturamento_recurso', ['unidade_id'])

    op.create_table(
        'faturamento_recurso_anexo',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('recurso_id', sa.Integer(), nullable=False),
        sa.Column('nome_arquivo', sa.String(length=200), nullable=False),
        sa.Column('caminho_arquivo', sa.String(length=500), nullable=False),
        sa.Column('hash_arquivo', sa.String(length=128), nullable=True),
        sa.Column('tipo_mime', sa.String(length=100), nullable=True),
        sa.Column('tamanho_bytes', sa.Integer(), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['recurso_id'], ['faturamento_recurso.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_faturamento_recurso_anexo_recurso_id', 'faturamento_recurso_anexo', ['recurso_id'])

    # ---------- recebimentos ----------
    op.create_table(
        'faturamento_recebimento',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('lote_id', sa.Integer(), nullable=False),
        sa.Column('demonstrativo_id', sa.String(length=100), nullable=True),
        sa.Column('valor_recebido_centavos', sa.Integer(), nullable=False),
        sa.Column('data_recebimento', sa.Date(), nullable=False),
        sa.Column('data_prevista', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default=sa.text("'pendente'")),
        sa.Column('diferenca_centavos', sa.Integer(), nullable=True),
        sa.Column('observacoes', sa.Text(), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['lote_id'], ['faturamento_lote.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("status IN ('conciliado','pendente','divergente','estornado')",
                           name='ck_recebimento_status'),
        sa.CheckConstraint('valor_recebido_centavos >= 0', name='ck_recebimento_valor_nao_negativo'),
    )
    op.create_index('ix_faturamento_recebimento_data_recebimento', 'faturamento_recebimento', ['data_recebimento'])
    op.create_index('ix_faturamento_recebimento_lote_id', 'faturamento_recebimento', ['lote_id'])
    op.create_index('ix_faturamento_recebimento_status', 'faturamento_recebimento', ['status'])

    # ---------- histórico de importação ----------
    op.create_table(
        'faturamento_importacao_historico',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('tipo_arquivo', sa.String(length=30), nullable=False),
        sa.Column('nome_arquivo', sa.String(length=200), nullable=False),
        sa.Column('hash_arquivo', sa.String(length=128), nullable=True),
        sa.Column('versao_layout', sa.String(length=20), nullable=True),
        sa.Column('protocolo', sa.String(length=100), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default=sa.text("'processado'")),
        sa.Column('registros_processados', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('registros_rejeitados', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('erros', sa.Text(), nullable=True),
        sa.Column('processado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('usuario_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("status IN ('processado','parcialmente','rejeitado')",
                           name='ck_importacao_status'),
        sa.CheckConstraint("tipo_arquivo IN ('retorno_tiss','demonstrativo','xml_guia')",
                           name='ck_importacao_tipo_arquivo'),
    )
    op.create_index('ix_faturamento_importacao_historico_hash', 'faturamento_importacao_historico', ['hash_arquivo'])
    op.create_index('ix_faturamento_importacao_historico_processado_em', 'faturamento_importacao_historico',
                    ['processado_em'])
    op.create_index('ix_faturamento_importacao_historico_protocolo', 'faturamento_importacao_historico',
                    ['protocolo'])
    op.create_index('ix_faturamento_importacao_historico_status', 'faturamento_importacao_historico', ['status'])
    op.create_index('ix_faturamento_importacao_historico_tipo_arquivo', 'faturamento_importacao_historico',
                    ['tipo_arquivo'])
    op.create_index('ix_faturamento_importacao_historico_unidade_id', 'faturamento_importacao_historico',
                    ['unidade_id'])


def downgrade() -> None:
    op.drop_table('faturamento_importacao_historico')
    op.drop_table('faturamento_recebimento')
    op.drop_table('faturamento_recurso_anexo')
    op.drop_table('faturamento_recurso')
    op.drop_table('faturamento_glosa')
    op.drop_table('faturamento_guia_lote')
    op.drop_table('faturamento_lote')
    op.drop_table('faturamento_item_guia')
    op.drop_table('faturamento_guia')
    op.drop_table('faturamento_item_autorizacao')
    op.drop_table('faturamento_autorizacao')
    op.drop_table('faturamento_catalogo_tuss')
    op.drop_table('faturamento_item_honorario')
    op.drop_table('faturamento_tabelas_honorario')
