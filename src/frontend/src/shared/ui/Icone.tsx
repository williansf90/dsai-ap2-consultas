import type { ReactNode } from "react";

export type NomeIcone =
  | "busca"
  | "calendario"
  | "relogio"
  | "localizacao"
  | "telefone"
  | "sino"
  | "menu"
  | "fechar"
  | "seta-esquerda"
  | "seta-direita"
  | "chevron-baixo"
  | "usuario"
  | "check"
  | "alerta"
  | "estrela"
  | "estrela-vazia"
  | "coracao"
  | "cerebro"
  | "olho"
  | "dente"
  | "osso"
  | "pulmao"
  | "crianca"
  | "estetoscopio"
  | "especialidade"
  | "sol"
  | "lua";

const CAMINHOS: Record<NomeIcone, ReactNode> = {
  busca: (
    <>
      <circle cx="11" cy="11" r="7" />
      <path d="m16.5 16.5 4.5 4.5" />
    </>
  ),
  calendario: (
    <>
      <rect x="3" y="5" width="18" height="16" rx="2" />
      <path d="M8 3v4M16 3v4M3 10h18" />
    </>
  ),
  relogio: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </>
  ),
  localizacao: (
    <>
      <path d="M12 21s-7-5.4-7-11a7 7 0 0 1 14 0c0 5.6-7 11-7 11z" />
      <circle cx="12" cy="10" r="2.5" />
    </>
  ),
  telefone: (
    <path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6A19.79 19.79 0 0 1 2.08 4.18 2 2 0 0 1 4.06 2h3a2 2 0 0 1 2 1.72c.12.9.34 1.78.65 2.62a2 2 0 0 1-.45 2.11L8 9.76a16 16 0 0 0 6.24 6.24l1.31-1.26a2 2 0 0 1 2.11-.45c.84.31 1.72.53 2.62.65A2 2 0 0 1 22 16.92z" />
  ),
  sino: (
    <>
      <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
      <path d="M13.73 21a2 2 0 0 1-3.46 0" />
    </>
  ),
  menu: <path d="M3 6h18M3 12h18M3 18h18" />,
  fechar: <path d="M18 6 6 18M6 6l12 12" />,
  "seta-esquerda": (
    <>
      <path d="M19 12H5" />
      <path d="m12 19-7-7 7-7" />
    </>
  ),
  "seta-direita": (
    <>
      <path d="M5 12h14" />
      <path d="m12 5 7 7-7 7" />
    </>
  ),
  "chevron-baixo": <path d="m6 9 6 6 6-6" />,
  usuario: (
    <>
      <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
      <circle cx="12" cy="7" r="4" />
    </>
  ),
  check: <path d="m20 6-11 11-5-5" />,
  alerta: (
    <>
      <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
      <path d="M12 9v4M12 17h.01" />
    </>
  ),
  estrela: (
    <path
      fill="currentColor"
      stroke="none"
      d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"
    />
  ),
  "estrela-vazia": (
    <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" />
  ),
  coracao: (
    <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z" />
  ),
  cerebro: (
    <>
      <path d="M12 3a2.5 2.5 0 0 0-2.5 2.5A3 3 0 0 0 8 8.2 3 3 0 0 0 5.5 11 3 3 0 0 0 7 13.4V19a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2v-5.6a3 3 0 0 0 1.5-2.4 3 3 0 0 0-2.5-2.8 3 3 0 0 0-1.5-2.7A2.5 2.5 0 0 0 12 3z" />
      <path d="M8.5 8.5c1 .9 2.1 1.3 3.5 1.3s2.5-.4 3.5-1.3" />
    </>
  ),
  olho: (
    <>
      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
      <circle cx="12" cy="12" r="3" />
    </>
  ),
  dente: (
    <>
      <path d="M12 3c-1.6 0-2.6 1.1-3.1 2.6-.6 1.8-1 3.6-1.4 5.2-.4 1.7-.6 3.3-.6 4.7 0 2.7 2.1 5.5 5.1 5.5s5.1-2.8 5.1-5.5c0-1.4-.2-3-.6-4.7-.4-1.6-.8-3.4-1.4-5.2C14.6 4.1 13.6 3 12 3z" />
      <path d="M9.2 17.5c-.4 1.2-.6 2.6-.6 4M14.8 17.5c.4 1.2.6 2.6.6 4" />
    </>
  ),
  osso: (
    <>
      <circle cx="4.5" cy="4.5" r="2.5" />
      <circle cx="19.5" cy="19.5" r="2.5" />
      <path d="m6.5 6.5 11 11" strokeWidth={5} strokeLinecap="round" />
    </>
  ),
  pulmao: (
    <>
      <path d="M12 3v3" />
      <path d="M12 6c-3.4 0-5.5 2.2-5.5 5.2v2.6c0 2.5 1.5 4.8 4.1 4.8 1.5 0 2.4-1.1 2.4-2.4 0 1.3.9 2.4 2.4 2.4 2.6 0 4.1-2.3 4.1-4.8v-2.6C19.5 8.2 17.4 6 14 6h-2z" />
    </>
  ),
  crianca: (
    <>
      <circle cx="12" cy="8" r="3.5" />
      <path d="M8.5 21v-2a3.5 3.5 0 0 1 3.5-3.5h0a3.5 3.5 0 0 1 3.5 3.5v2" />
    </>
  ),
  estetoscopio: (
    <>
      <path d="M6 3v5a6 6 0 0 0 12 0V3" />
      <circle cx="18" cy="11.5" r="2.5" />
      <path d="M18 14v2a5 5 0 0 1-5 5h-3" />
    </>
  ),
  especialidade: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 8v8M8 12h8" />
    </>
  ),
  sol: (
    <>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M2 12h2M20 12h2M6.34 6.34l1.42 1.42M16.24 16.24l1.42 1.42M2 18l1.41-1.41M20 6l-1.41-1.41M18 18l1.41-1.41M6 6l-1.41-1.41" />
    </>
  ),
  lua: (
    <>
      <path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z" />
    </>
  ),
};

export const NOMES_ICONES = Object.keys(CAMINHOS) as NomeIcone[];

type Props = {
  nome: NomeIcone;
  tamanho?: number;
  rotulo?: string;
  className?: string;
};

/** Ícones SVG inline próprios (stroke, viewBox 24). Sem rótulo, ficam ocultos
 * para leitores de tela; com rótulo, viram imagem acessível (role="img"). */
export default function Icone({ nome, tamanho = 20, rotulo, className }: Props) {
  return (
    <svg
      className={className}
      width={tamanho}
      height={tamanho}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden={rotulo ? undefined : true}
      role={rotulo ? "img" : undefined}
      aria-label={rotulo}
    >
      {CAMINHOS[nome]}
    </svg>
  );
}
