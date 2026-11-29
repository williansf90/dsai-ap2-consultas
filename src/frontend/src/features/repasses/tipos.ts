/** Tipos de repasses e comissões. Valores sempre em centavos na API; exibição em reais. */

export type RegraRepasse = {
  id: number;
  profissional_id: number;
  profissional_nome: string;
  unidade_id: number;
  unidade_nome: string;
  tipo: "percentual" | "fixo";
  percentual: number | null;
  valor_fixo_centavos: number | null;
  vigencia_inicio: string;
  vigencia_fim: string | null;
  criado_em: string;
  atualizado_em: string | null;
};

export type SituacaoRepasse = "pendente" | "liquidado" | "cancelado";

export type RepasseItem = {
  id: number;
  consulta_id: number;
  consulta_inicio: string;
  tipo_consulta: string;
  forma_pagamento: string;
  profissional_id: number;
  profissional_nome: string;
  unidade_id: number;
  unidade_nome: string;
  valor_recebido_centavos: number;
  valor_repasse_centavos: number;
  tipo_aplicado: "percentual" | "fixo";
  situacao: SituacaoRepasse;
  criado_em: string;
  liquidado_em: string | null;
};

export type RepasseDetalhe = RepasseItem & {
  regra_id: number;
  percentual_aplicado: number | null;
  valor_fixo_aplicado_centavos: number | null;
  liquidado_valor_centavos: number | null;
  liquidado_por_nome: string | null;
  cancelado_em: string | null;
};

export type ResumoProfissionalRepasse = {
  profissional_id: number;
  nome: string;
  pendente_centavos: number;
  liquidado_centavos: number;
  cancelado_centavos: number;
  quantidade: number;
  debitos_pendentes_centavos: number;
};

export type AjusteRepasse = {
  id: number;
  repasse_id: number;
  consulta_id: number;
  tipo: string;
  valor_centavos: number;
  situacao: "pendente" | "compensado";
  motivo: string;
  profissional_id: number;
  profissional_nome: string;
  criado_em: string;
  compensado_em: string | null;
  compensado_por_nome: string | null;
};

export type ExtratoRepasse = {
  pendente_centavos: number;
  liquidado_centavos: number;
  debitos_pendentes_centavos: number;
  quantidade: number;
};

export type Pagina<T> = { itens: T[]; total: number; pagina: number; paginas: number };
