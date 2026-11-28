export type RegistroAuditoria = {
  id: number;
  usuario_id: number | null;
  usuario_nome: string | null;
  perfil: string;
  acao: string;
  entidade: string;
  entidade_id: number | null;
  unidade_id: number | null;
  unidade_nome: string | null;
  detalhes: Record<string, unknown>;
  criado_em: string;
};

export type PaginaAuditoria = {
  itens: RegistroAuditoria[];
  total: number;
  pagina: number;
  paginas: number;
};

export type UsuarioResponsavel = { id: number; nome: string };
