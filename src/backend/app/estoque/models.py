"""Modelos de dados do módulo de estoque, compras e insumos clínicos."""

from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class CategoriaEstoque(Base):
    """Classificação hierárquica de produtos/insumos."""

    __tablename__ = "estoque_categorias"
    __table_args__ = (
        CheckConstraint("length(nome) >= 2", name="ck_estoque_categorias_nome"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    nome_busca: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    categoria_pai_id: Mapped[int | None] = mapped_column(
        ForeignKey("estoque_categorias.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ativo: Mapped[bool] = mapped_column(default=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    pai = relationship("CategoriaEstoque", remote_side=[id], lazy="joined")
    produtos = relationship("ProdutoEstoque", back_populates="categoria", lazy="selectin")


class ProdutoEstoque(Base):
    """Catálogo de produtos e insumos clínicos."""

    __tablename__ = "estoque_produtos"
    __table_args__ = (
        CheckConstraint("estoque_minimo >= 0", name="ck_produtos_estoque_minimo"),
        CheckConstraint(
            "estoque_maximo = 0 OR estoque_maximo >= estoque_minimo",
            name="ck_produtos_estoque_max_min",
        ),
        CheckConstraint("ponto_reposicao >= 0", name="ck_produtos_ponto_reposicao"),
        CheckConstraint("fator_conversao > 0", name="ck_produtos_fator_conversao"),
        UniqueConstraint("codigo_interno", name="uq_produtos_codigo_interno"),
        Index(
            "uq_produtos_codigo_barras",
            "codigo_barras",
            unique=True,
            postgresql_where=text("codigo_barras IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo_interno: Mapped[str] = mapped_column(String(50), nullable=False)
    codigo_barras: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    nome_busca: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    descricao: Mapped[str] = mapped_column(Text, default="")
    categoria_id: Mapped[int | None] = mapped_column(
        ForeignKey("estoque_categorias.id", ondelete="SET NULL"), nullable=True, index=True
    )
    fabricante: Mapped[str] = mapped_column(String(100), default="")
    marca: Mapped[str] = mapped_column(String(100), default="")
    unidade_medida: Mapped[str] = mapped_column(String(20), nullable=False)  # ex.: un, cx, ml, g
    unidade_compra: Mapped[str] = mapped_column(String(20), nullable=False)  # ex.: cx, pacote
    fator_conversao: Mapped[int] = mapped_column(Integer, default=1)  # quantas unidades_medida em 1 unidade_compra
    ativo: Mapped[bool] = mapped_column(default=True)
    estoque_minimo: Mapped[int] = mapped_column(Integer, default=0)
    estoque_maximo: Mapped[int] = mapped_column(Integer, default=0)
    ponto_reposicao: Mapped[int] = mapped_column(Integer, default=0)
    controle_lote: Mapped[bool] = mapped_column(default=False)
    controle_validade: Mapped[bool] = mapped_column(default=False)
    armazenamento_especial: Mapped[bool] = mapped_column(default=False)
    observacoes: Mapped[str] = mapped_column(Text, default="")
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    criado_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )

    categoria = relationship("CategoriaEstoque", back_populates="produtos", lazy="joined")
    lotes = relationship("LoteEstoque", back_populates="produto", lazy="selectin")
    movimentacoes = relationship("MovimentacaoEstoque", back_populates="produto", lazy="selectin")
    saldos = relationship("SaldoProduto", back_populates="produto", lazy="selectin")
    kit_itens = relationship("KitItem", back_populates="produto", lazy="selectin")
    fornecedores = relationship(
        "ProdutoFornecedor", back_populates="produto", lazy="selectin"
    )


class LocalArmazenamento(Base):
    """Local físico de armazenamento dentro de uma unidade."""

    __tablename__ = "estoque_locais_armazenamento"
    __table_args__ = (
        CheckConstraint("length(nome) >= 2", name="ck_locais_nome"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    descricao: Mapped[str] = mapped_column(Text, default="")
    ativo: Mapped[bool] = mapped_column(default=True)

    unidade = relationship("Unidade", lazy="joined")


class SaldoProduto(Base):
    """Saldo agregado de um produto em uma unidade."""

    __tablename__ = "estoque_saldo_produto"
    __table_args__ = (
        CheckConstraint("saldo_disponivel >= 0", name="ck_saldo_produto_disponivel"),
        CheckConstraint("saldo_reservado >= 0", name="ck_saldo_produto_reservado"),
        CheckConstraint("saldo_em_transito >= 0", name="ck_saldo_produto_transito"),
        UniqueConstraint("produto_id", "unidade_id", name="uq_saldo_produto_unidade"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_produtos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unidade_id: Mapped[int] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    saldo_disponivel: Mapped[int] = mapped_column(Integer, default=0)
    saldo_reservado: Mapped[int] = mapped_column(Integer, default=0)
    saldo_em_transito: Mapped[int] = mapped_column(Integer, default=0)
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    produto = relationship("ProdutoEstoque", back_populates="saldos", lazy="joined")
    unidade = relationship("Unidade", lazy="joined")


class LoteEstoque(Base):
    """Lote de um produto, com validade e rastreabilidade."""

    __tablename__ = "estoque_lotes"
    __table_args__ = (
        CheckConstraint("quantidade_recebida >= 0", name="ck_lotes_qtd_recebida"),
        CheckConstraint("quantidade_atual >= 0", name="ck_lotes_qtd_atual"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_produtos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fornecedor_id: Mapped[int | None] = mapped_column(
        ForeignKey("estoque_fornecedores.id", ondelete="SET NULL"), nullable=True, index=True
    )
    numero_lote: Mapped[str] = mapped_column(String(100), nullable=False)
    data_fabricacao: Mapped[date | None] = mapped_column(Date, nullable=True)
    data_validade: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    quantidade_recebida: Mapped[int] = mapped_column(Integer, default=0)
    quantidade_atual: Mapped[int] = mapped_column(Integer, default=0)
    unidade_id: Mapped[int] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    local_id: Mapped[int | None] = mapped_column(
        ForeignKey("estoque_locais_armazenamento.id", ondelete="SET NULL"), nullable=True
    )
    documento_origem: Mapped[str] = mapped_column(String(100), default="")
    responsavel_recebimento_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), default="ativo", nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    produto = relationship("ProdutoEstoque", back_populates="lotes", lazy="joined")
    fornecedor = relationship("FornecedorEstoque", lazy="joined")
    unidade = relationship("Unidade", lazy="joined")
    local = relationship("LocalArmazenamento", lazy="joined")
    saldos = relationship("SaldoLote", back_populates="lote", lazy="selectin")
    movimentacoes = relationship("MovimentacaoEstoque", back_populates="lote", lazy="selectin")


class SaldoLote(Base):
    """Saldo de um lote em uma unidade/local."""

    __tablename__ = "estoque_saldo_lote"
    __table_args__ = (
        CheckConstraint("quantidade >= 0", name="ck_saldo_lote_quantidade"),
        UniqueConstraint("lote_id", "unidade_id", "local_id", name="uq_saldo_lote_local"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_lotes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unidade_id: Mapped[int] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    local_id: Mapped[int | None] = mapped_column(
        ForeignKey("estoque_locais_armazenamento.id", ondelete="SET NULL"), nullable=True
    )
    quantidade: Mapped[int] = mapped_column(Integer, default=0)

    lote = relationship("LoteEstoque", back_populates="saldos", lazy="joined")
    unidade = relationship("Unidade", lazy="joined")


class MovimentacaoEstoque(Base):
    """Livro imutável de movimentações de estoque."""

    __tablename__ = "estoque_movimentacoes"
    __table_args__ = (
        CheckConstraint("quantidade <> 0", name="ck_movimentacao_quantidade_nao_zero"),
        Index(
            "uq_movimentacao_idempotencia",
            "chave_idempotencia",
            unique=True,
            postgresql_where=text("chave_idempotencia IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_produtos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lote_id: Mapped[int | None] = mapped_column(
        ForeignKey("estoque_lotes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    unidade_id: Mapped[int] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    local_id: Mapped[int | None] = mapped_column(
        ForeignKey("estoque_locais_armazenamento.id", ondelete="SET NULL"), nullable=True
    )
    tipo: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    quantidade: Mapped[int] = mapped_column(Integer, nullable=False)
    custo_unitario_centavos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    custo_total_centavos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    documento_referencia: Mapped[str] = mapped_column(String(100), default="")
    motivo: Mapped[str] = mapped_column(String(200), default="")
    observacoes: Mapped[str] = mapped_column(Text, default="")
    operacao_origem: Mapped[str] = mapped_column(String(100), default="")
    chave_idempotencia: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True, index=True
    )
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    produto = relationship("ProdutoEstoque", back_populates="movimentacoes", lazy="joined")
    lote = relationship("LoteEstoque", back_populates="movimentacoes", lazy="joined")
    unidade = relationship("Unidade", lazy="joined")


class FornecedorEstoque(Base):
    """Fornecedores de insumos clínicos."""

    __tablename__ = "estoque_fornecedores"
    __table_args__ = (
        CheckConstraint("length(razao_social) >= 2", name="ck_fornecedores_razao_social"),
        Index(
            "uq_fornecedores_cnpj",
            "cnpj",
            unique=True,
            postgresql_where=text("cnpj IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    razao_social: Mapped[str] = mapped_column(String(150), nullable=False)
    nome_fantasia: Mapped[str] = mapped_column(String(150), default="")
    cnpj: Mapped[str | None] = mapped_column(String(18), nullable=True, index=True)
    inscricao_estadual: Mapped[str | None] = mapped_column(String(20), nullable=True)
    contato: Mapped[str] = mapped_column(String(100), default="")
    telefone: Mapped[str] = mapped_column(String(20), default="")
    email: Mapped[str] = mapped_column(String(100), default="")
    endereco: Mapped[str] = mapped_column(String(200), default="")
    situacao_cadastral: Mapped[str] = mapped_column(String(30), default="")
    observacoes: Mapped[str] = mapped_column(Text, default="")
    prazo_medio_entrega_dias: Mapped[int] = mapped_column(Integer, default=0)
    condicoes_comerciais: Mapped[str] = mapped_column(Text, default="")
    ativo: Mapped[bool] = mapped_column(default=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    produtos = relationship("ProdutoFornecedor", back_populates="fornecedor", lazy="selectin")
    pedidos = relationship("PedidoCompra", back_populates="fornecedor", lazy="selectin")


class ProdutoFornecedor(Base):
    """Associação produto x fornecedor com histórico de preço."""

    __tablename__ = "estoque_produto_fornecedor"
    __table_args__ = (
        CheckConstraint("preco_ultima_compra_centavos >= 0", name="ck_produto_fornecedor_preco"),
        UniqueConstraint("produto_id", "fornecedor_id", name="uq_produto_fornecedor"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_produtos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fornecedor_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_fornecedores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    preco_ultima_compra_centavos: Mapped[int] = mapped_column(Integer, default=0)
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    produto = relationship("ProdutoEstoque", back_populates="fornecedores", lazy="joined")
    fornecedor = relationship("FornecedorEstoque", back_populates="produtos", lazy="joined")


class RequisicaoCompra(Base):
    """Requisição de materiais de uma unidade."""

    __tablename__ = "estoque_requisicoes"
    __table_args__ = (
        CheckConstraint("length(justificativa) >= 5", name="ck_requisicoes_justificativa"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    responsavel_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    justificativa: Mapped[str] = mapped_column(Text, nullable=False)
    prioridade: Mapped[str] = mapped_column(String(10), default="media", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="rascunho", nullable=False, index=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    unidade = relationship("Unidade", lazy="joined")
    responsavel = relationship("Usuario", lazy="joined")
    itens = relationship("RequisicaoItem", back_populates="requisicao", lazy="selectin", cascade="all, delete-orphan")


class RequisicaoItem(Base):
    """Item de uma requisição de compra."""

    __tablename__ = "estoque_requisicao_itens"
    __table_args__ = (
        CheckConstraint("quantidade > 0", name="ck_requisicao_item_qtd"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    requisicao_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_requisicoes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    produto_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_produtos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantidade: Mapped[int] = mapped_column(Integer, nullable=False)
    observacoes: Mapped[str] = mapped_column(Text, default="")

    requisicao = relationship("RequisicaoCompra", back_populates="itens", lazy="joined")
    produto = relationship("ProdutoEstoque", lazy="joined")


class PedidoCompra(Base):
    """Pedido de compra para um fornecedor."""

    __tablename__ = "estoque_pedidos_compra"
    __table_args__ = (
        CheckConstraint("desconto_centavos >= 0", name="ck_pedido_desconto"),
        CheckConstraint("frete_centavos >= 0", name="ck_pedido_frete"),
        CheckConstraint("subtotal_centavos >= 0", name="ck_pedido_subtotal"),
        CheckConstraint("total_centavos >= 0", name="ck_pedido_total"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    fornecedor_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_fornecedores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unidade_destino_id: Mapped[int] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    responsavel_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    desconto_centavos: Mapped[int] = mapped_column(Integer, default=0)
    frete_centavos: Mapped[int] = mapped_column(Integer, default=0)
    condicoes_pagamento: Mapped[str] = mapped_column(Text, default="")
    prazo_previsto: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="rascunho", nullable=False, index=True)
    subtotal_centavos: Mapped[int] = mapped_column(Integer, default=0)
    total_centavos: Mapped[int] = mapped_column(Integer, default=0)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    fornecedor = relationship("FornecedorEstoque", back_populates="pedidos", lazy="joined")
    unidade_destino = relationship("Unidade", lazy="joined")
    responsavel = relationship("Usuario", lazy="joined")
    itens = relationship("PedidoItem", back_populates="pedido", lazy="selectin", cascade="all, delete-orphan")
    recebimentos = relationship("RecebimentoCompra", back_populates="pedido", lazy="selectin")


class PedidoItem(Base):
    """Item de um pedido de compra."""

    __tablename__ = "estoque_pedido_itens"
    __table_args__ = (
        CheckConstraint("quantidade_pedida > 0", name="ck_pedido_item_qtd_pedida"),
        CheckConstraint("quantidade_recebida >= 0", name="ck_pedido_item_qtd_recebida"),
        CheckConstraint("quantidade_recebida <= quantidade_pedida", name="ck_pedido_item_qtd_recebida_limite"),
        CheckConstraint("preco_unitario_centavos >= 0", name="ck_pedido_item_preco"),
        CheckConstraint("desconto_centavos >= 0", name="ck_pedido_item_desconto"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_pedidos_compra.id", ondelete="CASCADE"), nullable=False, index=True
    )
    produto_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_produtos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantidade_pedida: Mapped[int] = mapped_column(Integer, nullable=False)
    quantidade_recebida: Mapped[int] = mapped_column(Integer, default=0)
    preco_unitario_centavos: Mapped[int] = mapped_column(Integer, nullable=False)
    desconto_centavos: Mapped[int] = mapped_column(Integer, default=0)

    pedido = relationship("PedidoCompra", back_populates="itens", lazy="joined")
    produto = relationship("ProdutoEstoque", lazy="joined")
    recebimentos = relationship("RecebimentoItem", back_populates="pedido_item", lazy="selectin")


class RecebimentoCompra(Base):
    """Recebimento (integral ou parcial) de um pedido de compra."""

    __tablename__ = "estoque_recebimentos"
    __table_args__ = (
        CheckConstraint("length(documento_fiscal_referencia) >= 0", name="ck_recebimento_doc"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_pedidos_compra.id", ondelete="CASCADE"), nullable=False, index=True
    )
    responsavel_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    documento_fiscal_referencia: Mapped[str] = mapped_column(String(100), default="")
    observacoes: Mapped[str] = mapped_column(Text, default="")
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    pedido = relationship("PedidoCompra", back_populates="recebimentos", lazy="joined")
    responsavel = relationship("Usuario", lazy="joined")
    itens = relationship("RecebimentoItem", back_populates="recebimento", lazy="selectin", cascade="all, delete-orphan")


class RecebimentoItem(Base):
    """Item recebido, com lote, validade e custo efetivo."""

    __tablename__ = "estoque_recebimento_itens"
    __table_args__ = (
        CheckConstraint("quantidade_recebida > 0", name="ck_recebimento_item_qtd"),
        CheckConstraint("custo_unitario_centavos >= 0", name="ck_recebimento_item_preco"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    recebimento_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_recebimentos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pedido_item_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_pedido_itens.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantidade_recebida: Mapped[int] = mapped_column(Integer, nullable=False)
    lote_id: Mapped[int | None] = mapped_column(
        ForeignKey("estoque_lotes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    numero_lote: Mapped[str] = mapped_column(String(100), default="")
    data_validade: Mapped[date | None] = mapped_column(Date, nullable=True)
    custo_unitario_centavos: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="aceito", nullable=False)

    recebimento = relationship("RecebimentoCompra", back_populates="itens", lazy="joined")
    pedido_item = relationship("PedidoItem", back_populates="recebimentos", lazy="joined")
    lote = relationship("LoteEstoque", lazy="joined")


class TransferenciaEstoque(Base):
    """Transferência de produtos entre unidades."""

    __tablename__ = "estoque_transferencias"
    __table_args__ = (
        CheckConstraint("unidade_origem_id <> unidade_destino_id", name="ck_transferencia_unidades_diferentes"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_origem_id: Mapped[int] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unidade_destino_id: Mapped[int] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    solicitante_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    aprovador_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), default="solicitada", nullable=False, index=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    unidade_origem = relationship("Unidade", foreign_keys=[unidade_origem_id], lazy="joined")
    unidade_destino = relationship("Unidade", foreign_keys=[unidade_destino_id], lazy="joined")
    solicitante = relationship("Usuario", foreign_keys=[solicitante_id], lazy="joined")
    aprovador = relationship("Usuario", foreign_keys=[aprovador_id], lazy="joined")
    itens = relationship("TransferenciaItem", back_populates="transferencia", lazy="selectin", cascade="all, delete-orphan")


class TransferenciaItem(Base):
    """Item de uma transferência, preservando lote e validade."""

    __tablename__ = "estoque_transferencia_itens"
    __table_args__ = (
        CheckConstraint("quantidade > 0", name="ck_transferencia_item_qtd"),
        CheckConstraint("quantidade_confirmada IS NULL OR quantidade_confirmada >= 0", name="ck_transferencia_item_qtd_conf"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    transferencia_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_transferencias.id", ondelete="CASCADE"), nullable=False, index=True
    )
    produto_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_produtos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lote_id: Mapped[int | None] = mapped_column(
        ForeignKey("estoque_lotes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    numero_lote: Mapped[str] = mapped_column(String(100), default="")
    data_validade: Mapped[date | None] = mapped_column(Date, nullable=True)
    quantidade: Mapped[int] = mapped_column(Integer, nullable=False)
    quantidade_confirmada: Mapped[int | None] = mapped_column(Integer, nullable=True)

    transferencia = relationship("TransferenciaEstoque", back_populates="itens", lazy="joined")
    produto = relationship("ProdutoEstoque", lazy="joined")


class InventarioFisico(Base):
    """Inventário físico de uma unidade."""

    __tablename__ = "estoque_inventarios"
    __table_args__ = (
        CheckConstraint("data_fechamento IS NULL OR data_fechamento >= data_inicio", name="ck_inventario_datas"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    responsavel_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="aberto", nullable=False, index=True)
    data_inicio: Mapped[date] = mapped_column(Date, nullable=False)
    data_fechamento: Mapped[date | None] = mapped_column(Date, nullable=True)
    observacoes: Mapped[str] = mapped_column(Text, default="")

    unidade = relationship("Unidade", lazy="joined")
    responsavel = relationship("Usuario", lazy="joined")
    itens = relationship("InventarioItem", back_populates="inventario", lazy="selectin", cascade="all, delete-orphan")


class InventarioItem(Base):
    """Item contado em um inventário físico."""

    __tablename__ = "estoque_inventario_itens"
    __table_args__ = (
        CheckConstraint("quantidade_contada >= 0", name="ck_inventario_item_contada"),
        CheckConstraint("quantidade_sistema >= 0", name="ck_inventario_item_sistema"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    inventario_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_inventarios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    produto_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_produtos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lote_id: Mapped[int | None] = mapped_column(
        ForeignKey("estoque_lotes.id", ondelete="SET NULL"), nullable=True
    )
    quantidade_contada: Mapped[int] = mapped_column(Integer, default=0)
    quantidade_sistema: Mapped[int] = mapped_column(Integer, default=0)
    divergencia: Mapped[int] = mapped_column(Integer, default=0)
    aprovado: Mapped[bool] = mapped_column(default=False)

    inventario = relationship("InventarioFisico", back_populates="itens", lazy="joined")
    produto = relationship("ProdutoEstoque", lazy="joined")


class KitEstoque(Base):
    """Kit configurável de materiais para procedimento/tipo de consulta."""

    __tablename__ = "estoque_kits"
    __table_args__ = (
        CheckConstraint("length(nome) >= 2", name="ck_kits_nome"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    descricao: Mapped[str] = mapped_column(Text, default="")
    tipo_consulta_id: Mapped[int | None] = mapped_column(
        ForeignKey("tipos_consulta.id", ondelete="SET NULL"), nullable=True, index=True
    )
    procedimento: Mapped[str] = mapped_column(String(100), default="")
    unidade_id: Mapped[int | None] = mapped_column(
        ForeignKey("unidades.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ativo: Mapped[bool] = mapped_column(default=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    itens = relationship("KitItem", back_populates="kit", lazy="selectin", cascade="all, delete-orphan")


class KitItem(Base):
    """Item de um kit de consumo clínico."""

    __tablename__ = "estoque_kit_itens"
    __table_args__ = (
        CheckConstraint("quantidade > 0", name="ck_kit_item_qtd"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kit_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_kits.id", ondelete="CASCADE"), nullable=False, index=True
    )
    produto_id: Mapped[int] = mapped_column(
        ForeignKey("estoque_produtos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantidade: Mapped[int] = mapped_column(Integer, nullable=False)
    unidade_medida: Mapped[str] = mapped_column(String(20), default="un")

    kit = relationship("KitEstoque", back_populates="itens", lazy="joined")
    produto = relationship("ProdutoEstoque", back_populates="kit_itens", lazy="joined")


class AlertaEstoque(Base):
    """Alerta gerado (estoque baixo, vencido, quarentena, etc.)."""

    __tablename__ = "estoque_alertas"
    __table_args__ = (
        CheckConstraint("length(tipo) >= 3", name="ck_alertas_tipo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    produto_id: Mapped[int | None] = mapped_column(
        ForeignKey("estoque_produtos.id", ondelete="CASCADE"), nullable=True, index=True
    )
    lote_id: Mapped[int | None] = mapped_column(
        ForeignKey("estoque_lotes.id", ondelete="CASCADE"), nullable=True, index=True
    )
    unidade_id: Mapped[int] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resolvido: Mapped[bool] = mapped_column(default=False)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    produto = relationship("ProdutoEstoque", lazy="joined")
    lote = relationship("LoteEstoque", lazy="joined")
    unidade = relationship("Unidade", lazy="joined")


# Necessário para o UniqueConstraint condicional de código de barras.
