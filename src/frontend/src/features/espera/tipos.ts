export type Ref = { id: number; nome: string };

export type Inscricao = {
  id: number;
  especialidade: Ref;
  tipo_consulta: Ref | null;
  profissional: Ref | null;
  unidade: Ref | null;
  data_inicio: string;
  data_fim: string;
  periodo: string | null;
  status: string;
  criado_em: string;
};

export type InscricaoPainel = Inscricao & { paciente: Ref };

export type Oferta = {
  id: number;
  status: string;
  inicio: string;
  fim: string;
  expira_em: string;
  respondida_em: string | null;
  criado_em: string;
  profissional: Ref;
  unidade: Ref;
  tipo_consulta: Ref;
  especialidade: Ref;
  inscricao_id: number;
};

export type Pagina<T> = { itens: T[]; total: number; pagina: number; paginas: number };

export type OpcoesEspera = {
  especialidades: { id: number; nome: string; tipos: Ref[] }[];
  unidades: Ref[];
};

export const ROTULO_PERIODO: Record<string, string> = { manha: "Manhã", tarde: "Tarde", noite: "Noite" };
export const ROTULO_STATUS_INSCRICAO: Record<string, string> = {
  ativa: "Ativa",
  cancelada: "Cancelada",
  expirada: "Expirada",
};
export const ROTULO_STATUS_OFERTA: Record<string, string> = {
  pendente: "Pendente",
  aceita: "Aceita",
  recusada: "Recusada",
  expirada: "Expirada",
  indisponivel: "Indisponível",
};
