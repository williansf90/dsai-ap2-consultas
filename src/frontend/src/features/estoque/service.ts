/** Serviço de API do módulo de estoque. Todas as chamadas usam o cliente `api()` do shared, que já adiciona o token Bearer e lida com 401/renovação. */

import { api } from "@/shared/api";
import type {
  AjusteEstoqueIn,
  CategoriaEstoqueIn,
  CategoriaEstoqueOut,
  ConsumoConfirmarIn,
  DevolucaoKitIn,
  FornecedorEstoqueEdicao,
  FornecedorEstoqueIn,
  FornecedorEstoqueOut,
  IndicadorEstoqueOut,
  InventarioFisicoIn,
  InventarioFisicoOut,
  KitEstoqueIn,
  KitEstoqueOut,
  LoteEstoqueOut,
  LocalArmazenamentoIn,
  LocalArmazenamentoOut,
  MovimentacaoEstoqueOut,
  Pagina,
  PedidoCompraIn,
  PedidoCompraOut,
  ProdutoEstoqueEdicao,
  ProdutoEstoqueIn,
  ProdutoEstoqueOut,
  RecebimentoCompraIn,
  RecebimentoCompraOut,
  RequisicaoCompraIn,
  RequisicaoCompraOut,
  ReservaKitIn,
  SaldoLoteOut,
  SaldoProdutoOut,
  TransferenciaEstoqueIn,
  TransferenciaEstoqueOut,
} from "./types";

type FiltroLista = { q?: string; ordem?: string; pagina?: number; por_pagina?: number };

// ---------------- Categorias ----------------

export function listarCategorias(filtro?: FiltroLista) {
  const params = new URLSearchParams();
  if (filtro?.q) params.set("q", filtro.q);
  if (filtro?.ordem) params.set("ordem", filtro.ordem);
  if (filtro?.pagina) params.set("pagina", String(filtro.pagina));
  return api<Pagina<CategoriaEstoqueOut>>(`/estoque/categorias?${params.toString()}`);
}

export function criarCategoria(dados: CategoriaEstoqueIn) {
  return api<CategoriaEstoqueOut>("/estoque/categorias", { method: "POST", body: JSON.stringify(dados) });
}

export function editarCategoria(id: number, dados: CategoriaEstoqueIn) {
  return api<CategoriaEstoqueOut>(`/estoque/categorias/${id}`, { method: "PATCH", body: JSON.stringify(dados) });
}

// ---------------- Produtos ----------------

export function listarProdutos(filtro?: FiltroLista) {
  const params = new URLSearchParams();
  if (filtro?.q) params.set("q", filtro.q);
  if (filtro?.ordem) params.set("ordem", filtro.ordem);
  if (filtro?.pagina) params.set("pagina", String(filtro.pagina));
  return api<Pagina<ProdutoEstoqueOut>>(`/estoque/produtos?${params.toString()}`);
}

export function criarProduto(dados: ProdutoEstoqueIn) {
  return api<ProdutoEstoqueOut>("/estoque/produtos", { method: "POST", body: JSON.stringify(dados) });
}

export function obterProduto(id: number) {
  return api<ProdutoEstoqueOut>(`/estoque/produtos/${id}`);
}

export function editarProduto(id: number, dados: ProdutoEstoqueEdicao) {
  return api<ProdutoEstoqueOut>(`/estoque/produtos/${id}`, { method: "PATCH", body: JSON.stringify(dados) });
}

export function desativarProduto(id: number) {
  return api<ProdutoEstoqueOut>(`/estoque/produtos/${id}/desativar`, { method: "POST" });
}

// ---------------- Fornecedores ----------------

export function listarFornecedores(filtro?: FiltroLista) {
  const params = new URLSearchParams();
  if (filtro?.q) params.set("q", filtro.q);
  if (filtro?.ordem) params.set("ordem", filtro.ordem);
  if (filtro?.pagina) params.set("pagina", String(filtro.pagina));
  return api<Pagina<FornecedorEstoqueOut>>(`/estoque/fornecedores?${params.toString()}`);
}

export function criarFornecedor(dados: FornecedorEstoqueIn) {
  return api<FornecedorEstoqueOut>("/estoque/fornecedores", { method: "POST", body: JSON.stringify(dados) });
}

export function editarFornecedor(id: number, dados: FornecedorEstoqueEdicao) {
  return api<FornecedorEstoqueOut>(`/estoque/fornecedores/${id}`, { method: "PATCH", body: JSON.stringify(dados) });
}

// ---------------- Locais ----------------

export function listarLocais(unidadeId: number) {
  return api<LocalArmazenamentoOut[]>(`/estoque/unidades/${unidadeId}/locais`);
}

export function criarLocal(dados: LocalArmazenamentoIn) {
  return api<LocalArmazenamentoOut>("/estoque/locais", { method: "POST", body: JSON.stringify(dados) });
}

// ---------------- Saldos ----------------

export function listarSaldosProduto(filtro?: {
  unidade_id?: number;
  produto_id?: number;
  abaixo_minimo?: boolean;
}) {
  const params = new URLSearchParams();
  if (filtro?.unidade_id !== undefined) params.set("unidade_id", String(filtro.unidade_id));
  if (filtro?.produto_id !== undefined) params.set("produto_id", String(filtro.produto_id));
  if (filtro?.abaixo_minimo) params.set("abaixo_minimo", "true");
  return api<SaldoProdutoOut[]>(`/estoque/saldos/produto?${params.toString()}`);
}

export function listarSaldosLote(filtro?: { lote_id?: number; unidade_id?: number }) {
  const params = new URLSearchParams();
  if (filtro?.lote_id !== undefined) params.set("lote_id", String(filtro.lote_id));
  if (filtro?.unidade_id !== undefined) params.set("unidade_id", String(filtro.unidade_id));
  return api<SaldoLoteOut[]>(`/estoque/saldos/lote?${params.toString()}`);
}

// ---------------- Lotes ----------------

export function listarLotes(filtro?: {
  produto_id?: number;
  unidade_id?: number;
  apenas_ativos?: boolean;
}) {
  const params = new URLSearchParams();
  if (filtro?.produto_id !== undefined) params.set("produto_id", String(filtro.produto_id));
  if (filtro?.unidade_id !== undefined) params.set("unidade_id", String(filtro.unidade_id));
  if (filtro?.apenas_ativos) params.set("apenas_ativos", "true");
  return api<Pagina<LoteEstoqueOut>>(`/estoque/lotes?${params.toString()}`);
}

export function obterLote(id: number) {
  return api<LoteEstoqueOut>(`/estoque/lotes/${id}`);
}

export function bloquearLote(id: number) {
  return api<LoteEstoqueOut>(`/estoque/lotes/${id}/bloquear`, { method: "POST" });
}

export function desbloquearLote(id: number) {
  return api<LoteEstoqueOut>(`/estoque/lotes/${id}/desbloquear`, { method: "POST" });
}

export function quarentenaLote(id: number) {
  return api<LoteEstoqueOut>(`/estoque/lotes/${id}/quarentena`, { method: "POST" });
}

// ---------------- Movimentações ----------------

export function listarMovimentacoes(filtro?: {
  produto_id?: number;
  lote_id?: number;
  unidade_id?: number;
  tipo?: string;
  data_inicio?: string;
  data_fim?: string;
}) {
  const params = new URLSearchParams();
  if (filtro?.produto_id !== undefined) params.set("produto_id", String(filtro.produto_id));
  if (filtro?.lote_id !== undefined) params.set("lote_id", String(filtro.lote_id));
  if (filtro?.unidade_id !== undefined) params.set("unidade_id", String(filtro.unidade_id));
  if (filtro?.tipo) params.set("tipo", filtro.tipo);
  if (filtro?.data_inicio) params.set("data_inicio", filtro.data_inicio);
  if (filtro?.data_fim) params.set("data_fim", filtro.data_fim);
  return api<Pagina<MovimentacaoEstoqueOut>>(`/estoque/movimentacoes?${params.toString()}`);
}

export function registrarMovimentacao(dados: {
  produto_id: number;
  unidade_id: number;
  tipo: string;
  quantidade: number;
  lote_id?: number | null;
  local_id?: number | null;
  custo_unitario_centavos?: number | null;
  custo_total_centavos?: number | null;
  documento_referencia?: string;
  motivo?: string;
  observacoes?: string;
}) {
  return api<MovimentacaoEstoqueOut>("/estoque/movimentacoes", { method: "POST", body: JSON.stringify(dados) });
}

export function consumoFefo(dados: {
  produto_id: number;
  unidade_id: number;
  quantidade: number;
  local_id?: number | null;
  documento_referencia?: string;
  motivo?: string;
}) {
  return api<MovimentacaoEstoqueOut[]>("/estoque/consumo", { method: "POST", body: JSON.stringify(dados) });
}

export function reservarEstoque(dados: {
  produto_id: number;
  unidade_id: number;
  quantidade: number;
  lote_id?: number | null;
  local_id?: number | null;
  motivo?: string;
}) {
  return api<MovimentacaoEstoqueOut>("/estoque/reservar", { method: "POST", body: JSON.stringify(dados) });
}

export function liberarReserva(dados: {
  produto_id: number;
  unidade_id: number;
  quantidade: number;
  lote_id?: number | null;
  local_id?: number | null;
  motivo?: string;
}) {
  return api<MovimentacaoEstoqueOut>("/estoque/liberar-reserva", { method: "POST", body: JSON.stringify(dados) });
}

export function ajusteEstoque(dados: AjusteEstoqueIn) {
  return api<MovimentacaoEstoqueOut>("/estoque/ajuste", { method: "POST", body: JSON.stringify(dados) });
}

// ---------------- Requisições ----------------

export function listarRequisicoes(filtro?: { unidade_id?: number; status?: string }) {
  const params = new URLSearchParams();
  if (filtro?.unidade_id !== undefined) params.set("unidade_id", String(filtro.unidade_id));
  if (filtro?.status) params.set("status", filtro.status);
  return api<Pagina<RequisicaoCompraOut>>(`/estoque/requisicoes?${params.toString()}`);
}

export function criarRequisicao(dados: RequisicaoCompraIn) {
  return api<RequisicaoCompraOut>("/estoque/requisicoes", { method: "POST", body: JSON.stringify(dados) });
}

export function aprovarRequisicao(id: number) {
  return api<RequisicaoCompraOut>(`/estoque/requisicoes/${id}/aprovar`, { method: "POST" });
}

export function rejeitarRequisicao(id: number) {
  return api<RequisicaoCompraOut>(`/estoque/requisicoes/${id}/rejeitar`, { method: "POST" });
}

// ---------------- Pedidos ----------------

export function listarPedidos(filtro?: { unidade_id?: number; status?: string }) {
  const params = new URLSearchParams();
  if (filtro?.unidade_id !== undefined) params.set("unidade_id", String(filtro.unidade_id));
  if (filtro?.status) params.set("status", filtro.status);
  return api<Pagina<PedidoCompraOut>>(`/estoque/pedidos?${params.toString()}`);
}

export function criarPedido(dados: PedidoCompraIn) {
  return api<PedidoCompraOut>("/estoque/pedidos", { method: "POST", body: JSON.stringify(dados) });
}

// ---------------- Recebimentos ----------------

export function receberCompra(dados: RecebimentoCompraIn) {
  return api<RecebimentoCompraOut>("/estoque/recebimentos", { method: "POST", body: JSON.stringify(dados) });
}

// ---------------- Kits ----------------

export function listarKits(filtro?: { unidade_id?: number; apenas_ativos?: boolean }) {
  const params = new URLSearchParams();
  if (filtro?.unidade_id !== undefined) params.set("unidade_id", String(filtro.unidade_id));
  if (filtro?.apenas_ativos) params.set("apenas_ativos", "true");
  return api<Pagina<KitEstoqueOut>>(`/estoque/kits?${params.toString()}`);
}

export function criarKit(dados: KitEstoqueIn) {
  return api<KitEstoqueOut>("/estoque/kits", { method: "POST", body: JSON.stringify(dados) });
}

// ---------------- Transferências ----------------

export function criarTransferencia(dados: TransferenciaEstoqueIn) {
  return api<TransferenciaEstoqueOut>("/estoque/transferencias", { method: "POST", body: JSON.stringify(dados) });
}

// ---------------- Inventário ----------------

export function abrirInventario(dados: InventarioFisicoIn) {
  return api<InventarioFisicoOut>("/estoque/inventarios", { method: "POST", body: JSON.stringify(dados) });
}

// ---------------- Consumo clínico ----------------

export function reservarKit(dados: ReservaKitIn) {
  return api(`/estoque/kits/${dados.kit_id}/reservar`, { method: "POST", body: JSON.stringify(dados) });
}

export function confirmarConsumo(dados: ConsumoConfirmarIn) {
  return api<MovimentacaoEstoqueOut[]>("/estoque/consumo/confirmar", { method: "POST", body: JSON.stringify(dados) });
}

export function devolverKit(dados: DevolucaoKitIn) {
  return api<MovimentacaoEstoqueOut[]>("/estoque/consumo/devolver", { method: "POST", body: JSON.stringify(dados) });
}

// ---------------- Relatórios ----------------

export function listarIndicadores(filtro?: { unidade_id?: number; data_inicio?: string; data_fim?: string }) {
  const params = new URLSearchParams();
  if (filtro?.unidade_id !== undefined) params.set("unidade_id", String(filtro.unidade_id));
  if (filtro?.data_inicio) params.set("data_inicio", filtro.data_inicio);
  if (filtro?.data_fim) params.set("data_fim", filtro.data_fim);
  return api<IndicadorEstoqueOut>(`/estoque/relatorios/indicadores?${params.toString()}`);
}
