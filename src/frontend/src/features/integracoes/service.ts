/** Serviço de API do módulo de integrações. Todas as chamadas usam o cliente `api()` do shared. */

import { api } from "@/shared/api";
import type {
  AcaoAutomacaoIn,
  AutomacaoCreate,
  AutomacaoDetalheOut,
  AutomacaoOut,
  AutomacaoUpdate,
  CondicaoAutomacaoIn,
  EntregaWebhookOut,
  EscopoOut,
  EventoSaidaFiltro,
  EventoSaidaOut,
  ExecucaoAutomacaoOut,
  IndicadorDashboard,
  Pagina,
  TokenAPICriadoOut,
  TokenAPICreate,
  TokenAPIOut,
  TokenAPIRevogarOut,
  TentativaEntregaOut,
  WebhookCreate,
  WebhookOut,
  WebhookUpdate,
} from "./tipos";

export type {
  AcaoAutomacaoIn,
  AutomacaoCreate,
  AutomacaoDetalheOut,
  AutomacaoOut,
  AutomacaoUpdate,
  CondicaoAutomacaoIn,
  EntregaWebhookOut,
  EscopoOut,
  EventoSaidaFiltro,
  EventoSaidaOut,
  ExecucaoAutomacaoOut,
  IndicadorDashboard,
  Pagina,
  TokenAPICriadoOut,
  TokenAPICreate,
  TokenAPIOut,
  TokenAPIRevogarOut,
  TentativaEntregaOut,
  WebhookCreate,
  WebhookOut,
  WebhookUpdate,
};

type FiltroLista = { q?: string; pagina?: number; por_pagina?: number };

// ---------------- Escopos ----------------

export function listarEscopos() {
  return api<EscopoOut[]>("/integracoes/escopos");
}

// ---------------- Tokens de API ----------------

export function listarTokens() {
  return api<TokenAPIOut[]>("/integracoes/tokens");
}

export function criarToken(dados: TokenAPICreate) {
  return api<TokenAPICriadoOut>("/integracoes/tokens", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function revogarToken(id: number) {
  return api<TokenAPIRevogarOut>(`/integracoes/tokens/${id}/revogar`, {
    method: "POST",
  });
}

// ---------------- Webhooks ----------------

export function listarWebhooks(filtro?: { apenas_ativos?: boolean }) {
  const params = new URLSearchParams();
  if (filtro?.apenas_ativos) params.set("apenas_ativos", "true");
  const qs = params.toString();
  return api<WebhookOut[]>(`/integracoes/webhooks${qs ? `?${qs}` : ""}`);
}

export function criarWebhook(dados: WebhookCreate) {
  return api<WebhookOut>("/integracoes/webhooks", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function editarWebhook(id: number, dados: WebhookUpdate) {
  return api<WebhookOut>(`/integracoes/webhooks/${id}`, {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
}

export function ativarWebhook(id: number) {
  return api<{ status: string }>(`/integracoes/webhooks/${id}/ativar`, {
    method: "POST",
  });
}

export function desativarWebhook(id: number) {
  return api<{ status: string }>(`/integracoes/webhooks/${id}/desativar`, {
    method: "POST",
  });
}

export function testarWebhook(id: number) {
  return api<{
    webhook_id: number;
    entrega_id: number;
    status: string;
    mensagem: string;
  }>(`/integracoes/webhooks/${id}/testar`, { method: "POST" });
}

export function listarEntregasWebhook(webhookId: number) {
  return api<EntregaWebhookOut[]>(`/integracoes/webhooks/${webhookId}/entregas`);
}

export function reenviarEntrega(webhookId: number, entregaId: number) {
  return api<{ status: string }>(
    `/integracoes/webhooks/${webhookId}/entregas/${entregaId}/reenviar`,
    { method: "POST" },
  );
}

// ---------------- Eventos de saída ----------------

export function listarEventos(
  filtro?: EventoSaidaFiltro & { pagina?: number; por_pagina?: number },
) {
  const params = new URLSearchParams();
  if (filtro?.nome_evento) params.set("nome_evento", filtro.nome_evento);
  if (filtro?.situacao) params.set("situacao", filtro.situacao);
  if (filtro?.unidade_id !== undefined) params.set("unidade_id", String(filtro.unidade_id));
  if (filtro?.data_inicio) params.set("data_inicio", filtro.data_inicio);
  if (filtro?.data_fim) params.set("data_fim", filtro.data_fim);
  if (filtro?.pagina) params.set("pagina", String(filtro.pagina));
  if (filtro?.por_pagina) params.set("por_pagina", String(filtro.por_pagina));
  return api<Pagina<EventoSaidaOut>>(`/integracoes/eventos?${params.toString()}`);
}

export function obterEvento(id: number) {
  return api<EventoSaidaOut>(`/integracoes/eventos/${id}`);
}

// ---------------- Automações ----------------

export function listarAutomacoes(filtro?: { apenas_ativas?: boolean }) {
  const params = new URLSearchParams();
  if (filtro?.apenas_ativas) params.set("apenas_ativas", "true");
  const qs = params.toString();
  return api<AutomacaoOut[]>(`/integracoes/automacoes${qs ? `?${qs}` : ""}`);
}

export function criarAutomacao(dados: AutomacaoCreate) {
  return api<AutomacaoDetalheOut>("/integracoes/automacoes", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function obterAutomacao(id: number) {
  return api<AutomacaoDetalheOut>(`/integracoes/automacoes/${id}`);
}

export function editarAutomacao(id: number, dados: AutomacaoUpdate) {
  return api<AutomacaoOut>(`/integracoes/automacoes/${id}`, {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
}

export function ativarAutomacao(id: number) {
  return api<{ status: string }>(`/integracoes/automacoes/${id}/ativar`, {
    method: "POST",
  });
}

export function desativarAutomacao(id: number) {
  return api<{ status: string }>(`/integracoes/automacoes/${id}/desativar`, {
    method: "POST",
  });
}

export function listarExecucoesAutomacao(
  automacaoId: number,
  filtro?: FiltroLista,
) {
  const params = new URLSearchParams();
  if (filtro?.pagina) params.set("pagina", String(filtro.pagina));
  if (filtro?.por_pagina) params.set("por_pagina", String(filtro.por_pagina));
  return api<Pagina<ExecucaoAutomacaoOut>>(
    `/integracoes/automacoes/${automacaoId}/execucoes?${params.toString()}`,
  );
}

export function testarAutomacao(id: number) {
  return api<{
    automacao_id: number;
    ativo: boolean;
    evento_disparador: string;
    condicoes: number;
    acoes: number;
    status: string;
    mensagem: string;
  }>(`/integracoes/automacoes/${id}/testar`, { method: "POST" });
}

// ---------------- Dashboard ----------------

export function listarIndicadores() {
  return api<IndicadorDashboard>("/integracoes/dashboard");
}
