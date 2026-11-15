export type AvaliacaoPublica = {
  id: number;
  nota: number;
  comentario: string | null;
  criado_em: string;
  autor: string;
};

export type PaginaAvaliacoes = {
  itens: AvaliacaoPublica[];
  total: number;
  pagina: number;
  paginas: number;
};

export type AvaliacaoRecebida = {
  id: number;
  nota: number;
  comentario: string | null;
  criado_em: string;
  consulta_inicio: string;
};

export type MinhasAvaliacoesResumo = {
  nota_media: number | null;
  total_avaliacoes: number;
  itens: AvaliacaoRecebida[];
  total: number;
  pagina: number;
  paginas: number;
};
