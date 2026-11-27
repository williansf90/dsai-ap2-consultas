import type { ReactNode } from "react";

/** Estado vazio padronizado: mensagem central, descrição e ação opcionais. */
export default function EstadoVazio({
  titulo,
  descricao,
  acao,
}: {
  titulo: string;
  descricao?: string;
  acao?: ReactNode;
}) {
  return (
    <div className="estado-vazio">
      <p className="suave">{titulo}</p>
      {descricao && <p className="suave">{descricao}</p>}
      {acao}
    </div>
  );
}
