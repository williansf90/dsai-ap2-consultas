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

// ---------- financeiro (valores sempre em centavos) ----------

export type IndicadoresFinanceiros = {
  recebido_centavos: number;
  pendente_centavos: number;
  estornado_centavos: number;
  receita_liquida_centavos: number;
  pagos: number;
  pendentes: number;
  estornados: number;
};

export type ValorPorForma = { forma: string; valor_centavos: number };
export type ValorPorUnidade = { unidade_id: number; nome: string; valor_centavos: number };
export type ValorPorProfissional = { profissional_id: number; nome: string; valor_centavos: number };
export type DiaFinanceiro = { data: string; recebido_centavos: number; estornado_centavos: number };

export type Financeiro = {
  indicadores: IndicadoresFinanceiros;
  por_forma: ValorPorForma[];
  por_unidade: ValorPorUnidade[];
  por_profissional: ValorPorProfissional[];
  por_dia: DiaFinanceiro[];
};
