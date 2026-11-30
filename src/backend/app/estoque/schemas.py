"""Schemas Pydantic do módulo de estoque, compras e insumos clínicos."""

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


# ---------------- Categorias ----------------


class CategoriaEstoqueIn(BaseModel):
    nome: str = Field(min_length=2, max_length=100)
    categoria_pai_id: Optional[int] = Field(default=None)


class CategoriaEstoqueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    nome_busca: str
    categoria_pai_id: Optional[int]
    ativo: bool
    criado_em: datetime


# ---------------- Produtos ----------------


class ProdutoEstoqueIn(BaseModel):
    codigo_interno: str = Field(min_length=1, max_length=50)
    codigo_barras: Optional[str] = Field(default=None, max_length=50)
    nome: str = Field(min_length=2, max_length=150)
    descricao: str = Field(default="", max_length=2000)
    categoria_id: Optional[int] = None
    fabricante: str = Field(default="", max_length=100)
    marca: str = Field(default="", max_length=100)
    unidade_medida: str = Field(min_length=1, max_length=20)
    unidade_compra: str = Field(min_length=1, max_length=20)
    fator_conversao: int = Field(default=1, ge=1)
    estoque_minimo: int = Field(default=0, ge=0)
    estoque_maximo: int = Field(default=0, ge=0)
    ponto_reposicao: int = Field(default=0, ge=0)
    controle_lote: bool = Field(default=False)
    controle_validade: bool = Field(default=False)
    armazenamento_especial: bool = Field(default=False)
    observacoes: str = Field(default="")

    @model_validator(mode="after")
    def _validar_limites_estoque(self) -> "ProdutoEstoqueIn":
        if self.estoque_maximo != 0 and self.estoque_maximo < self.estoque_minimo:
            raise ValueError(
                "estoque_maximo deve ser zero (sem limite) ou maior ou igual a estoque_minimo."
            )
        return self


class ProdutoEstoqueEdicao(BaseModel):
    codigo_interno: Optional[str] = Field(default=None, min_length=1, max_length=50)
    codigo_barras: Optional[str] = Field(default=None, max_length=50)
    nome: Optional[str] = Field(default=None, min_length=2, max_length=150)
    descricao: Optional[str] = Field(default=None, max_length=2000)
    categoria_id: Optional[int] = None
    fabricante: Optional[str] = Field(default=None, max_length=100)
    marca: Optional[str] = Field(default=None, max_length=100)
    unidade_medida: Optional[str] = Field(default=None, min_length=1, max_length=20)
    unidade_compra: Optional[str] = Field(default=None, min_length=1, max_length=20)
    fator_conversao: Optional[int] = Field(default=None, ge=1)
    estoque_minimo: Optional[int] = Field(default=None, ge=0)
    estoque_maximo: Optional[int] = Field(default=None, ge=0)
    ponto_reposicao: Optional[int] = Field(default=None, ge=0)
    controle_lote: Optional[bool] = None
    controle_validade: Optional[bool] = None
    armazenamento_especial: Optional[bool] = None
    observacoes: Optional[str] = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _validar_limites_estoque(self) -> "ProdutoEstoqueEdicao":
        if (
            self.estoque_minimo is not None
            and self.estoque_maximo is not None
            and self.estoque_maximo != 0
            and self.estoque_maximo < self.estoque_minimo
        ):
            raise ValueError(
                "estoque_maximo deve ser zero (sem limite) ou maior ou igual a estoque_minimo."
            )
        return self


class ProdutoEstoqueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    codigo_interno: str
    codigo_barras: Optional[str]
    nome: str
    descricao: str
    categoria_id: Optional[int]
    categoria_nome: Optional[str] = None
    fabricante: str
    marca: str
    unidade_medida: str
    unidade_compra: str
    fator_conversao: int
    ativo: bool
    estoque_minimo: int
    estoque_maximo: int
    ponto_reposicao: int
    controle_lote: bool
    controle_validade: bool
    armazenamento_especial: bool
    observacoes: str
    criado_em: datetime


# ---------------- Locais de armazenamento ----------------


class LocalArmazenamentoIn(BaseModel):
    unidade_id: int
    nome: str = Field(min_length=2, max_length=100)
    descricao: str = Field(default="")


class LocalArmazenamentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unidade_id: int
    nome: str
    descricao: str
    ativo: bool


# ---------------- Fornecedores ----------------


class FornecedorEstoqueIn(BaseModel):
    razao_social: str = Field(min_length=2, max_length=150)
    nome_fantasia: str = Field(default="", max_length=150)
    cnpj: Optional[str] = Field(default=None, max_length=18)
    inscricao_estadual: Optional[str] = Field(default=None, max_length=20)
    contato: str = Field(default="", max_length=100)
    telefone: str = Field(default="", max_length=20)
    email: str = Field(default="", max_length=100)
    endereco: str = Field(default="", max_length=200)
    situacao_cadastral: str = Field(default="", max_length=30)
    observacoes: str = Field(default="")
    prazo_medio_entrega_dias: int = Field(default=0, ge=0)
    condicoes_comerciais: str = Field(default="")


class FornecedorEstoqueEdicao(BaseModel):
    razao_social: Optional[str] = Field(default=None, min_length=2, max_length=150)
    nome_fantasia: Optional[str] = Field(default=None, max_length=150)
    cnpj: Optional[str] = Field(default=None, max_length=18)
    inscricao_estadual: Optional[str] = Field(default=None, max_length=20)
    contato: Optional[str] = Field(default=None, max_length=100)
    telefone: Optional[str] = Field(default=None, max_length=20)
    email: Optional[str] = Field(default=None, max_length=100)
    endereco: Optional[str] = Field(default=None, max_length=200)
    situacao_cadastral: Optional[str] = Field(default=None, max_length=30)
    observacoes: Optional[str] = None
    prazo_medio_entrega_dias: Optional[int] = Field(default=None, ge=0)
    condicoes_comerciais: Optional[str] = None


class FornecedorEstoqueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    razao_social: str
    nome_fantasia: str
    cnpj: Optional[str]
    inscricao_estadual: Optional[str]
    contato: str
    telefone: str
    email: str
    endereco: str
    situacao_cadastral: str
    observacoes: str
    prazo_medio_entrega_dias: int
    condicoes_comerciais: str
    ativo: bool
    criado_em: datetime


# ---------------- Saldo ----------------


class SaldoProdutoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    produto_id: int
    produto_nome: str
    codigo_interno: str
    unidade_id: int
    unidade_nome: str
    saldo_disponivel: int
    saldo_reservado: int
    saldo_em_transito: int
    estoque_minimo: int
    ponto_reposicao: int


class SaldoLoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    lote_id: int
    numero_lote: str
    data_validade: Optional[date]
    unidade_id: int
    local_id: Optional[int]
    quantidade: int
    status: str


# ---------------- Lotes ----------------


class LoteEstoqueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    produto_id: int
    produto_nome: str
    fornecedor_id: Optional[int]
    fornecedor_nome: Optional[str]
    numero_lote: str
    data_fabricacao: Optional[date]
    data_validade: Optional[date]
    quantidade_recebida: int
    quantidade_atual: int
    unidade_id: int
    local_id: Optional[int]
    documento_origem: str
    responsavel_recebimento_id: Optional[int]
    status: str
    criado_em: datetime


# ---------------- Movimentações ----------------


class MovimentacaoEstoqueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    produto_id: int
    produto_nome: str
    lote_id: Optional[int]
    numero_lote: Optional[str]
    unidade_id: int
    local_id: Optional[int]
    tipo: str
    quantidade: int
    custo_unitario_centavos: Optional[int]
    custo_total_centavos: Optional[int]
    documento_referencia: str
    motivo: str
    observacoes: str
    operacao_origem: str
    chave_idempotencia: Optional[str]
    usuario_id: Optional[int]
    criado_em: datetime


# ---------------- Requisições ----------------


class RequisicaoItemIn(BaseModel):
    produto_id: int
    quantidade: int = Field(gt=0)
    observacoes: str = Field(default="")


class RequisicaoCompraIn(BaseModel):
    unidade_id: int
    justificativa: str = Field(min_length=5, max_length=2000)
    prioridade: str = Field(default="media")
    itens: list[RequisicaoItemIn] = Field(min_length=1)


class RequisicaoItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    requisicao_id: int
    produto_id: int
    produto_nome: str
    quantidade: int
    observacoes: str


class RequisicaoCompraOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unidade_id: int
    unidade_nome: str
    responsavel_id: int
    responsavel_nome: str
    justificativa: str
    prioridade: str
    status: str
    criado_em: datetime
    atualizado_em: datetime
    itens: list[RequisicaoItemOut] = []


# ---------------- Pedidos de compra ----------------


class PedidoItemIn(BaseModel):
    produto_id: int
    quantidade_pedida: int = Field(gt=0)
    preco_unitario_centavos: int = Field(ge=0)
    desconto_centavos: int = Field(default=0, ge=0)


class PedidoCompraIn(BaseModel):
    fornecedor_id: int
    unidade_destino_id: int
    desconto_centavos: int = Field(default=0, ge=0)
    frete_centavos: int = Field(default=0, ge=0)
    condicoes_pagamento: str = Field(default="")
    prazo_previsto: Optional[date] = None
    itens: list[PedidoItemIn] = Field(min_length=1)


class PedidoItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pedido_id: int
    produto_id: int
    produto_nome: str
    quantidade_pedida: int
    quantidade_recebida: int
    preco_unitario_centavos: int
    desconto_centavos: int


class PedidoCompraOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fornecedor_id: int
    fornecedor_nome: str
    unidade_destino_id: int
    unidade_destino_nome: str
    responsavel_id: int
    responsavel_nome: str
    desconto_centavos: int
    frete_centavos: int
    condicoes_pagamento: str
    prazo_previsto: Optional[date]
    status: str
    subtotal_centavos: int
    total_centavos: int
    criado_em: datetime
    atualizado_em: datetime
    itens: list[PedidoItemOut] = []


# ---------------- Recebimentos ----------------


class RecebimentoItemIn(BaseModel):
    pedido_item_id: int
    quantidade_recebida: int = Field(gt=0)
    lote_id: Optional[int] = None
    numero_lote: str = Field(default="", max_length=100)
    data_validade: Optional[date] = None
    custo_unitario_centavos: int = Field(ge=0)
    status: str = Field(default="aceito")


class RecebimentoCompraIn(BaseModel):
    pedido_id: int
    documento_fiscal_referencia: str = Field(default="", max_length=100)
    observacoes: str = Field(default="")
    itens: list[RecebimentoItemIn] = Field(min_length=1)


class RecebimentoItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recebimento_id: int
    pedido_item_id: int
    produto_id: int
    produto_nome: str
    quantidade_recebida: int
    lote_id: Optional[int]
    numero_lote: str
    data_validade: Optional[date]
    custo_unitario_centavos: int
    status: str


class RecebimentoCompraOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pedido_id: int
    pedido_numero: int
    responsavel_id: int
    responsavel_nome: str
    documento_fiscal_referencia: str
    observacoes: str
    criado_em: datetime
    itens: list[RecebimentoItemOut] = []


# ---------------- Transferências ----------------


class TransferenciaItemIn(BaseModel):
    produto_id: int
    lote_id: Optional[int] = None
    numero_lote: str = Field(default="", max_length=100)
    data_validade: Optional[date] = None
    quantidade: int = Field(gt=0)


class TransferenciaEstoqueIn(BaseModel):
    unidade_origem_id: int
    unidade_destino_id: int
    itens: list[TransferenciaItemIn] = Field(min_length=1)


class TransferenciaItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    transferencia_id: int
    produto_id: int
    produto_nome: str
    lote_id: Optional[int]
    numero_lote: str
    data_validade: Optional[date]
    quantidade: int
    quantidade_confirmada: Optional[int]


class TransferenciaEstoqueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unidade_origem_id: int
    unidade_origem_nome: str
    unidade_destino_id: int
    unidade_destino_nome: str
    solicitante_id: int
    solicitante_nome: str
    aprovador_id: Optional[int]
    aprovador_nome: Optional[str]
    status: str
    criado_em: datetime
    atualizado_em: datetime
    itens: list[TransferenciaItemOut] = []


# ---------------- Inventário ----------------


class InventarioFisicoIn(BaseModel):
    unidade_id: int
    observacoes: str = Field(default="")


class InventarioItemIn(BaseModel):
    produto_id: int
    lote_id: Optional[int] = None
    quantidade_contada: int = Field(ge=0)


class InventarioItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    inventario_id: int
    produto_id: int
    produto_nome: str
    lote_id: Optional[int]
    quantidade_contada: int
    quantidade_sistema: int
    divergencia: int
    aprovado: bool


class InventarioFisicoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unidade_id: int
    unidade_nome: str
    responsavel_id: int
    responsavel_nome: str
    status: str
    data_inicio: date
    data_fechamento: Optional[date]
    observacoes: str
    itens: list[InventarioItemOut] = []


# ---------------- Kits ----------------


class KitItemIn(BaseModel):
    produto_id: int
    quantidade: int = Field(gt=0)
    unidade_medida: str = Field(default="un", max_length=20)


class KitEstoqueIn(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    descricao: str = Field(default="")
    tipo_consulta_id: Optional[int] = None
    procedimento: str = Field(default="", max_length=100)
    unidade_id: Optional[int] = None
    itens: list[KitItemIn] = Field(min_length=1)


class KitItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kit_id: int
    produto_id: int
    produto_nome: str
    quantidade: int
    unidade_medida: str


class KitEstoqueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    descricao: str
    tipo_consulta_id: Optional[int]
    procedimento: str
    unidade_id: Optional[int]
    ativo: bool
    criado_em: datetime
    itens: list[KitItemOut] = []


# ---------------- Consumo clínico ----------------


class ReservaKitIn(BaseModel):
    kit_id: int
    unidade_id: int
    atendimento_id: Optional[int] = None
    profissional_id: Optional[int] = None


class ConsumoConfirmarIn(BaseModel):
    produto_id: int
    quantidade: int = Field(gt=0)
    unidade_id: int
    lote_id: Optional[int] = None
    atendimento_id: Optional[int] = None
    motivo: str = Field(default="", max_length=200)


class DevolucaoKitIn(BaseModel):
    produto_id: int
    quantidade: int = Field(gt=0)
    unidade_id: int
    lote_id: Optional[int] = None
    motivo: str = Field(default="", max_length=200)


# ---------------- Ajuste / alertas ----------------


class AjusteEstoqueIn(BaseModel):
    produto_id: int
    unidade_id: int
    lote_id: Optional[int] = None
    quantidade: int = Field(gt=0)  # positiva = entrada, negativa = saída (sinal aplicado pelo tipo)
    tipo: str  # ajuste_positivo ou ajuste_negativo
    motivo: str = Field(min_length=3, max_length=200)
    observacoes: str = Field(default="")


class AlertaEstoqueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo: str
    produto_id: Optional[int]
    lote_id: Optional[int]
    unidade_id: int
    resolvido: bool
    criado_em: datetime


# ---------------- Relatórios ----------------


class IndicadorEstoqueOut(BaseModel):
    valor_total_estoque_centavos: int
    produtos_ativos: int
    produtos_abaixo_minimo: int
    produtos_proximos_vencimento: int
    produtos_vencidos: int
    compras_periodo_centavos: int
    consumo_periodo_centavos: int
    perdas_periodo_centavos: int
    transferencias_pendentes: int
    requisicoes_aprovacao: int
    pedidos_parcialmente_recebidos: int


class RelatorioEstoqueOut(BaseModel):
    indicadores: IndicadorEstoqueOut
    por_unidade: list[dict]
    por_categoria: list[dict]
    por_produto: list[dict]
    evolução_mensal: list[dict]
