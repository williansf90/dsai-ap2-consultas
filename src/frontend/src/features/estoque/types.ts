/** Tipos compartilhados do módulo de estoque, sincronizados com os schemas do backend. */

export type Perfil = "admin" | "recepcao" | "profissional" | "paciente";

export type StatusLote = "ativo" | "vencido" | "bloqueado" | "quarentena";
export type StatusRequisicao =
  | "rascunho"
  | "enviado"
  | "aprovacao"
  | "aprovada"
  | "rejeitada"
  | "convertida_pedido"
  | "cancelada";
export type StatusPedido = "rascunho" | "aprovado" | "enviado" | "parcialmente_recebido" | "recebido" | "cancelado";
export type StatusTransferencia =
  | "solicitada"
  | "aprovada"
  | "separada"
  | "em_transito"
  | "recebida"
  | "cancelada"
  | "divergencia";
export type StatusInventario = "aberto" | "aprovado" | "fechado";
export type Prioridade = "baixa" | "media" | "alta";
export type StatusItemRecebimento = "aceito" | "rejeitado";
export type TipoMovimentacao =
  | "entrada_compra"
  | "entrada_devolucao"
  | "saida_consumo"
  | "saida_perda"
  | "ajuste_positivo"
  | "ajuste_negativo"
  | "transferencia_saida"
  | "transferencia_entrada"
  | "reserva"
  | "liberacao_reserva"
  | "devolucao_fornecedor"
  | "bloqueio"
  | "desbloqueio";

// ---------------- Categorias ----------------

export interface CategoriaEstoqueIn {
  nome: string;
  categoria_pai_id?: number | null;
}

export interface CategoriaEstoqueOut {
  id: number;
  nome: string;
  nome_busca: string;
  categoria_pai_id: number | null;
  ativo: boolean;
  criado_em: string;
}

// ---------------- Produtos ----------------

export interface ProdutoEstoqueIn {
  codigo_interno: string;
  codigo_barras?: string | null;
  nome: string;
  descricao?: string;
  categoria_id?: number | null;
  fabricante?: string;
  marca?: string;
  unidade_medida: string;
  unidade_compra: string;
  fator_conversao?: number;
  estoque_minimo?: number;
  estoque_maximo?: number;
  ponto_reposicao?: number;
  controle_lote?: boolean;
  controle_validade?: boolean;
  armazenamento_especial?: boolean;
  observacoes?: string;
}

export interface ProdutoEstoqueEdicao {
  codigo_interno?: string | null;
  codigo_barras?: string | null;
  nome?: string | null;
  descricao?: string | null;
  categoria_id?: number | null;
  fabricante?: string | null;
  marca?: string | null;
  unidade_medida?: string | null;
  unidade_compra?: string | null;
  fator_conversao?: number;
  estoque_minimo?: number;
  estoque_maximo?: number;
  ponto_reposicao?: number;
  controle_lote?: boolean;
  controle_validade?: boolean;
  armazenamento_especial?: boolean;
  observacoes?: string | null;
}

export interface ProdutoEstoqueOut {
  id: number;
  codigo_interno: string;
  codigo_barras: string | null;
  nome: string;
  descricao: string;
  categoria_id: number | null;
  categoria_nome: string | null;
  fabricante: string;
  marca: string;
  unidade_medida: string;
  unidade_compra: string;
  fator_conversao: number;
  ativo: boolean;
  estoque_minimo: number;
  estoque_maximo: number;
  ponto_reposicao: number;
  controle_lote: boolean;
  controle_validade: boolean;
  armazenamento_especial: boolean;
  observacoes: string;
  criado_em: string;
}

// ---------------- Locais de armazenamento ----------------

export interface LocalArmazenamentoIn {
  unidade_id: number;
  nome: string;
  descricao?: string;
}

export interface LocalArmazenamentoOut {
  id: number;
  unidade_id: number;
  nome: string;
  descricao: string;
  ativo: boolean;
}

// ---------------- Fornecedores ----------------

export interface FornecedorEstoqueIn {
  razao_social: string;
  nome_fantasia?: string;
  cnpj?: string | null;
  inscricao_estadual?: string | null;
  contato?: string;
  telefone?: string;
  email?: string;
  endereco?: string;
  situacao_cadastral?: string;
  observacoes?: string;
  prazo_medio_entrega_dias?: number;
  condicoes_comerciais?: string;
}

export interface FornecedorEstoqueEdicao {
  razao_social?: string | null;
  nome_fantasia?: string | null;
  cnpj?: string | null;
  inscricao_estadual?: string | null;
  contato?: string | null;
  telefone?: string | null;
  email?: string | null;
  endereco?: string | null;
  situacao_cadastral?: string | null;
  observacoes?: string | null;
  prazo_medio_entrega_dias?: number;
  condicoes_comerciais?: string | null;
}

export interface FornecedorEstoqueOut {
  id: number;
  razao_social: string;
  nome_fantasia: string;
  cnpj: string | null;
  inscricao_estadual: string | null;
  contato: string;
  telefone: string;
  email: string;
  endereco: string;
  situacao_cadastral: string;
  observacoes: string;
  prazo_medio_entrega_dias: number;
  condicoes_comerciais: string;
  ativo: boolean;
  criado_em: string;
}

// ---------------- Saldos ----------------

export interface SaldoProdutoOut {
  produto_id: number;
  produto_nome: string;
  codigo_interno: string;
  unidade_id: number;
  unidade_nome: string;
  saldo_disponivel: number;
  saldo_reservado: number;
  saldo_em_transito: number;
  estoque_minimo: number;
  ponto_reposicao: number;
}

export interface SaldoLoteOut {
  lote_id: number;
  numero_lote: string;
  data_validade: string | null;
  unidade_id: number;
  local_id: number | null;
  quantidade: number;
  status: string;
}

// ---------------- Lotes ----------------

export interface LoteEstoqueOut {
  id: number;
  produto_id: number;
  produto_nome: string;
  fornecedor_id: number | null;
  fornecedor_nome: string | null;
  numero_lote: string;
  data_fabricacao: string | null;
  data_validade: string | null;
  quantidade_recebida: number;
  quantidade_atual: number;
  unidade_id: number;
  local_id: number | null;
  documento_origem: string;
  responsavel_recebimento_id: number | null;
  status: string;
  criado_em: string;
}

// ---------------- Movimentações ----------------

export interface MovimentacaoEstoqueOut {
  id: number;
  produto_id: number;
  produto_nome: string;
  lote_id: number | null;
  numero_lote: string | null;
  unidade_id: number;
  local_id: number | null;
  tipo: string;
  quantidade: number;
  custo_unitario_centavos: number | null;
  custo_total_centavos: number | null;
  documento_referencia: string;
  motivo: string;
  observacoes: string;
  operacao_origem: string;
  chave_idempotencia: string | null;
  usuario_id: number | null;
  criado_em: string;
}

// ---------------- Requisições ----------------

export interface RequisicaoItemIn {
  produto_id: number;
  quantidade: number;
  observacoes?: string;
}

export interface RequisicaoCompraIn {
  unidade_id: number;
  justificativa: string;
  prioridade?: string;
  itens: RequisicaoItemIn[];
}

export interface RequisicaoItemOut {
  id: number;
  requisicao_id: number;
  produto_id: number;
  produto_nome: string;
  quantidade: number;
  observacoes: string;
}

export interface RequisicaoCompraOut {
  id: number;
  unidade_id: number;
  unidade_nome: string;
  responsavel_id: number;
  responsavel_nome: string;
  justificativa: string;
  prioridade: string;
  status: string;
  criado_em: string;
  atualizado_em: string;
  itens: RequisicaoItemOut[];
}

// ---------------- Pedidos de compra ----------------

export interface PedidoItemIn {
  produto_id: number;
  quantidade_pedida: number;
  preco_unitario_centavos: number;
  desconto_centavos?: number;
}

export interface PedidoCompraIn {
  fornecedor_id: number;
  unidade_destino_id: number;
  desconto_centavos?: number;
  frete_centavos?: number;
  condicoes_pagamento?: string;
  prazo_previsto?: string | null;
  itens: PedidoItemIn[];
}

export interface PedidoItemOut {
  id: number;
  pedido_id: number;
  produto_id: number;
  produto_nome: string;
  quantidade_pedida: number;
  quantidade_recebida: number;
  preco_unitario_centavos: number;
  desconto_centavos: number;
}

export interface PedidoCompraOut {
  id: number;
  fornecedor_id: number;
  fornecedor_nome: string;
  unidade_destino_id: number;
  unidade_destino_nome: string;
  responsavel_id: number;
  responsavel_nome: string;
  desconto_centavos: number;
  frete_centavos: number;
  condicoes_pagamento: string;
  prazo_previsto: string | null;
  status: string;
  subtotal_centavos: number;
  total_centavos: number;
  criado_em: string;
  atualizado_em: string;
  itens: PedidoItemOut[];
}

// ---------------- Recebimentos ----------------

export interface RecebimentoItemIn {
  pedido_item_id: number;
  quantidade_recebida: number;
  lote_id?: number | null;
  numero_lote: string;
  data_validade?: string | null;
  custo_unitario_centavos: number;
  status?: string;
}

export interface RecebimentoCompraIn {
  pedido_id: number;
  documento_fiscal_referencia?: string;
  observacoes?: string;
  itens: RecebimentoItemIn[];
}

export interface RecebimentoItemOut {
  id: number;
  recebimento_id: number;
  pedido_item_id: number;
  produto_id: number;
  produto_nome: string;
  quantidade_recebida: number;
  lote_id: number | null;
  numero_lote: string;
  data_validade: string | null;
  custo_unitario_centavos: number;
  status: string;
}

export interface RecebimentoCompraOut {
  id: number;
  pedido_id: number;
  pedido_numero: number;
  responsavel_id: number;
  responsavel_nome: string;
  documento_fiscal_referencia: string;
  observacoes: string;
  criado_em: string;
  itens: RecebimentoItemOut[];
}

// ---------------- Transferências ----------------

export interface TransferenciaItemIn {
  produto_id: number;
  lote_id?: number | null;
  numero_lote: string;
  data_validade?: string | null;
  quantidade: number;
}

export interface TransferenciaEstoqueIn {
  unidade_origem_id: number;
  unidade_destino_id: number;
  itens: TransferenciaItemIn[];
}

export interface TransferenciaItemOut {
  id: number;
  transferencia_id: number;
  produto_id: number;
  produto_nome: string;
  lote_id: number | null;
  numero_lote: string;
  data_validade: string | null;
  quantidade: number;
  quantidade_confirmada: number | null;
}

export interface TransferenciaEstoqueOut {
  id: number;
  unidade_origem_id: number;
  unidade_origem_nome: string;
  unidade_destino_id: number;
  unidade_destino_nome: string;
  solicitante_id: number;
  solicitante_nome: string;
  aprovador_id: number | null;
  aprovador_nome: string | null;
  status: string;
  criado_em: string;
  atualizado_em: string;
  itens: TransferenciaItemOut[];
}

// ---------------- Inventário ----------------

export interface InventarioFisicoIn {
  unidade_id: number;
  observacoes?: string;
}

export interface InventarioItemIn {
  produto_id: number;
  lote_id?: number | null;
  quantidade_contada: number;
}

export interface InventarioItemOut {
  id: number;
  inventario_id: number;
  produto_id: number;
  produto_nome: string;
  lote_id: number | null;
  quantidade_contada: number;
  quantidade_sistema: number;
  divergencia: number;
  aprovado: boolean;
}

export interface InventarioFisicoOut {
  id: number;
  unidade_id: number;
  unidade_nome: string;
  responsavel_id: number;
  responsavel_nome: string;
  status: string;
  data_inicio: string;
  data_fechamento: string | null;
  observacoes: string;
  itens: InventarioItemOut[];
}

// ---------------- Kits ----------------

export interface KitItemIn {
  produto_id: number;
  quantidade: number;
  unidade_medida?: string;
}

export interface KitEstoqueIn {
  nome: string;
  descricao?: string;
  tipo_consulta_id?: number | null;
  procedimento?: string;
  unidade_id?: number | null;
  itens: KitItemIn[];
}

export interface KitItemOut {
  id: number;
  kit_id: number;
  produto_id: number;
  produto_nome: string;
  quantidade: number;
  unidade_medida: string;
}

export interface KitEstoqueOut {
  id: number;
  nome: string;
  descricao: string;
  tipo_consulta_id: number | null;
  procedimento: string;
  unidade_id: number | null;
  ativo: boolean;
  criado_em: string;
  itens: KitItemOut[];
}

// ---------------- Consumo clínico ----------------

export interface ReservaKitIn {
  kit_id: number;
  unidade_id: number;
  atendimento_id?: number | null;
  profissional_id?: number | null;
}

export interface ConsumoConfirmarIn {
  produto_id: number;
  quantidade: number;
  unidade_id: number;
  lote_id?: number | null;
  atendimento_id?: number | null;
  motivo?: string;
}

export interface DevolucaoKitIn {
  produto_id: number;
  quantidade: number;
  unidade_id: number;
  lote_id?: number | null;
  motivo?: string;
}

// ---------------- Ajuste ----------------

export interface AjusteEstoqueIn {
  produto_id: number;
  unidade_id: number;
  lote_id?: number | null;
  quantidade: number;
  tipo: "ajuste_positivo" | "ajuste_negativo";
  motivo: string;
  observacoes?: string;
}

// ---------------- Alertas ----------------

export interface AlertaEstoqueOut {
  id: number;
  tipo: string;
  produto_id: number | null;
  lote_id: number | null;
  unidade_id: number;
  resolvido: boolean;
  criado_em: string;
}

// ---------------- Indicadores / relatório ----------------

export interface IndicadorEstoqueOut {
  valor_total_estoque_centavos: number;
  produtos_ativos: number;
  produtos_abaixo_minimo: number;
  produtos_proximos_vencimento: number;
  produtos_vencidos: number;
  compras_periodo_centavos: number;
  consumo_periodo_centavos: number;
  perdas_periodo_centavos: number;
  transferencias_pendentes: number;
  requisicoes_aprovacao: number;
  pedidos_parcialmente_recebidos: number;
}

export interface RelatorioEstoqueOut {
  indicadores: IndicadorEstoqueOut;
  por_unidade: Array<Record<string, unknown>>;
  por_categoria: Array<Record<string, unknown>>;
  por_produto: Array<Record<string, unknown>>;
  evolucao_mensal: Array<Record<string, unknown>>;
}

// Paginação (forma padrão da API)
export interface Pagina<T> {
  itens: T[];
  total: number;
  pagina: number;
  paginas: number;
}

// ---------------- Unidade (para selects) ----------------

export interface UnidadeSimples {
  id: number;
  nome: string;
}
