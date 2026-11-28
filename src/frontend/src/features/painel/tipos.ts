export type IndicadoresPainel = {
  total: number;
  realizadas: number;
  canceladas: number;
  faltas: number;
  taxa_comparecimento: number | null;
  nota_media: number | null;
  total_avaliacoes: number;
};

export type RealizadasPorDia = {
  data: string;
  realizadas: number;
};

export type AvaliacaoPainel = {
  id: number;
  nota: number;
  comentario: string | null;
  criado_em: string;
};

export type Painel = {
  nome: string;
  indicadores: IndicadoresPainel;
  por_dia: RealizadasPorDia[];
  avaliacoes_recentes: AvaliacaoPainel[];
};
