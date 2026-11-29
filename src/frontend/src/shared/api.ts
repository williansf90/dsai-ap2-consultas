export class ErroApi extends Error {
  constructor(
    public status: number,
    mensagem: string,
    public dados: Record<string, unknown> = {},
  ) {
    super(mensagem);
  }
}

const CHAVE_TOKENS = "marcaconsulta.tokens";

export type Tokens = { access_token: string; refresh_token: string };

export function lerTokens(): Tokens | null {
  try {
    const bruto = localStorage.getItem(CHAVE_TOKENS);
    return bruto ? (JSON.parse(bruto) as Tokens) : null;
  } catch {
    return null;
  }
}

export function salvarTokens(tokens: Tokens | null) {
  try {
    if (tokens) localStorage.setItem(CHAVE_TOKENS, JSON.stringify(tokens));
    else localStorage.removeItem(CHAVE_TOKENS);
  } catch {
    /* armazenamento indisponível: segue sem guardar a sessão */
  }
}

function mensagemDeErro(status: number, corpo: unknown): string {
  const detail = (corpo as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return "Dados inválidos. Confira os campos.";
  if (status >= 500) return "Erro no servidor. Tente novamente em instantes.";
  return "Não foi possível concluir a operação.";
}

async function renovar(): Promise<boolean> {
  const tokens = lerTokens();
  if (!tokens) return false;
  const r = await fetch("/api/auth/renovar", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: tokens.refresh_token }),
  });
  if (!r.ok) {
    salvarTokens(null);
    return false;
  }
  const novo = (await r.json()) as { access_token: string };
  salvarTokens({ ...tokens, access_token: novo.access_token });
  return true;
}

export async function api<T>(caminho: string, opcoes: RequestInit = {}, tentarRenovar = true): Promise<T> {
  const tokens = lerTokens();
  const headers = new Headers(opcoes.headers);
  // multipart (FormData) não recebe Content-Type: o navegador monta o boundary sozinho
  if (opcoes.body && !(opcoes.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (tokens) headers.set("Authorization", `Bearer ${tokens.access_token}`);
  const r = await fetch(`/api${caminho}`, { ...opcoes, headers });
  if (r.status === 401 && tokens && tentarRenovar && (await renovar())) {
    return api<T>(caminho, opcoes, false);
  }
  const corpo = r.status === 204 ? null : await r.json().catch(() => null);
  if (!r.ok) throw new ErroApi(r.status, mensagemDeErro(r.status, corpo), (corpo ?? {}) as Record<string, unknown>);
  return corpo as T;
}

function headersAutorizados(): Headers {
  const tokens = lerTokens();
  const headers = new Headers();
  if (tokens) headers.set("Authorization", `Bearer ${tokens.access_token}`);
  return headers;
}

/**
 * Baixa um arquivo (resposta não-JSON, binária ou de texto) reutilizando o fluxo de
 * autenticação do `api()`: em 401, renova o token e repete a requisição uma única vez.
 * O corpo é lido como Blob para preservar binários; `texto` é oferecido por conveniência.
 */
export async function apiDownload(caminho: string): Promise<{ blob: Blob; texto: string; nomeArquivo: string }> {
  let r = await fetch(`/api${caminho}`, { headers: headersAutorizados() });
  if (r.status === 401 && lerTokens() && (await renovar())) {
    r = await fetch(`/api${caminho}`, { headers: headersAutorizados() });
  }
  if (!r.ok) {
    const corpo = await r.json().catch(() => null);
    throw new ErroApi(r.status, mensagemDeErro(r.status, corpo), (corpo ?? {}) as Record<string, unknown>);
  }
  // bytes crus preservam binários (PDF/PNG/JPEG); o texto é derivado por conveniência
  const conteudo = await r.arrayBuffer();
  const blob = new Blob([conteudo], { type: r.headers.get("Content-Type") ?? "application/octet-stream" });
  const texto = new TextDecoder().decode(conteudo);
  const disposicao = r.headers.get("Content-Disposition") ?? "";
  // nome em UTF-8 (RFC 5987) tem preferência sobre o fallback ASCII
  const utf8 = /filename\*=UTF-8''([^;]+)/.exec(disposicao);
  let nomeArquivo: string | undefined;
  if (utf8) {
    try {
      nomeArquivo = decodeURIComponent(utf8[1]);
    } catch {
      nomeArquivo = utf8[1];
    }
  }
  if (!nomeArquivo) {
    nomeArquivo = /filename="?([^";]+)"?/.exec(disposicao)?.[1];
  }
  return { blob, texto, nomeArquivo: nomeArquivo ?? "arquivo" };
}

/** Dispara o download de um Blob no navegador. */
export function salvarBlob(blob: Blob, nomeArquivo: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = nomeArquivo;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
