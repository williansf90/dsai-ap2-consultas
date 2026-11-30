export type Periodicidade = "diaria" | "semanal" | "quinzenal" | "mensal";

export type SerieResumo = {
  id: number;
  paciente_id: number;
  paciente_nome: string;
  profissional_id: number;
  profissional_nome: string;
  unidade_id: number;
  unidade_nome: string;
  tipo_consulta_id: number;
  tipo_consulta_nome: string;
  data_inicial: string;
  data_final: string | null;
  quantidade_sessoes: number | null;
  periodicidade: Periodicidade;
  ativa: boolean;
  criado_em: string;
  total_ocorrencias: number;
};

export type OcorrenciaResumo = {
  id: number;
  inicio: string;
  fim: string;
  status: string;
  numero_sessao: number;
  sala: { id: number; nome: string; codigo: string } | null;
};

export type SerieDetalhe = {
  id: number;
  paciente_id: number;
  paciente_nome: string;
  profissional_id: number;
  profissional_nome: string;
  unidade_id: number;
  unidade_nome: string;
  tipo_consulta_id: number;
  tipo_consulta_nome: string;
  sala: { id: number; nome: string; codigo: string; tipo: string } | null;
  data_inicial: string;
  data_final: string | null;
  quantidade_sessoes: number | null;
  periodicidade: Periodicidade;
  dias_semana: number[] | null;
  horario: string;
  duracao_min: number;
  observacao: string | null;
  ativa: boolean;
  criado_por_id: number;
  criado_em: string;
  atualizado_em: string;
  ocorrencias: OcorrenciaResumo[];
};

export type Pagina<T> = { itens: T[]; total: number; pagina: number; paginas: number };

export type ConflitoOcorrencia = {
  numero_sessao: number;
  data: string;
  horario: string;
  motivo: string;
};

export type TipoEncerramento = "quantidade" | "data";

export const PERIODICIDADES: Record<Periodicidade, string> = {
  diaria: "Diária",
  semanal: "Semanal",
  quinzenal: "Quinzenal",
  mensal: "Mensal",
};

export const DIAS_SEMANA = [
  { valor: 0, rotulo: "Segunda" },
  { valor: 1, rotulo: "Terça" },
  { valor: 2, rotulo: "Quarta" },
  { valor: 3, rotulo: "Quinta" },
  { valor: 4, rotulo: "Sexta" },
  { valor: 5, rotulo: "Sábado" },
  { valor: 6, rotulo: "Domingo" },
];
