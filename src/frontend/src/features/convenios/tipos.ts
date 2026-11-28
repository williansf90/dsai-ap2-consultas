export type ConvenioResumo = { id: number; nome: string; codigo_ans: string; ativo: boolean };

export type Plano = { id: number; convenio_id: number; nome: string; ativo: boolean };

export type Convenio = ConvenioResumo & {
  planos: Plano[];
  unidades: { id: number; nome: string }[];
  profissionais: { id: number; nome: string }[];
};

export type Carteirinha = {
  id: number;
  convenio: ConvenioResumo;
  plano: Plano;
  numero: string;
  validade: string;
  ativa: boolean;
};

export type Pendente = {
  pagamento_id: number;
  consulta_id: number;
  forma: string;
  valor_centavos: number;
  codigo_pix: string | null;
  paciente: string;
  inicio: string;
};

export type Caixa = { totais: Record<string, number>; pendentes: Pendente[] };

export const ROTULO_FORMA: Record<string, string> = {
  cartao: "Cartão",
  pix: "Pix",
  dinheiro: "Dinheiro",
};

export const ROTULO_SITUACAO: Record<string, string> = {
  pendente: "Pendente",
  pago: "Pago",
  estornado: "Estornado",
};
