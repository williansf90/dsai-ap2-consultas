export type Pagamento = {
  id: number;
  forma: string;
  status: string;
  valor_centavos: number;
  codigo_pix: string | null;
};
export type CarteirinhaResumo = {
  id: number;
  convenio: { id: number; nome: string; codigo_ans: string; ativo: boolean };
  plano: { id: number; convenio_id: number; nome: string; ativo: boolean };
  numero: string;
  validade: string;
  ativa: boolean;
};

export type Consulta = {
  id: number;
  inicio: string;
  fim: string;
  status: string;
  forma_pagamento: string;
  preco_centavos: number;
  remarcacoes: number;
  paciente: { id: number; nome: string };
  profissional: { id: number; nome: string };
  unidade: { id: number; nome: string; endereco: string };
  tipo_consulta: { id: number; nome: string; duracao_min: number };
  sala: { id: number; nome: string; codigo: string; tipo: string } | null;
  pagamento: Pagamento | null;
  carteirinha: CarteirinhaResumo | null;
  confirmacao_em: string | null;
  pode_cancelar: boolean;
  pode_remarcar: boolean;
  avaliada: boolean;
  anamnese: {
    status: string;
    versao: number;
    preenchimento: number;
    revisada: boolean;
  } | null;
};

export const ROTULO_STATUS: Record<string, string> = {
  marcada: "Marcada",
  confirmada: "Confirmada",
  em_atendimento: "Em atendimento",
  realizada: "Realizada",
  cancelada_paciente: "Cancelada pelo paciente",
  cancelada_clinica: "Cancelada pela clínica",
  faltou: "Faltou",
};
