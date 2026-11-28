export type Indicadores = {
  total: number;
  realizadas: number;
  agendadas: number;
  canceladas: number;
  faltas: number;
  taxa_comparecimento: number | null;
  taxa_cancelamento: number | null;
};

export type ConsultasPorDia = {
  data: string;
  total: number;
  realizadas: number;
  agendadas: number;
  canceladas: number;
  faltas: number;
};

export type ResumoProfissional = {
  profissional_id: number;
  nome: string;
  total: number;
  realizadas: number;
  canceladas: number;
  faltas: number;
};

export type Relatorio = {
  indicadores: Indicadores;
  por_dia: ConsultasPorDia[];
  por_profissional: ResumoProfissional[];
};

export type ProfissionalRef = { id: number; nome: string };
