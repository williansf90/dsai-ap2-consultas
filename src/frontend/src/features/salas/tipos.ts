export type SalaResumo = { id: number; nome: string; codigo: string; tipo: string };

export type Sala = {
  id: number;
  unidade_id: number;
  unidade: { id: number; nome: string };
  nome: string;
  codigo: string;
  tipo: string;
  ativa: boolean;
};

export type OcupacaoItem = {
  consulta_id: number;
  inicio: string;
  fim: string;
  status: string;
  paciente: { id: number; nome: string };
  profissional: { id: number; nome: string };
  tipo_consulta: { id: number; nome: string };
  sala: SalaResumo;
};

export const ROTULO_TIPO_SALA: Record<string, string> = {
  consultorio: "Consultório",
  procedimento: "Procedimento",
  outro: "Outro",
};

export const TIPOS_SALA = Object.keys(ROTULO_TIPO_SALA);
