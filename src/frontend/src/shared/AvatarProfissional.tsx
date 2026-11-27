import { useState } from "react";

const TITULOS = new Set(["dr", "dra", "dr.", "dra."]);

function iniciais(nome: string): string {
  const palavras = nome.trim().split(/\s+/).filter((p) => !TITULOS.has(p.toLowerCase()));
  const alvo = palavras.length >= 2 ? [palavras[0], palavras[palavras.length - 1]] : palavras;
  const texto = alvo.map((p) => (p[0] ?? "").toUpperCase()).join("");
  return texto || "?";
}

/** Foto do profissional; quando `fotoUrl` é nula ou falha ao carregar,
 * exibe o fallback com as iniciais do nome. */
export default function AvatarProfissional({
  nome,
  fotoUrl,
  tamanho = 64,
}: {
  nome: string;
  fotoUrl: string | null;
  tamanho?: number;
}) {
  const [falhou, setFalhou] = useState(false);
  if (!fotoUrl || falhou) {
    return (
      <span className="avatar avatar-fallback" style={{ width: tamanho, height: tamanho }} aria-hidden="true">
        {iniciais(nome)}
      </span>
    );
  }
  return (
    <img
      className="avatar"
      src={fotoUrl}
      alt=""
      width={tamanho}
      height={tamanho}
      onError={() => setFalhou(true)}
    />
  );
}
