/** Tipos compartilhados do módulo de faturamento, sincronizados com os schemas do backend. */

// ---------------- Tabelas de honorários ----------------

export interface ItemHonorarioIn {
  codigo_tuss: string;
  descricao: string;
  valor_centavos: number;
  quantidade_maxima?: number | null;
  limite_periodo_dias?: number | null;
  aplica_plano?: boolean;
  aplica_profissional?: boolean;
  aplica_unidade?: boolean;
  aplica_especialidade?: boolean;
}

export interface ItemHonorarioEdicao {
  descricao?: string | null;
  valor_centavos?: number | null;
  quantidade_maxima?: number | null;
  limite_periodo_dias?: number | null;
  aplica_plano?: boolean | null;
  aplica_profissional?: boolean | null;
  aplica_unidade?: boolean | null;
  aplica_especialidade?: boolean | null;
  ativo?: boolean | null;
}

export interface ItemHonorarioOut {
  id: number;
  tabela_honorario_id: number;
  codigo_tuss: string;
  descricao: string;
  valor_centavos: number;
  quantidade_maxima: number | null;
  limite_periodo_dias: number | null;
  aplica_plano: boolean;
  aplica_profissional: boolean;
  aplica_unidade: boolean;
  aplica_especialidade: boolean;
  ativo: boolean;
}

export interface TabelaHonorarioIn {
  unidade_id?: number | null;
  convenio_id: number;
  plano_id: number;
  nome: string;
  versao: string;
  vigencia_inicial: string;
  vigencia_final?: string | null;
  ativo?: boolean;
  itens: ItemHonorarioIn[];
}

export interface TabelaHonorarioEdicao {
  unidade_id?: number | null;
  nome?: string | null;
  versao?: string | null;
  vigencia_inicial?: string | null;
  vigencia_final?: string | null;
  ativo?: boolean | null;
}

export interface TabelaHonorarioOut {
  id: number;
  unidade_id: number | null;
  convenio_id: number;
  plano_id: number;
  nome: string;
  versao: string;
  vigencia_inicial: string;
  vigencia_final: string | null;
  ativo: boolean;
  criado_em: string;
  atualizado_em: string;
  itens: ItemHonorarioOut[];
}

// ---------------- Catálogo TUSS ----------------

export interface CatalogoTUSSOut {
  id: number;
  codigo_tuss: string;
  descricao: string;
  grupo: string | null;
  subgrupo: string | null;
  versao_origem: string;
  vigencia_inicial: string | null;
  vigencia_final: string | null;
  status: string;
  criado_em: string;
}

// ---------------- Autorizações ----------------

export interface ItemAutorizacaoIn {
  codigo_tuss: string;
  descricao: string;
  quantidade: number;
  valor_solicitado_centavos: number;
}

export interface ItemAutorizacaoOut {
  id: number;
  autorizacao_id: number;
  codigo_tuss: string;
  descricao: string;
  quantidade: number;
  valor_solicitado_centavos: number;
  status_item: string;
}

export interface AutorizacaoIn {
  unidade_id?: number | null;
  convenio_id: number;
  plano_id?: number | null;
  carteirinha_id?: number | null;
  paciente_id: number;
  profissional_solicitante_id?: number | null;
  profissional_executante_id?: number | null;
  consulta_id?: number | null;
  numero_solicitacao: string;
  status?: string;
  protocolo?: string | null;
  prazo_resposta?: string | null;
  itens: ItemAutorizacaoIn[];
}

export interface AutorizacaoEdicao {
  unidade_id?: number | null;
  convenio_id?: number | null;
  plano_id?: number | null;
  carteirinha_id?: number | null;
  paciente_id?: number | null;
  profissional_solicitante_id?: number | null;
  profissional_executante_id?: number | null;
  consulta_id?: number | null;
  status?: string | null;
  protocolo?: string | null;
  prazo_resposta?: string | null;
  resposta_em?: string | null;
  cancelado_em?: string | null;
  expirado_em?: string | null;
}

export interface AutorizacaoOut {
  id: number;
  unidade_id: number | null;
  convenio_id: number;
  plano_id: number | null;
  carteirinha_id: number | null;
  paciente_id: number;
  profissional_solicitante_id: number | null;
  profissional_executante_id: number | null;
  consulta_id: number | null;
  numero_solicitacao: string;
  status: string;
  protocolo: string | null;
  prazo_resposta: string | null;
  resposta_em: string | null;
  cancelado_em: string | null;
  expirado_em: string | null;
  criado_em: string;
  atualizado_em: string;
  itens: ItemAutorizacaoOut[];
}

// ---------------- Guias ----------------

export interface ItemGuiaIn {
  codigo_tuss: string;
  descricao: string;
  versao_tabela?: string | null;
  quantidade: number;
  valor_unitario_centavos: number;
  valor_total_centavos: number;
  valor_aprovado_centavos?: number | null;
  valor_glosado_centavos?: number | null;
}

export interface ItemGuiaOut {
  id: number;
  guia_id: number;
  codigo_tuss: string;
  descricao: string;
  versao_tabela: string | null;
  quantidade: number;
  valor_unitario_centavos: number;
  valor_total_centavos: number;
  valor_aprovado_centavos: number;
  valor_glosado_centavos: number;
}

export interface GuiaIn {
  unidade_id?: number | null;
  convenio_id: number;
  plano_id?: number | null;
  carteirinha_id?: number | null;
  paciente_id: number;
  profissional_solicitante_id?: number | null;
  profissional_executante_id?: number | null;
  consulta_id?: number | null;
  autorizacao_id?: number | null;
  numero_guia: string;
  tipo_guia: string;
  data_atendimento: string;
  data_emissao: string;
  itens: ItemGuiaIn[];
}

export interface GuiaEdicao {
  unidade_id?: number | null;
  convenio_id?: number | null;
  plano_id?: number | null;
  carteirinha_id?: number | null;
  paciente_id?: number | null;
  profissional_solicitante_id?: number | null;
  profissional_executante_id?: number | null;
  consulta_id?: number | null;
  autorizacao_id?: number | null;
  numero_guia?: string | null;
  tipo_guia?: string | null;
  data_atendimento?: string | null;
  data_emissao?: string | null;
  situacao?: string | null;
  valor_bruto_centavos?: number | null;
  valor_aprovado_centavos?: number | null;
  valor_glosado_centavos?: number | null;
  cancelado_em?: string | null;
  cancelado_por_id?: number | null;
  motivo_cancelamento?: string | null;
}

export interface GuiaOut {
  id: number;
  unidade_id: number | null;
  convenio_id: number;
  plano_id: number | null;
  carteirinha_id: number | null;
  paciente_id: number;
  profissional_solicitante_id: number | null;
  profissional_executante_id: number | null;
  consulta_id: number | null;
  autorizacao_id: number | null;
  numero_guia: string;
  tipo_guia: string;
  data_atendimento: string;
  data_emissao: string;
  situacao: string;
  valor_bruto_centavos: number;
  valor_aprovado_centavos: number;
  valor_glosado_centavos: number;
  cancelado_em: string | null;
  cancelado_por_id: number | null;
  motivo_cancelamento: string | null;
  criado_em: string;
  atualizado_em: string;
  itens: ItemGuiaOut[];
  lotes: number[];
}

// ---------------- Lotes ----------------

export interface GuiaLoteIn {
  guia_id: number;
}

export interface GuiaLoteOut {
  id: number;
  lote_id: number;
  guia_id: number;
}

export interface LoteIn {
  convenio_id: number;
  unidade_id?: number | null;
  numero_lote: string;
  competencia: string; // YYYY-MM
  status?: string;
  tiss_versao?: string | null;
  arquivo_transmissao?: string | null;
  hash_arquivo?: string | null;
  protocolo_envio?: string | null;
}

export interface LoteEdicao {
  convenio_id?: number | null;
  unidade_id?: number | null;
  numero_lote?: string | null;
  competencia?: string | null;
  status?: string | null;
  tiss_versao?: string | null;
  arquivo_transmissao?: string | null;
  hash_arquivo?: string | null;
  protocolo_envio?: string | null;
  data_envio?: string | null;
  data_retorno?: string | null;
  aceite_em?: string | null;
  rejeicao_motivo?: string | null;
  fechado_em?: string | null;
  reaberto_em?: string | null;
}

export interface LoteOut {
  id: number;
  convenio_id: number;
  unidade_id: number | null;
  numero_lote: string;
  competencia: string;
  status: string;
  total_guias: number;
  total_itens: number;
  valor_bruto_centavos: number;
  valor_aprovado_centavos: number;
  valor_glosado_centavos: number;
  tiss_versao: string | null;
  arquivo_transmissao: string | null;
  hash_arquivo: string | null;
  protocolo_envio: string | null;
  data_envio: string | null;
  data_retorno: string | null;
  aceite_em: string | null;
  rejeicao_motivo: string | null;
  fechado_em: string | null;
  reaberto_em: string | null;
  criado_em: string;
  atualizado_em: string;
  guias: GuiaLoteOut[];
}

// ---------------- Glosas ----------------

export interface GlosaIn {
  guia_id: number;
  item_guia_id?: number | null;
  lote_id?: number | null;
  tipo_glosa: string;
  valor_apresentado_centavos: number;
  valor_aprovado_centavos?: number;
  valor_glosado_centavos: number;
  codigo_motivo: string;
  descricao_motivo: string;
  responsabilidade?: string;
  responsavel_analise_id?: number | null;
  data_recebimento: string;
  prazo_contestacao?: string | null;
  status?: string;
  decisao?: string | null;
  observacoes?: string | null;
}

export interface GlosaEdicao {
  guia_id?: number | null;
  item_guia_id?: number | null;
  lote_id?: number | null;
  tipo_glosa?: string | null;
  valor_apresentado_centavos?: number | null;
  valor_aprovado_centavos?: number | null;
  valor_glosado_centavos?: number | null;
  codigo_motivo?: string | null;
  descricao_motivo?: string | null;
  responsabilidade?: string | null;
  responsavel_analise_id?: number | null;
  data_recebimento?: string | null;
  prazo_contestacao?: string | null;
  status?: string | null;
  decisao?: string | null;
  observacoes?: string | null;
}

export interface GlosaOut {
  id: number;
  unidade_id: number | null;
  guia_id: number;
  item_guia_id: number | null;
  lote_id: number | null;
  tipo_glosa: string;
  valor_apresentado_centavos: number;
  valor_aprovado_centavos: number;
  valor_glosado_centavos: number;
  codigo_motivo: string;
  descricao_motivo: string;
  responsabilidade: string;
  responsavel_analise_id: number | null;
  data_recebimento: string;
  prazo_contestacao: string | null;
  status: string;
  decisao: string | null;
  observacoes: string | null;
  criado_em: string;
  atualizado_em: string;
}

// ---------------- Recursos ----------------

export interface RecursoAnexoOut {
  id: number;
  recurso_id: number;
  nome_arquivo: string;
  caminho_arquivo: string;
  hash_arquivo: string | null;
  tipo_mime: string | null;
  tamanho_bytes: number | null;
  criado_em: string;
}

export interface RecursoIn {
  guia_id: number;
  lote_id?: number | null;
  protocolo?: string | null;
  destinatario?: string | null;
  data_envio?: string | null;
  fundamentacao?: string | null;
  valor_solicitado_centavos?: number;
  status?: string;
}

export interface RecursoEdicao {
  guia_id?: number | null;
  lote_id?: number | null;
  protocolo?: string | null;
  destinatario?: string | null;
  data_envio?: string | null;
  fundamentacao?: string | null;
  valor_solicitado_centavos?: number | null;
  valor_recuperado_centavos?: number | null;
  saldo_glosado_centavos?: number | null;
  status?: string | null;
  decisao?: string | null;
  data_decisao?: string | null;
  responsavel_id?: number | null;
}

export interface RecursoOut {
  id: number;
  unidade_id: number | null;
  glosa_id: number;
  guia_id: number;
  lote_id: number | null;
  protocolo: string | null;
  destinatario: string | null;
  data_envio: string | null;
  fundamentacao: string | null;
  valor_solicitado_centavos: number;
  valor_recuperado_centavos: number;
  saldo_glosado_centavos: number;
  status: string;
  decisao: string | null;
  data_decisao: string | null;
  responsavel_id: number | null;
  criado_em: string;
  atualizado_em: string;
  anexos: RecursoAnexoOut[];
}

// ---------------- Recebimentos ----------------

export interface RecebimentoIn {
  lote_id: number;
  demonstrativo_id?: string | null;
  valor_recebido_centavos: number;
  data_recebimento: string;
  data_prevista?: string | null;
  status?: string;
  diferenca_centavos?: number | null;
  observacoes?: string | null;
}

export interface RecebimentoEdicao {
  lote_id?: number | null;
  demonstrativo_id?: string | null;
  valor_recebido_centavos?: number | null;
  data_recebimento?: string | null;
  data_prevista?: string | null;
  status?: string | null;
  diferenca_centavos?: number | null;
  observacoes?: string | null;
}

export interface RecebimentoOut {
  id: number;
  lote_id: number;
  demonstrativo_id: string | null;
  valor_recebido_centavos: number;
  data_recebimento: string;
  data_prevista: string | null;
  status: string;
  diferenca_centavos: number | null;
  observacoes: string | null;
  criado_em: string;
  atualizado_em: string;
}

// ---------------- Importações ----------------

export interface ImportacaoHistoricoOut {
  id: number;
  unidade_id: number | null;
  tipo_arquivo: string;
  nome_arquivo: string;
  hash_arquivo: string | null;
  versao_layout: string | null;
  protocolo: string | null;
  status: string;
  registros_processados: number;
  registros_rejeitados: number;
  erros: string | null;
  processado_em: string;
  usuario_id: number | null;
}

// ---------------- Paginação ----------------

export interface Pagina<T> {
  itens: T[];
  total: number;
  pagina: number;
  paginas: number;
}

// ---------------- Unidade (para selects) ----------------

export interface UnidadeSimples {
  id: number;
  nome: string;
}

// ---------------- Convenio/Plano (para selects) ----------------

export interface ConvenioResumo {
  id: number;
  nome: string;
  codigo_ans: string;
  ativo: boolean;
}

export interface PlanoResumo {
  id: number;
  convenio_id: number;
  nome: string;
  ativo: boolean;
}

// ---------------- Profissional (para selects) ----------------

export interface ProfissionalSimples {
  id: number;
  nome: string;
}

// ---------------- Paciente (para selects) ----------------

export interface PacienteSimples {
  id: number;
  nome: string;
}
