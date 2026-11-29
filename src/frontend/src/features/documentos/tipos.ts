/** Categorias e tipos dos documentos do prontuário (SPEC/2026-11-29). */
export const CATEGORIAS = ["exames", "laudos", "encaminhamentos", "receitas_externas", "outros"] as const;
export type Categoria = (typeof CATEGORIAS)[number];

export const ROTULOS_CATEGORIA: Record<Categoria, string> = {
  exames: "Exames",
  laudos: "Laudos",
  encaminhamentos: "Encaminhamentos",
  receitas_externas: "Receitas externas",
  outros: "Outros",
};

export type Documento = {
  id: number;
  titulo: string;
  categoria: Categoria;
  mime: string;
  tamanho: number;
  nome_arquivo: string;
  criado_em: string;
  consulta: { id: number; inicio: string; status: string } | null;
};

export type PaginaDocumentos = {
  paciente: { id: number; nome: string };
  itens: Documento[];
  total: number;
  pagina: number;
  paginas: number;
};

/** Extensões e tamanho aceitos no envio (mesmos limites do backend). */
export const EXTENSOES_PERMITIDAS = [".pdf", ".jpg", ".jpeg", ".png"];
export const TAMANHO_MAXIMO_ARQUIVO = 10 * 1024 * 1024;

/** Tamanho legível: B, KB ou MB. */
export function formatarTamanho(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1).replace(".", ",")} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1).replace(".", ",")} MB`;
}

/** Valida o arquivo escolhido no cliente (mesmas regras do backend). */
export function validarArquivoLocal(arquivo: File | null): string | null {
  if (!arquivo) return "Escolha um arquivo para enviar.";
  const nome = arquivo.name.toLowerCase();
  if (!EXTENSOES_PERMITIDAS.some((ext) => nome.endsWith(ext))) {
    return "Formato não permitido. Envie PDF, JPG, JPEG ou PNG.";
  }
  if (arquivo.size === 0) return "Envie um arquivo com conteúdo.";
  if (arquivo.size > TAMANHO_MAXIMO_ARQUIVO) return "O arquivo excede o limite de 10 MB.";
  return null;
}
