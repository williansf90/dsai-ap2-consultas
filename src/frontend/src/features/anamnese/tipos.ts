export type Respostas = {
  queixa_principal: string;
  sintomas: string;
  alergias: string;
  medicamentos: string;
  doencas: string;
  cirurgias: string;
  historico_familiar: string;
  habitos: string;
};

export type AnamneseIndicador = {
  status: string;
  versao: number;
  preenchimento: number;
  revisada: boolean;
};

export type VersaoAnamnese = {
  id: number;
  versao: number;
  status: string;
  respostas: Respostas;
  respondido_por: { id: number; nome: string };
  criado_em: string;
  atualizado_em: string | null;
  submetida_em: string | null;
};

export type Anamnese = {
  consulta_id: number;
  versao_atual: number;
  status: string;
  preenchimento: number;
  pode_editar: boolean;
  pode_submeter: boolean;
  pode_corrigir: boolean;
  pode_revisar: boolean;
  revisada_em: string | null;
  revisada_por: { id: number; nome: string } | null;
  versoes: VersaoAnamnese[];
};

export const CAMPOS: { campo: keyof Respostas; rotulo: string; ajuda: string; max: number }[] = [
  { campo: "queixa_principal", rotulo: "Queixa principal e motivo da consulta", ajuda: "Descreva o que motivou a consulta.", max: 1000 },
  { campo: "sintomas", rotulo: "Sintomas relatados", ajuda: "O que você está sentindo, há quanto tempo e com que intensidade.", max: 2000 },
  { campo: "alergias", rotulo: "Alergias conhecidas", ajuda: "Medicamentos, alimentos ou outras substâncias.", max: 1000 },
  { campo: "medicamentos", rotulo: "Medicamentos em uso", ajuda: "Nomes e doses, incluindo os de uso contínuo.", max: 1000 },
  { campo: "doencas", rotulo: "Doenças e condições preexistentes", ajuda: "Diagnósticos que já recebeu.", max: 2000 },
  { campo: "cirurgias", rotulo: "Cirurgias e procedimentos anteriores", ajuda: "Quais e em que ano, se lembrar.", max: 1000 },
  { campo: "historico_familiar", rotulo: "Histórico familiar relevante", ajuda: "Doenças em parentes próximos.", max: 1000 },
  { campo: "habitos", rotulo: "Hábitos de saúde e observações", ajuda: "Tabagismo, álcool, atividade física, sono e o que mais achar importante.", max: 2000 },
];

/** Percentual de campos com conteúdo (mesma fórmula do backend). */
export function preenchimento(respostas: Respostas): number {
  const preenchidos = CAMPOS.filter(({ campo }) => respostas[campo].trim() !== "").length;
  return Math.floor((preenchidos * 100) / CAMPOS.length);
}

export const RESPOSTAS_VAZIAS: Respostas = {
  queixa_principal: "",
  sintomas: "",
  alergias: "",
  medicamentos: "",
  doencas: "",
  cirurgias: "",
  historico_familiar: "",
  habitos: "",
};

export const OPCOES_RAPIDAS: Partial<Record<keyof Respostas, string[]>> = {
  alergias: ["Nenhuma conhecida", "Não sei informar"],
  habitos: ["Não fumo", "Não consumo álcool", "Pratico atividade física regularmente"],
};
