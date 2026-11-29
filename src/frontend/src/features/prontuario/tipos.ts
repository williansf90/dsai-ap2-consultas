export type PacienteIdentificacao = {
  id: number;
  nome: string;
  cpf: string | null;
};

export type AtendimentoItem = {
  consulta_id: number;
  inicio: string;
  fim: string;
  status: string;
  profissional: { id: number; nome: string; registro: string };
  especialidade: { id: number; nome: string };
  unidade: { id: number; nome: string };
  tipo_consulta: { id: number; nome: string };
  anotacao_autorizada: boolean;
  anamnese: {
    status: string;
    versao: number;
    preenchimento: number;
    revisada: boolean;
  } | null;
};

export type AtendimentoDetalhe = AtendimentoItem & { anotacao: string | null };

export type ProntuarioPagina = {
  paciente: PacienteIdentificacao;
  itens: AtendimentoItem[];
  total: number;
  pagina: number;
  paginas: number;
};
