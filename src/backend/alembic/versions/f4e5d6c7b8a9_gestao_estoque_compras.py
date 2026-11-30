"""gestao de estoque, compras e insumos clinicos

Revision ID: f4e5d6c7b8a9
Revises: d9e8f7a6b5c4
Create Date: 2026-11-30 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'f4e5d6c7b8a9'
down_revision: Union[str, None] = 'd9e8f7a6b5c4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ---------- categorias ----------
    op.create_table(
        'estoque_categorias',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nome', sa.String(length=100), nullable=False),
        sa.Column('nome_busca', sa.String(length=100), nullable=False),
        sa.Column('categoria_pai_id', sa.Integer(), nullable=True),
        sa.Column('ativo', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['categoria_pai_id'], ['estoque_categorias.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('length(nome) >= 2', name='ck_estoque_categorias_nome'),
    )
    op.create_index('ix_estoque_categorias_nome_busca', 'estoque_categorias', ['nome_busca'], unique=False)
    op.create_index('ix_estoque_categorias_categoria_pai_id', 'estoque_categorias', ['categoria_pai_id'], unique=False)

    # ---------- fornecedores ----------
    op.create_table(
        'estoque_fornecedores',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('razao_social', sa.String(length=150), nullable=False),
        sa.Column('nome_fantasia', sa.String(length=150), nullable=False, server_default=sa.text("''")),
        sa.Column('cnpj', sa.String(length=18), nullable=True),
        sa.Column('inscricao_estadual', sa.String(length=20), nullable=True),
        sa.Column('contato', sa.String(length=100), nullable=False, server_default=sa.text("''")),
        sa.Column('telefone', sa.String(length=20), nullable=False, server_default=sa.text("''")),
        sa.Column('email', sa.String(length=100), nullable=False, server_default=sa.text("''")),
        sa.Column('endereco', sa.String(length=200), nullable=False, server_default=sa.text("''")),
        sa.Column('situacao_cadastral', sa.String(length=30), nullable=False, server_default=sa.text("''")),
        sa.Column('observacoes', sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column('prazo_medio_entrega_dias', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('condicoes_comerciais', sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column('ativo', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('length(razao_social) >= 2', name='ck_fornecedores_razao_social'),
    )
    op.create_index('ix_estoque_fornecedores_cnpj', 'estoque_fornecedores', ['cnpj'], unique=True,
                    postgresql_where=sa.text('cnpj IS NOT NULL'))

    # ---------- produtos ----------
    op.create_table(
        'estoque_produtos',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('codigo_interno', sa.String(length=50), nullable=False),
        sa.Column('codigo_barras', sa.String(length=50), nullable=True),
        sa.Column('nome', sa.String(length=150), nullable=False),
        sa.Column('nome_busca', sa.String(length=150), nullable=False),
        sa.Column('descricao', sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column('categoria_id', sa.Integer(), nullable=True),
        sa.Column('fabricante', sa.String(length=100), nullable=False, server_default=sa.text("''")),
        sa.Column('marca', sa.String(length=100), nullable=False, server_default=sa.text("''")),
        sa.Column('unidade_medida', sa.String(length=20), nullable=False),
        sa.Column('unidade_compra', sa.String(length=20), nullable=False),
        sa.Column('fator_conversao', sa.Integer(), nullable=False, server_default=sa.text('1')),
        sa.Column('ativo', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('estoque_minimo', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('estoque_maximo', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('ponto_reposicao', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('controle_lote', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('controle_validade', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('armazenamento_especial', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('observacoes', sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('criado_por_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['categoria_id'], ['estoque_categorias.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['criado_por_id'], ['usuarios.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('estoque_minimo >= 0', name='ck_produtos_estoque_minimo'),
        sa.CheckConstraint('estoque_maximo >= estoque_minimo', name='ck_produtos_estoque_max_min'),
        sa.CheckConstraint('ponto_reposicao >= 0', name='ck_produtos_ponto_reposicao'),
        sa.CheckConstraint('fator_conversao > 0', name='ck_produtos_fator_conversao'),
        sa.UniqueConstraint('codigo_interno', name='uq_produtos_codigo_interno'),
    )
    op.create_index('ix_estoque_produtos_nome_busca', 'estoque_produtos', ['nome_busca'], unique=False)
    op.create_index('ix_estoque_produtos_categoria_id', 'estoque_produtos', ['categoria_id'], unique=False)
    op.create_index('ix_estoque_produtos_codigo_barras', 'estoque_produtos', ['codigo_barras'], unique=True,
                    postgresql_where=sa.text('codigo_barras IS NOT NULL'))
    op.create_index('ix_estoque_produtos_codigo_interno', 'estoque_produtos', ['codigo_interno'], unique=True)

    # ---------- locais ----------
    op.create_table(
        'estoque_locais_armazenamento',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('nome', sa.String(length=100), nullable=False),
        sa.Column('descricao', sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column('ativo', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('length(nome) >= 2', name='ck_locais_nome'),
    )
    op.create_index('ix_estoque_locais_armazenamento_unidade_id', 'estoque_locais_armazenamento', ['unidade_id'], unique=False)

    # ---------- lotes ----------
    op.create_table(
        'estoque_lotes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('produto_id', sa.Integer(), nullable=False),
        sa.Column('fornecedor_id', sa.Integer(), nullable=True),
        sa.Column('numero_lote', sa.String(length=100), nullable=False),
        sa.Column('data_fabricacao', sa.Date(), nullable=True),
        sa.Column('data_validade', sa.Date(), nullable=True),
        sa.Column('quantidade_recebida', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('quantidade_atual', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('local_id', sa.Integer(), nullable=True),
        sa.Column('documento_origem', sa.String(length=100), nullable=False, server_default=sa.text("''")),
        sa.Column('responsavel_recebimento_id', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default=sa.text("'ativo'")),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['fornecedor_id'], ['estoque_fornecedores.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['local_id'], ['estoque_locais_armazenamento.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['produto_id'], ['estoque_produtos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['responsavel_recebimento_id'], ['usuarios.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('quantidade_recebida >= 0', name='ck_lotes_qtd_recebida'),
        sa.CheckConstraint('quantidade_atual >= 0', name='ck_lotes_qtd_atual'),
    )
    op.create_index('ix_estoque_lotes_produto_id', 'estoque_lotes', ['produto_id'], unique=False)
    op.create_index('ix_estoque_lotes_fornecedor_id', 'estoque_lotes', ['fornecedor_id'], unique=False)
    op.create_index('ix_estoque_lotes_data_validade', 'estoque_lotes', ['data_validade'], unique=False)
    op.create_index('ix_estoque_lotes_unidade_id', 'estoque_lotes', ['unidade_id'], unique=False)
    op.create_index('ix_estoque_lotes_local_id', 'estoque_lotes', ['local_id'], unique=False)
    op.create_index('ix_estoque_lotes_responsavel_recebimento_id', 'estoque_lotes', ['responsavel_recebimento_id'], unique=False)

    # ---------- saldo produto ----------
    op.create_table(
        'estoque_saldo_produto',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('produto_id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('saldo_disponivel', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('saldo_reservado', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('saldo_em_transito', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['produto_id'], ['estoque_produtos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('saldo_disponivel >= 0', name='ck_saldo_produto_disponivel'),
        sa.CheckConstraint('saldo_reservado >= 0', name='ck_saldo_produto_reservado'),
        sa.CheckConstraint('saldo_em_transito >= 0', name='ck_saldo_produto_transito'),
        sa.UniqueConstraint('produto_id', 'unidade_id', name='uq_saldo_produto_unidade'),
    )
    op.create_index('ix_estoque_saldo_produto_produto_id', 'estoque_saldo_produto', ['produto_id'], unique=False)
    op.create_index('ix_estoque_saldo_produto_unidade_id', 'estoque_saldo_produto', ['unidade_id'], unique=False)

    # ---------- saldo lote ----------
    op.create_table(
        'estoque_saldo_lote',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('lote_id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('local_id', sa.Integer(), nullable=True),
        sa.Column('quantidade', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.ForeignKeyConstraint(['lote_id'], ['estoque_lotes.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['local_id'], ['estoque_locais_armazenamento.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('quantidade >= 0', name='ck_saldo_lote_quantidade'),
        sa.UniqueConstraint('lote_id', 'unidade_id', 'local_id', name='uq_saldo_lote_local'),
    )
    op.create_index('ix_estoque_saldo_lote_lote_id', 'estoque_saldo_lote', ['lote_id'], unique=False)
    op.create_index('ix_estoque_saldo_lote_unidade_id', 'estoque_saldo_lote', ['unidade_id'], unique=False)
    op.create_index('ix_estoque_saldo_lote_local_id', 'estoque_saldo_lote', ['local_id'], unique=False)

    # ---------- movimentacoes ----------
    op.create_table(
        'estoque_movimentacoes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('produto_id', sa.Integer(), nullable=False),
        sa.Column('lote_id', sa.Integer(), nullable=True),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('local_id', sa.Integer(), nullable=True),
        sa.Column('tipo', sa.String(length=30), nullable=False),
        sa.Column('quantidade', sa.Integer(), nullable=False),
        sa.Column('custo_unitario_centavos', sa.Integer(), nullable=True),
        sa.Column('custo_total_centavos', sa.Integer(), nullable=True),
        sa.Column('documento_referencia', sa.String(length=100), nullable=False, server_default=sa.text("''")),
        sa.Column('motivo', sa.String(length=200), nullable=False, server_default=sa.text("''")),
        sa.Column('observacoes', sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column('operacao_origem', sa.String(length=100), nullable=False, server_default=sa.text("''")),
        sa.Column('chave_idempotencia', sa.String(length=100), nullable=True),
        sa.Column('usuario_id', sa.Integer(), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['lote_id'], ['estoque_lotes.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['local_id'], ['estoque_locais_armazenamento.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['produto_id'], ['estoque_produtos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('quantidade <> 0', name='ck_movimentacao_quantidade_nao_zero'),
    )
    op.create_index('ix_estoque_movimentacoes_produto_id', 'estoque_movimentacoes', ['produto_id'], unique=False)
    op.create_index('ix_estoque_movimentacoes_lote_id', 'estoque_movimentacoes', ['lote_id'], unique=False)
    op.create_index('ix_estoque_movimentacoes_unidade_id', 'estoque_movimentacoes', ['unidade_id'], unique=False)
    op.create_index('ix_estoque_movimentacoes_local_id', 'estoque_movimentacoes', ['local_id'], unique=False)
    op.create_index('ix_estoque_movimentacoes_tipo', 'estoque_movimentacoes', ['tipo'], unique=False)
    op.create_index('ix_estoque_movimentacoes_chave_idempotencia', 'estoque_movimentacoes', ['chave_idempotencia'], unique=True,
                    postgresql_where=sa.text('chave_idempotencia IS NOT NULL'))
    op.create_index('ix_estoque_movimentacoes_usuario_id', 'estoque_movimentacoes', ['usuario_id'], unique=False)
    op.create_index('ix_estoque_movimentacoes_criado_em', 'estoque_movimentacoes', ['criado_em'], unique=False)

    # ---------- requisicoes ----------
    op.create_table(
        'estoque_requisicoes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('responsavel_id', sa.Integer(), nullable=False),
        sa.Column('justificativa', sa.Text(), nullable=False),
        sa.Column('prioridade', sa.String(length=10), nullable=False, server_default=sa.text("'media'")),
        sa.Column('status', sa.String(length=20), nullable=False, server_default=sa.text("'rascunho'")),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['responsavel_id'], ['usuarios.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("length(justificativa) >= 5", name='ck_requisicoes_justificativa'),
    )
    op.create_index('ix_estoque_requisicoes_unidade_id', 'estoque_requisicoes', ['unidade_id'], unique=False)
    op.create_index('ix_estoque_requisicoes_responsavel_id', 'estoque_requisicoes', ['responsavel_id'], unique=False)
    op.create_index('ix_estoque_requisicoes_status', 'estoque_requisicoes', ['status'], unique=False)
    op.create_index('ix_estoque_requisicoes_criado_em', 'estoque_requisicoes', ['criado_em'], unique=False)

    # ---------- requisicao itens ----------
    op.create_table(
        'estoque_requisicao_itens',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('requisicao_id', sa.Integer(), nullable=False),
        sa.Column('produto_id', sa.Integer(), nullable=False),
        sa.Column('quantidade', sa.Integer(), nullable=False),
        sa.Column('observacoes', sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.ForeignKeyConstraint(['produto_id'], ['estoque_produtos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['requisicao_id'], ['estoque_requisicoes.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('quantidade > 0', name='ck_requisicao_item_qtd'),
    )
    op.create_index('ix_estoque_requisicao_itens_requisicao_id', 'estoque_requisicao_itens', ['requisicao_id'], unique=False)
    op.create_index('ix_estoque_requisicao_itens_produto_id', 'estoque_requisicao_itens', ['produto_id'], unique=False)

    # ---------- pedidos ----------
    op.create_table(
        'estoque_pedidos_compra',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('fornecedor_id', sa.Integer(), nullable=False),
        sa.Column('unidade_destino_id', sa.Integer(), nullable=False),
        sa.Column('responsavel_id', sa.Integer(), nullable=False),
        sa.Column('desconto_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('frete_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('condicoes_pagamento', sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column('prazo_previsto', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default=sa.text("'rascunho'")),
        sa.Column('subtotal_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('total_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['fornecedor_id'], ['estoque_fornecedores.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unidade_destino_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['responsavel_id'], ['usuarios.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('desconto_centavos >= 0', name='ck_pedido_desconto'),
        sa.CheckConstraint('frete_centavos >= 0', name='ck_pedido_frete'),
        sa.CheckConstraint('subtotal_centavos >= 0', name='ck_pedido_subtotal'),
        sa.CheckConstraint('total_centavos >= 0', name='ck_pedido_total'),
    )
    op.create_index('ix_estoque_pedidos_compra_fornecedor_id', 'estoque_pedidos_compra', ['fornecedor_id'], unique=False)
    op.create_index('ix_estoque_pedidos_compra_unidade_destino_id', 'estoque_pedidos_compra', ['unidade_destino_id'], unique=False)
    op.create_index('ix_estoque_pedidos_compra_responsavel_id', 'estoque_pedidos_compra', ['responsavel_id'], unique=False)
    op.create_index('ix_estoque_pedidos_compra_status', 'estoque_pedidos_compra', ['status'], unique=False)
    op.create_index('ix_estoque_pedidos_compra_criado_em', 'estoque_pedidos_compra', ['criado_em'], unique=False)

    # ---------- pedido itens ----------
    op.create_table(
        'estoque_pedido_itens',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('pedido_id', sa.Integer(), nullable=False),
        sa.Column('produto_id', sa.Integer(), nullable=False),
        sa.Column('quantidade_pedida', sa.Integer(), nullable=False),
        sa.Column('quantidade_recebida', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('preco_unitario_centavos', sa.Integer(), nullable=False),
        sa.Column('desconto_centavos', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.ForeignKeyConstraint(['pedido_id'], ['estoque_pedidos_compra.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['produto_id'], ['estoque_produtos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('quantidade_pedida > 0', name='ck_pedido_item_qtd_pedida'),
        sa.CheckConstraint('quantidade_recebida >= 0', name='ck_pedido_item_qtd_recebida'),
        sa.CheckConstraint('quantidade_recebida <= quantidade_pedida', name='ck_pedido_item_qtd_recebida_limite'),
        sa.CheckConstraint('preco_unitario_centavos >= 0', name='ck_pedido_item_preco'),
        sa.CheckConstraint('desconto_centavos >= 0', name='ck_pedido_item_desconto'),
    )
    op.create_index('ix_estoque_pedido_itens_pedido_id', 'estoque_pedido_itens', ['pedido_id'], unique=False)
    op.create_index('ix_estoque_pedido_itens_produto_id', 'estoque_pedido_itens', ['produto_id'], unique=False)

    # ---------- recebimentos ----------
    op.create_table(
        'estoque_recebimentos',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('pedido_id', sa.Integer(), nullable=False),
        sa.Column('responsavel_id', sa.Integer(), nullable=False),
        sa.Column('documento_fiscal_referencia', sa.String(length=100), nullable=False, server_default=sa.text("''")),
        sa.Column('observacoes', sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['pedido_id'], ['estoque_pedidos_compra.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['responsavel_id'], ['usuarios.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('length(documento_fiscal_referencia) >= 0', name='ck_recebimento_doc'),
    )
    op.create_index('ix_estoque_recebimentos_pedido_id', 'estoque_recebimentos', ['pedido_id'], unique=False)
    op.create_index('ix_estoque_recebimentos_responsavel_id', 'estoque_recebimentos', ['responsavel_id'], unique=False)
    op.create_index('ix_estoque_recebimentos_criado_em', 'estoque_recebimentos', ['criado_em'], unique=False)

    # ---------- recebimento itens ----------
    op.create_table(
        'estoque_recebimento_itens',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('recebimento_id', sa.Integer(), nullable=False),
        sa.Column('pedido_item_id', sa.Integer(), nullable=False),
        sa.Column('quantidade_recebida', sa.Integer(), nullable=False),
        sa.Column('lote_id', sa.Integer(), nullable=True),
        sa.Column('numero_lote', sa.String(length=100), nullable=False, server_default=sa.text("''")),
        sa.Column('data_validade', sa.Date(), nullable=True),
        sa.Column('custo_unitario_centavos', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False, server_default=sa.text("'aceito'")),
        sa.ForeignKeyConstraint(['lote_id'], ['estoque_lotes.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['pedido_item_id'], ['estoque_pedido_itens.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['recebimento_id'], ['estoque_recebimentos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('quantidade_recebida > 0', name='ck_recebimento_item_qtd'),
        sa.CheckConstraint('custo_unitario_centavos >= 0', name='ck_recebimento_item_preco'),
    )
    op.create_index('ix_estoque_recebimento_itens_recebimento_id', 'estoque_recebimento_itens', ['recebimento_id'], unique=False)
    op.create_index('ix_estoque_recebimento_itens_pedido_item_id', 'estoque_recebimento_itens', ['pedido_item_id'], unique=False)
    op.create_index('ix_estoque_recebimento_itens_lote_id', 'estoque_recebimento_itens', ['lote_id'], unique=False)

    # ---------- transferencias ----------
    op.create_table(
        'estoque_transferencias',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('unidade_origem_id', sa.Integer(), nullable=False),
        sa.Column('unidade_destino_id', sa.Integer(), nullable=False),
        sa.Column('solicitante_id', sa.Integer(), nullable=False),
        sa.Column('aprovador_id', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default=sa.text("'solicitada'")),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['aprovador_id'], ['usuarios.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['solicitante_id'], ['usuarios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unidade_destino_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unidade_origem_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('unidade_origem_id <> unidade_destino_id', name='ck_transferencia_unidades_diferentes'),
    )
    op.create_index('ix_estoque_transferencias_unidade_origem_id', 'estoque_transferencias', ['unidade_origem_id'], unique=False)
    op.create_index('ix_estoque_transferencias_unidade_destino_id', 'estoque_transferencias', ['unidade_destino_id'], unique=False)
    op.create_index('ix_estoque_transferencias_solicitante_id', 'estoque_transferencias', ['solicitante_id'], unique=False)
    op.create_index('ix_estoque_transferencias_aprovador_id', 'estoque_transferencias', ['aprovador_id'], unique=False)
    op.create_index('ix_estoque_transferencias_status', 'estoque_transferencias', ['status'], unique=False)
    op.create_index('ix_estoque_transferencias_criado_em', 'estoque_transferencias', ['criado_em'], unique=False)

    # ---------- transferencia itens ----------
    op.create_table(
        'estoque_transferencia_itens',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('transferencia_id', sa.Integer(), nullable=False),
        sa.Column('produto_id', sa.Integer(), nullable=False),
        sa.Column('lote_id', sa.Integer(), nullable=True),
        sa.Column('numero_lote', sa.String(length=100), nullable=False, server_default=sa.text("''")),
        sa.Column('data_validade', sa.Date(), nullable=True),
        sa.Column('quantidade', sa.Integer(), nullable=False),
        sa.Column('quantidade_confirmada', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['lote_id'], ['estoque_lotes.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['produto_id'], ['estoque_produtos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['transferencia_id'], ['estoque_transferencias.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('quantidade > 0', name='ck_transferencia_item_qtd'),
        sa.CheckConstraint('quantidade_confirmada IS NULL OR quantidade_confirmada >= 0', name='ck_transferencia_item_qtd_conf'),
    )
    op.create_index('ix_estoque_transferencia_itens_transferencia_id', 'estoque_transferencia_itens', ['transferencia_id'], unique=False)
    op.create_index('ix_estoque_transferencia_itens_produto_id', 'estoque_transferencia_itens', ['produto_id'], unique=False)
    op.create_index('ix_estoque_transferencia_itens_lote_id', 'estoque_transferencia_itens', ['lote_id'], unique=False)

    # ---------- inventarios ----------
    op.create_table(
        'estoque_inventarios',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('responsavel_id', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default=sa.text("'aberto'")),
        sa.Column('data_inicio', sa.Date(), nullable=False),
        sa.Column('data_fechamento', sa.Date(), nullable=True),
        sa.Column('observacoes', sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.ForeignKeyConstraint(['responsavel_id'], ['usuarios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('data_fechamento IS NULL OR data_fechamento >= data_inicio', name='ck_inventario_datas'),
    )
    op.create_index('ix_estoque_inventarios_unidade_id', 'estoque_inventarios', ['unidade_id'], unique=False)
    op.create_index('ix_estoque_inventarios_responsavel_id', 'estoque_inventarios', ['responsavel_id'], unique=False)
    op.create_index('ix_estoque_inventarios_status', 'estoque_inventarios', ['status'], unique=False)

    # ---------- inventario itens ----------
    op.create_table(
        'estoque_inventario_itens',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('inventario_id', sa.Integer(), nullable=False),
        sa.Column('produto_id', sa.Integer(), nullable=False),
        sa.Column('lote_id', sa.Integer(), nullable=True),
        sa.Column('quantidade_contada', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('quantidade_sistema', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('divergencia', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('aprovado', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.ForeignKeyConstraint(['inventario_id'], ['estoque_inventarios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['lote_id'], ['estoque_lotes.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['produto_id'], ['estoque_produtos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('quantidade_contada >= 0', name='ck_inventario_item_contada'),
        sa.CheckConstraint('quantidade_sistema >= 0', name='ck_inventario_item_sistema'),
    )
    op.create_index('ix_estoque_inventario_itens_inventario_id', 'estoque_inventario_itens', ['inventario_id'], unique=False)
    op.create_index('ix_estoque_inventario_itens_produto_id', 'estoque_inventario_itens', ['produto_id'], unique=False)
    op.create_index('ix_estoque_inventario_itens_lote_id', 'estoque_inventario_itens', ['lote_id'], unique=False)

    # ---------- kits ----------
    op.create_table(
        'estoque_kits',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nome', sa.String(length=120), nullable=False),
        sa.Column('descricao', sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column('tipo_consulta_id', sa.Integer(), nullable=True),
        sa.Column('procedimento', sa.String(length=100), nullable=False, server_default=sa.text("''")),
        sa.Column('unidade_id', sa.Integer(), nullable=True),
        sa.Column('ativo', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['tipo_consulta_id'], ['tipos_consulta.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('length(nome) >= 2', name='ck_kits_nome'),
    )
    op.create_index('ix_estoque_kits_tipo_consulta_id', 'estoque_kits', ['tipo_consulta_id'], unique=False)
    op.create_index('ix_estoque_kits_unidade_id', 'estoque_kits', ['unidade_id'], unique=False)

    # ---------- kit itens ----------
    op.create_table(
        'estoque_kit_itens',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('kit_id', sa.Integer(), nullable=False),
        sa.Column('produto_id', sa.Integer(), nullable=False),
        sa.Column('quantidade', sa.Integer(), nullable=False),
        sa.Column('unidade_medida', sa.String(length=20), nullable=False, server_default=sa.text("'un'")),
        sa.ForeignKeyConstraint(['kit_id'], ['estoque_kits.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['produto_id'], ['estoque_produtos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('quantidade > 0', name='ck_kit_item_qtd'),
    )
    op.create_index('ix_estoque_kit_itens_kit_id', 'estoque_kit_itens', ['kit_id'], unique=False)
    op.create_index('ix_estoque_kit_itens_produto_id', 'estoque_kit_itens', ['produto_id'], unique=False)

    # ---------- alertas ----------
    op.create_table(
        'estoque_alertas',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('tipo', sa.String(length=30), nullable=False),
        sa.Column('produto_id', sa.Integer(), nullable=True),
        sa.Column('lote_id', sa.Integer(), nullable=True),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.Column('resolvido', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['lote_id'], ['estoque_lotes.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['produto_id'], ['estoque_produtos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('length(tipo) >= 3', name='ck_alertas_tipo'),
    )
    op.create_index('ix_estoque_alertas_tipo', 'estoque_alertas', ['tipo'], unique=False)
    op.create_index('ix_estoque_alertas_produto_id', 'estoque_alertas', ['produto_id'], unique=False)
    op.create_index('ix_estoque_alertas_lote_id', 'estoque_alertas', ['lote_id'], unique=False)
    op.create_index('ix_estoque_alertas_unidade_id', 'estoque_alertas', ['unidade_id'], unique=False)
    op.create_index('ix_estoque_alertas_criado_em', 'estoque_alertas', ['criado_em'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_estoque_alertas_criado_em', table_name='estoque_alertas')
    op.drop_index('ix_estoque_alertas_unidade_id', table_name='estoque_alertas')
    op.drop_index('ix_estoque_alertas_lote_id', table_name='estoque_alertas')
    op.drop_index('ix_estoque_alertas_produto_id', table_name='estoque_alertas')
    op.drop_index('ix_estoque_alertas_tipo', table_name='estoque_alertas')
    op.drop_table('estoque_alertas')

    op.drop_index('ix_estoque_kit_itens_produto_id', table_name='estoque_kit_itens')
    op.drop_index('ix_estoque_kit_itens_kit_id', table_name='estoque_kit_itens')
    op.drop_table('estoque_kit_itens')

    op.drop_index('ix_estoque_kits_unidade_id', table_name='estoque_kits')
    op.drop_index('ix_estoque_kits_tipo_consulta_id', table_name='estoque_kits')
    op.drop_table('estoque_kits')

    op.drop_index('ix_estoque_inventario_itens_lote_id', table_name='estoque_inventario_itens')
    op.drop_index('ix_estoque_inventario_itens_produto_id', table_name='estoque_inventario_itens')
    op.drop_index('ix_estoque_inventario_itens_inventario_id', table_name='estoque_inventario_itens')
    op.drop_table('estoque_inventario_itens')

    op.drop_index('ix_estoque_inventarios_status', table_name='estoque_inventarios')
    op.drop_index('ix_estoque_inventarios_responsavel_id', table_name='estoque_inventarios')
    op.drop_index('ix_estoque_inventarios_unidade_id', table_name='estoque_inventarios')
    op.drop_table('estoque_inventarios')

    op.drop_index('ix_estoque_transferencia_itens_lote_id', table_name='estoque_transferencia_itens')
    op.drop_index('ix_estoque_transferencia_itens_produto_id', table_name='estoque_transferencia_itens')
    op.drop_index('ix_estoque_transferencia_itens_transferencia_id', table_name='estoque_transferencia_itens')
    op.drop_table('estoque_transferencia_itens')

    op.drop_index('ix_estoque_transferencias_criado_em', table_name='estoque_transferencias')
    op.drop_index('ix_estoque_transferencias_status', table_name='estoque_transferencias')
    op.drop_index('ix_estoque_transferencias_aprovador_id', table_name='estoque_transferencias')
    op.drop_index('ix_estoque_transferencias_solicitante_id', table_name='estoque_transferencias')
    op.drop_index('ix_estoque_transferencias_unidade_destino_id', table_name='estoque_transferencias')
    op.drop_index('ix_estoque_transferencias_unidade_origem_id', table_name='estoque_transferencias')
    op.drop_table('estoque_transferencias')

    op.drop_index('ix_estoque_recebimento_itens_lote_id', table_name='estoque_recebimento_itens')
    op.drop_index('ix_estoque_recebimento_itens_pedido_item_id', table_name='estoque_recebimento_itens')
    op.drop_index('ix_estoque_recebimento_itens_recebimento_id', table_name='estoque_recebimento_itens')
    op.drop_table('estoque_recebimento_itens')

    op.drop_index('ix_estoque_recebimentos_criado_em', table_name='estoque_recebimentos')
    op.drop_index('ix_estoque_recebimentos_responsavel_id', table_name='estoque_recebimentos')
    op.drop_index('ix_estoque_recebimentos_pedido_id', table_name='estoque_recebimentos')
    op.drop_table('estoque_recebimentos')

    op.drop_index('ix_estoque_pedido_itens_produto_id', table_name='estoque_pedido_itens')
    op.drop_index('ix_estoque_pedido_itens_pedido_id', table_name='estoque_pedido_itens')
    op.drop_table('estoque_pedido_itens')

    op.drop_index('ix_estoque_pedidos_compra_criado_em', table_name='estoque_pedidos_compra')
    op.drop_index('ix_estoque_pedidos_compra_status', table_name='estoque_pedidos_compra')
    op.drop_index('ix_estoque_pedidos_compra_responsavel_id', table_name='estoque_pedidos_compra')
    op.drop_index('ix_estoque_pedidos_compra_unidade_destino_id', table_name='estoque_pedidos_compra')
    op.drop_index('ix_estoque_pedidos_compra_fornecedor_id', table_name='estoque_pedidos_compra')
    op.drop_table('estoque_pedidos_compra')

    op.drop_index('ix_estoque_requisicao_itens_produto_id', table_name='estoque_requisicao_itens')
    op.drop_index('ix_estoque_requisicao_itens_requisicao_id', table_name='estoque_requisicao_itens')
    op.drop_table('estoque_requisicao_itens')

    op.drop_index('ix_estoque_requisicoes_criado_em', table_name='estoque_requisicoes')
    op.drop_index('ix_estoque_requisicoes_status', table_name='estoque_requisicoes')
    op.drop_index('ix_estoque_requisicoes_responsavel_id', table_name='estoque_requisicoes')
    op.drop_index('ix_estoque_requisicoes_unidade_id', table_name='estoque_requisicoes')
    op.drop_table('estoque_requisicoes')

    op.drop_index('ix_estoque_movimentacoes_criado_em', table_name='estoque_movimentacoes')
    op.drop_index('ix_estoque_movimentacoes_usuario_id', table_name='estoque_movimentacoes')
    op.drop_index('ix_estoque_movimentacoes_chave_idempotencia', table_name='estoque_movimentacoes')
    op.drop_index('ix_estoque_movimentacoes_tipo', table_name='estoque_movimentacoes')
    op.drop_index('ix_estoque_movimentacoes_local_id', table_name='estoque_movimentacoes')
    op.drop_index('ix_estoque_movimentacoes_unidade_id', table_name='estoque_movimentacoes')
    op.drop_index('ix_estoque_movimentacoes_lote_id', table_name='estoque_movimentacoes')
    op.drop_index('ix_estoque_movimentacoes_produto_id', table_name='estoque_movimentacoes')
    op.drop_table('estoque_movimentacoes')

    op.drop_index('ix_estoque_saldo_lote_local_id', table_name='estoque_saldo_lote')
    op.drop_index('ix_estoque_saldo_lote_unidade_id', table_name='estoque_saldo_lote')
    op.drop_index('ix_estoque_saldo_lote_lote_id', table_name='estoque_saldo_lote')
    op.drop_table('estoque_saldo_lote')

    op.drop_index('ix_estoque_saldo_produto_unidade_id', table_name='estoque_saldo_produto')
    op.drop_index('ix_estoque_saldo_produto_produto_id', table_name='estoque_saldo_produto')
    op.drop_table('estoque_saldo_produto')

    op.drop_index('ix_estoque_lotes_responsavel_recebimento_id', table_name='estoque_lotes')
    op.drop_index('ix_estoque_lotes_local_id', table_name='estoque_lotes')
    op.drop_index('ix_estoque_lotes_unidade_id', table_name='estoque_lotes')
    op.drop_index('ix_estoque_lotes_data_validade', table_name='estoque_lotes')
    op.drop_index('ix_estoque_lotes_fornecedor_id', table_name='estoque_lotes')
    op.drop_index('ix_estoque_lotes_produto_id', table_name='estoque_lotes')
    op.drop_table('estoque_lotes')

    op.drop_index('ix_estoque_locais_armazenamento_unidade_id', table_name='estoque_locais_armazenamento')
    op.drop_table('estoque_locais_armazenamento')

    op.drop_index('ix_estoque_produtos_codigo_interno', table_name='estoque_produtos')
    op.drop_index('ix_estoque_produtos_codigo_barras', table_name='estoque_produtos')
    op.drop_index('ix_estoque_produtos_categoria_id', table_name='estoque_produtos')
    op.drop_index('ix_estoque_produtos_nome_busca', table_name='estoque_produtos')
    op.drop_table('estoque_produtos')

    op.drop_index('ix_estoque_fornecedores_cnpj', table_name='estoque_fornecedores')
    op.drop_table('estoque_fornecedores')

    op.drop_index('ix_estoque_categorias_categoria_pai_id', table_name='estoque_categorias')
    op.drop_index('ix_estoque_categorias_nome_busca', table_name='estoque_categorias')
    op.drop_table('estoque_categorias')
