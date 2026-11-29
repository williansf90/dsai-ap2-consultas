/** Camada de integração com a API de termos de consentimento.
 *
 * Reutiliza `api` e `apiDownload` de `@/shared/api`. Nenhum endpoint é inventado:
 * todos os camços correspondem aos contratos definidos em
 * `src/backend/app/termos_consentimento/{router,schemas}.py`.
 */
import { api, apiDownload } from "@/shared/api";
import type {
  AceiteIn,
  LeituraPublicaOut,
  PaginaSolicitacoes,
  PaginaTermos,
  SolicitacaoAceiteComTokenOut,
  SolicitacaoAceiteCreate,
  SolicitacaoAceiteList,
  SolicitacaoAceiteOut,
  TermoConsentimentoCreate,
  TermoConsentimentoList,
  TermoConsentimentoOut,
  TermoConsentimentoUpdate,
} from "./tipos";

function paginaQuery(params?: {
  status?: string;
  categoria?: string;
  ativo?: boolean;
  unidade_id?: number;
  pagina?: number;
  por_pagina?: number;
}): string {
  const search = new URLSearchParams();
  if (params?.status) search.set("status", params.status);
  if (params?.categoria) search.set("categoria", params.categoria);
  if (params?.ativo !== undefined) search.set("ativo", String(params.ativo));
  if (params?.unidade_id) search.set("unidade_id", String(params.unidade_id));
  if (params?.pagina) search.set("pagina", String(params.pagina));
  if (params?.por_pagina) search.set("por_pagina", String(params.por_pagina));
  const query = search.toString();
  return query ? `?${query}` : "";
}

// ---------- gestão de modelos ----------

export function listarTermos(params?: {
  categoria?: string;
  ativo?: boolean;
  unidade_id?: number;
  pagina?: number;
  por_pagina?: number;
}) {
  return api<PaginaTermos>(`/termos-consentimento${paginaQuery(params)}`);
}

export function obterTermo(termoId: number) {
  return api<TermoConsentimentoOut>(`/termos-consentimento/${termoId}`);
}

export function criarTermo(dados: TermoConsentimentoCreate) {
  return api<TermoConsentimentoOut>("/termos-consentimento", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function editarTermo(termoId: number, dados: TermoConsentimentoUpdate) {
  return api<TermoConsentimentoOut>(`/termos-consentimento/${termoId}`, {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
}

export function ativarTermo(termoId: number) {
  return api<TermoConsentimentoOut>(`/termos-consentimento/${termoId}/ativar`, {
    method: "POST",
  });
}

export function desativarTermo(termoId: number) {
  return api<TermoConsentimentoOut>(`/termos-consentimento/${termoId}/desativar`, {
    method: "POST",
  });
}

// ---------- disponibilização e solicitação ----------

export function disponibilizar(dados: SolicitacaoAceiteCreate) {
  return api<SolicitacaoAceiteComTokenOut>("/termos-consentimento/disponibilizar", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function minhasSolicitacoes(params?: {
  status?: string;
  pagina?: number;
  por_pagina?: number;
}) {
  return api<PaginaSolicitacoes>(`/termos-consentimento/minhas-solicitacoes${paginaQuery(params)}`);
}

export function termosProntuario(pacienteId: number | string, params?: {
  status?: string;
  pagina?: number;
  por_pagina?: number;
}) {
  return api<PaginaSolicitacoes>(`/prontuario/pacientes/${pacienteId}/termos${paginaQuery(params)}`);
}

// ---------- aceite / recusa via token público ----------

export function lerTermoPublico(token: string) {
  return api<LeituraPublicaOut>(`/termos-consentimento/aceitar/${token}`);
}

export function aceitarTermo(token: string, dados: AceiteIn) {
  return api<SolicitacaoAceiteOut>(`/termos-consentimento/aceitar/${token}`, {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function recusarTermo(token: string, dados: AceiteIn) {
  return api<SolicitacaoAceiteOut>(`/termos-consentimento/recusar/${token}`, {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

// ---------- PDF ----------

export async function baixarPdf(solicitacaoId: number) {
  return apiDownload(`/termos-consentimento/solicitacoes/${solicitacaoId}/pdf`);
}
