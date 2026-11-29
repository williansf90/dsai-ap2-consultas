/** Tipos compartilhados do módulo de termos de consentimento (contratos da API). */

export type StatusSolicitacao = "pendente" | "aceito" | "recusado" | "expirado";

export const ROTULOS_STATUS: Record<StatusSolicitacao, string> = {
  pendente: "Pendente",
  aceito: "Aceito",
  recusado: "Recusado",
  expirado: "Expirado",
};

/** Classe CSS do chip de status (reutiliza tokens de cores existentes em estilos.css). */
export const CLASSE_STATUS: Record<StatusSolicitacao, string> = {
  pendente: "status status-pendente",
  aceito: "status status-aceito",
  recusado: "status status-recusado",
  expirado: "status status-expirado",
};

export type TermoConsentimentoList = {
  id: number;
  numero_versao: string;
  titulo: string;
  categoria: string;
  ativo: boolean;
  unidade_id: number;
  unidade_nome: string | null;
  criado_em: string;
};

export type VersaoTermoConsentimentoOut = {
  id: number;
  termo_id: number;
  numero_versao: string;
  titulo: string;
  categoria: string;
  conteudo: string;
  criado_por_id: number;
  criado_em: string;
};

export type TermoConsentimentoOut = {
  id: number;
  versao_atual_id: number | null;
  ativo: boolean;
  unidade_id: number;
  unidade_nome: string | null;
  criado_por_id: number;
  criado_em: string;
  atualizado_em: string;
  versao_atual: VersaoTermoConsentimentoOut | null;
};

export type TermoConsentimentoCreate = {
  categoria: string;
  unidade_id: number;
  numero_versao: string;
  titulo: string;
  conteudo: string;
  ativo: boolean;
};

export type TermoConsentimentoUpdate = {
  categoria?: string;
  numero_versao?: string;
  titulo?: string;
  conteudo?: string;
  ativo?: boolean;
};

export type SolicitacaoAceiteCreate = {
  termo_id: number;
  paciente_id: number;
  data_expiracao: string;
};

export type SolicitacaoAceiteOut = {
  id: number;
  paciente_id: number;
  versao_termo_id: number;
  status: StatusSolicitacao;
  data_expiracao: string;
  data_resposta: string | null;
  ip: string | null;
  user_agent: string | null;
  nome_declarado: string | null;
  unidade_id: number;
  criado_em: string;
};

export type SolicitacaoAceiteComTokenOut = SolicitacaoAceiteOut & { token: string };

export type SolicitacaoAceiteList = {
  id: number;
  status: StatusSolicitacao;
  categoria: string;
  titulo: string;
  numero_versao: string;
  data_expiracao: string;
  data_resposta: string | null;
  criado_em: string;
};

export type AceiteIn = {
  nome_declarado: string;
};

export type LeituraPublicaOut = {
  id: number;
  termo_id: number;
  versao_termo_id: number;
  numero_versao: string;
  titulo: string;
  categoria: string;
  conteudo: string;
  data_expiracao: string;
  status: StatusSolicitacao;
};

export type PaginaTermos = {
  itens: TermoConsentimentoList[];
  total: number;
  pagina: number;
  paginas: number;
};

export type PaginaSolicitacoes = {
  itens: SolicitacaoAceiteList[];
  total: number;
  pagina: number;
  paginas: number;
};
