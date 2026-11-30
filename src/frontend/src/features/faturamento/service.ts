/** Serviço de API do módulo de faturamento. Todas as chamadas usam o cliente `api()` do shared,
 * que já adiciona o token Bearer e lida com 401/renovação. */

import { api } from "@/shared/api";
import type {
  AutorizacaoEdicao,
  AutorizacaoIn,
  AutorizacaoOut,
  CatalogoTUSSOut,
  GlosaEdicao,
  GlosaIn,
  GlosaOut,
  GuiaEdicao,
  GuiaIn,
  GuiaOut,
  ImportacaoHistoricoOut,
  ItemGuiaIn,
  LoteEdicao,
  LoteIn,
  LoteOut,
  Pagina,
  RecursoAnexoOut,
  RecursoEdicao,
  RecursoIn,
  RecursoOut,
  RecebimentoEdicao,
  RecebimentoIn,
  RecebimentoOut,
  TabelaHonorarioEdicao,
  TabelaHonorarioIn,
  TabelaHonorarioOut,
  UnidadeSimples,
} from "./tipos";

type FiltroLista = { q?: string; ordem?: string; pagina?: number };

function paramsDe(filtro?: FiltroLista, extras: Record<string, string> = {}) {
  const params = new URLSearchParams(extras);
  if (filtro?.q) params.set("q", filtro.q);
  if (filtro?.ordem) params.set("ordem", filtro.ordem);
  if (filtro?.pagina) params.set("pagina", String(filtro.pagina));
  return params.toString();
}

// ---------------- Tabelas de honorários ----------------

export function listarTabelasHonorario(filtro?: FiltroLista & {
  convenio_id?: number;
  plano_id?: number;
  ativo?: boolean;
}) {
  const params = new URLSearchParams(paramsDe(filtro));
  if (filtro?.convenio_id !== undefined) params.set("convenio_id", String(filtro.convenio_id));
  if (filtro?.plano_id !== undefined) params.set("plano_id", String(filtro.plano_id));
  if (filtro?.ativo !== undefined) params.set("ativo", String(filtro.ativo));
  return api<Pagina<TabelaHonorarioOut>>(`/faturamento/tabelas-honorario?${params}`);
}

export function criarTabelaHonorario(dados: TabelaHonorarioIn) {
  return api<TabelaHonorarioOut>("/faturamento/tabelas-honorario", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function editarTabelaHonorario(id: number, dados: TabelaHonorarioEdicao) {
  return api<TabelaHonorarioOut>(`/faturamento/tabelas-honorario/${id}`, {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
}

// ---------------- Catálogo TUSS (somente leitura) ----------------

export function listarCatalogoTUSS(filtro?: {
  codigo_tuss?: string;
  grupo?: string;
  subgrupo?: string;
  status?: string;
  versao_origem?: string;
  pagina?: number;
}) {
  const params = new URLSearchParams();
  if (filtro?.codigo_tuss) params.set("codigo_tuss", filtro.codigo_tuss);
  if (filtro?.grupo) params.set("grupo", filtro.grupo);
  if (filtro?.subgrupo) params.set("subgrupo", filtro.subgrupo);
  if (filtro?.status) params.set("status", filtro.status);
  if (filtro?.versao_origem) params.set("versao_origem", filtro.versao_origem);
  if (filtro?.pagina) params.set("pagina", String(filtro.pagina));
  return api<Pagina<CatalogoTUSSOut>>(`/faturamento/catalogo-tuss?${params}`);
}

// ---------------- Autorizações ----------------

export function listarAutorizacoes(filtro?: FiltroLista & {
  convenio_id?: number;
  status?: string;
  paciente_id?: number;
}) {
  const params = new URLSearchParams(paramsDe(filtro));
  if (filtro?.convenio_id !== undefined) params.set("convenio_id", String(filtro.convenio_id));
  if (filtro?.status) params.set("status", filtro.status);
  if (filtro?.paciente_id !== undefined) params.set("paciente_id", String(filtro.paciente_id));
  return api<Pagina<AutorizacaoOut>>(`/faturamento/autorizacoes?${params}`);
}

export function criarAutorizacao(dados: AutorizacaoIn) {
  return api<AutorizacaoOut>("/faturamento/autorizacoes", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function editarAutorizacao(id: number, dados: AutorizacaoEdicao) {
  return api<AutorizacaoOut>(`/faturamento/autorizacoes/${id}`, {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
}

export function cancelarAutorizacao(id: number) {
  return api<AutorizacaoOut>(`/faturamento/autorizacoes/${id}/cancelar`, { method: "POST" });
}

// ---------------- Guias ----------------

export function listarGuias(filtro?: FiltroLista & {
  convenio_id?: number;
  tipo_guia?: string;
  situacao?: string;
  paciente_id?: number;
}) {
  const params = new URLSearchParams(paramsDe(filtro));
  if (filtro?.convenio_id !== undefined) params.set("convenio_id", String(filtro.convenio_id));
  if (filtro?.tipo_guia) params.set("tipo_guia", filtro.tipo_guia);
  if (filtro?.situacao) params.set("situacao", filtro.situacao);
  if (filtro?.paciente_id !== undefined) params.set("paciente_id", String(filtro.paciente_id));
  return api<Pagina<GuiaOut>>(`/faturamento/guias?${params}`);
}

export function criarGuia(dados: GuiaIn) {
  return api<GuiaOut>("/faturamento/guias", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function editarGuia(id: number, dados: GuiaEdicao) {
  return api<GuiaOut>(`/faturamento/guias/${id}`, {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
}

export function cancelarGuia(id: number, motivo?: string) {
  const params = new URLSearchParams();
  if (motivo) params.set("motivo", motivo);
  return api<GuiaOut>(`/faturamento/guias/${id}/cancelar?${params}`, { method: "POST" });
}

// ---------------- Lotes ----------------

export function listarLotes(filtro?: FiltroLista & {
  convenio_id?: number;
  status?: string;
  competencia?: string;
}) {
  const params = new URLSearchParams(paramsDe(filtro));
  if (filtro?.convenio_id !== undefined) params.set("convenio_id", String(filtro.convenio_id));
  if (filtro?.status) params.set("status", filtro.status);
  if (filtro?.competencia) params.set("competencia", filtro.competencia);
  return api<Pagina<LoteOut>>(`/faturamento/lotes?${params}`);
}

export function criarLote(dados: LoteIn) {
  return api<LoteOut>("/faturamento/lotes", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function editarLote(id: number, dados: LoteEdicao) {
  return api<LoteOut>(`/faturamento/lotes/${id}`, {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
}

export function fecharLote(id: number) {
  return api<LoteOut>(`/faturamento/lotes/${id}/fechar`, { method: "POST" });
}

export function reabrirLote(id: number) {
  return api<LoteOut>(`/faturamento/lotes/${id}/reabrir`, { method: "POST" });
}

export function associarGuiaAoLote(loteId: number, guiaId: number) {
  return api<{ id: number; lote_id: number; guia_id: number }>(
    `/faturamento/lotes/${loteId}/guias/${guiaId}`,
    { method: "POST" },
  );
}

// ---------------- Glosas ----------------

export function listarGlosas(filtro?: FiltroLista & {
  guia_id?: number;
  lote_id?: number;
  status?: string;
}) {
  const params = new URLSearchParams(paramsDe(filtro));
  if (filtro?.guia_id !== undefined) params.set("guia_id", String(filtro.guia_id));
  if (filtro?.lote_id !== undefined) params.set("lote_id", String(filtro.lote_id));
  if (filtro?.status) params.set("status", filtro.status);
  return api<Pagina<GlosaOut>>(`/faturamento/glosas?${params}`);
}

export function criarGlosa(dados: GlosaIn) {
  return api<GlosaOut>("/faturamento/glosas", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function editarGlosa(id: number, dados: GlosaEdicao) {
  return api<GlosaOut>(`/faturamento/glosas/${id}`, {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
}

// ---------------- Recursos ----------------

export function listarRecursos(filtro?: FiltroLista & {
  glosa_id?: number;
  guia_id?: number;
  status?: string;
}) {
  const params = new URLSearchParams(paramsDe(filtro));
  if (filtro?.glosa_id !== undefined) params.set("glosa_id", String(filtro.glosa_id));
  if (filtro?.guia_id !== undefined) params.set("guia_id", String(filtro.guia_id));
  if (filtro?.status) params.set("status", filtro.status);
  return api<Pagina<RecursoOut>>(`/faturamento/recursos?${params}`);
}

export function criarRecurso(dados: RecursoIn) {
  return api<RecursoOut>("/faturamento/recursos", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function editarRecurso(id: number, dados: RecursoEdicao) {
  return api<RecursoOut>(`/faturamento/recursos/${id}`, {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
}

// ---------------- Recebimentos ----------------

export function listarRecebimentos(filtro?: FiltroLista & {
  lote_id?: number;
  status?: string;
}) {
  const params = new URLSearchParams(paramsDe(filtro));
  if (filtro?.lote_id !== undefined) params.set("lote_id", String(filtro.lote_id));
  if (filtro?.status) params.set("status", filtro.status);
  return api<Pagina<RecebimentoOut>>(`/faturamento/recebimentos?${params}`);
}

export function criarRecebimento(dados: RecebimentoIn) {
  return api<RecebimentoOut>("/faturamento/recebimentos", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function editarRecebimento(id: number, dados: RecebimentoEdicao) {
  return api<RecebimentoOut>(`/faturamento/recebimentos/${id}`, {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
}

// ---------------- Importações ----------------

export function registrarImportacao(dados: {
  tipo_arquivo: string;
  nome_arquivo: string;
  unidade_id?: number | null;
  hash_arquivo?: string | null;
  versao_layout?: string | null;
  protocolo?: string | null;
  status?: string;
  registros_processados?: number;
  registros_rejeitados?: number;
  erros?: string | null;
}) {
  return api<ImportacaoHistoricoOut>("/faturamento/importacoes", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

// ---------------- Referências (selects) ----------------

export function listarUnidades() {
  return api<UnidadeSimples[]>("/unidades?pagina=1&ordem=nome");
}
