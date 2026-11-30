/** Tipos compartilhados do módulo de integrações, sincronizados com os schemas do backend. */

export type SituacaoEvento = "pendente" | "processado" | "falho";
export type SituacaoEntrega =
  | "pendente"
  | "em_processamento"
  | "entregue"
  | "falhou"
  | "aguardando_nova_tentativa"
  | "suspenso"
  | "cancelado";
export type SituacaoExecucao = "em_processamento" | "concluida" | "falhou";
export type SituacaoTarefa = "pendente" | "em_processamento" | "concluida" | "falhou";

// ---------------- Escopos ----------------

export interface EscopoOut {
  codigo: string;
  descricao: string;
  recurso: string;
  acao: string;
}

// ---------------- Tokens de API ----------------

export interface TokenAPICreate {
  nome: string;
  finalidade: string;
  escopos: string[];
  expira_em: string | null;
  unidade_id: number | null;
}

export interface TokenAPIOut {
  id: number;
  nome: string;
  finalidade: string;
  escopos: string[];
  expira_em: string | null;
  revogado_em: string | null;
  ultimo_uso_em: string | null;
  ativo: boolean;
  unidade_id: number | null;
  criado_em: string;
}

export interface TokenAPICriadoOut extends TokenAPIOut {
  token: string;
}

export interface TokenAPIRevogarOut {
  id: number;
  revogado_em: string;
}

// ---------------- Webhooks ----------------

export interface WebhookCreate {
  nome: string;
  descricao: string | null;
  url: string;
  eventos: string[];
  unidade_id: number | null;
}

export interface WebhookUpdate {
  nome?: string | null;
  descricao?: string | null;
  url?: string | null;
  eventos?: string[] | null;
  ativo?: boolean | null;
}

export interface WebhookOut {
  id: number;
  nome: string;
  descricao: string | null;
  url: string;
  eventos: string[];
  ativo: boolean;
  unidade_id: number | null;
  ultimo_envio_em: string | null;
  criado_em: string;
  atualizado_em: string;
}

// ---------------- Eventos de saída ----------------

export interface EventoSaidaOut {
  id: number;
  nome_evento: string;
  versao_contrato: string;
  ocorrido_em: string;
  unidade_id: number | null;
  entidade_origem_id: number | null;
  tipo_entidade_origem: string | null;
  correlacao_id: string | null;
  causalidade_id: string | null;
  chave_idempotencia: string | null;
  dados: Record<string, unknown>;
  metadados: Record<string, unknown>;
  situacao: string;
  processado_em: string | null;
  tentativas: number;
  erro_tecnico: string | null;
  criado_em: string;
}

export interface EventoSaidaFiltro {
  nome_evento?: string | null;
  situacao?: string | null;
  unidade_id?: number | null;
  data_inicio?: string | null;
  data_fim?: string | null;
}

// ---------------- Entregas de webhook ----------------

export interface EntregaWebhookOut {
  id: number;
  webhook_id: number;
  evento_saida_id: number;
  status_http: number | null;
  resposta_resumo: string | null;
  duracao_ms: number | null;
  quantidade_tentativas: number;
  proxima_tentativa_em: string | null;
  erro_tecnico: string | null;
  situacao: string;
  criado_em: string;
  atualizado_em: string;
}

export interface TentativaEntregaOut {
  id: number;
  entrega_id: number;
  status_http: number | null;
  duracao_ms: number | null;
  erro_tecnico: string | null;
  criado_em: string;
}

// ---------------- Automações ----------------

export interface CondicaoAutomacaoIn {
  campo: string;
  operador: string;
  valor: unknown;
}

export interface AcaoAutomacaoIn {
  tipo: string;
  parametros: Record<string, unknown>;
}

export interface AutomacaoCreate {
  nome: string;
  descricao: string | null;
  evento_disparador: string;
  unidade_id: number | null;
  condicoes: CondicaoAutomacaoIn[];
  acoes: AcaoAutomacaoIn[];
}

export interface AutomacaoUpdate {
  nome?: string | null;
  descricao?: string | null;
  evento_disparador?: string | null;
  ativo?: boolean | null;
  condicoes?: CondicaoAutomacaoIn[] | null;
  acoes?: AcaoAutomacaoIn[] | null;
}

export interface AutomacaoOut {
  id: number;
  nome: string;
  descricao: string | null;
  evento_disparador: string;
  ativo: boolean;
  unidade_id: number | null;
  criado_em: string;
  atualizado_em: string;
}

export interface AutomacaoDetalheOut extends AutomacaoOut {
  condicoes: CondicaoAutomacaoIn[];
  acoes: AcaoAutomacaoIn[];
}

// ---------------- Execuções de automação ----------------

export interface ExecucaoAutomacaoOut {
  id: number;
  automacao_id: number;
  evento_saida_id: number | null;
  inicio_em: string;
  fim_em: string | null;
  situacao: string;
  condicoes_avaliadas: Record<string, unknown>[];
  acoes_executadas: Record<string, unknown>[];
  resultados: Record<string, unknown>;
  erros: Record<string, unknown>[];
  tentativas: number;
  duracao_ms: number | null;
  correlacao_id: string | null;
}

// ---------------- Dashboard ----------------

export interface IndicadorDashboard {
  quantidade_integracoes: number;
  integracaoes_ativas: number;
  integracaoes_inativas: number;
  webhooks: number;
  webhooks_ativos: number;
  eventos_processados: number;
  eventos_pendentes: number;
  eventos_falhados: number;
  entregas_bem_sucedidas: number;
  entregas_falhadas: number;
  automacoes_ativas: number;
  execucoes_automacoes: number;
  tarefas_pendentes: number;
  tarefas_processando: number;
  tarefas_falhadas: number;
  erros_recentes: number;
}

// ---------------- Paginação ----------------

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
