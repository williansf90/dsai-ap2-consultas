import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import { Estrelas } from "./Estrelas";
import type { MinhasAvaliacoesResumo } from "./tipos";

/** Painel do profissional: nota média, total e avaliações recebidas. */
export default function MinhasAvaliacoes() {
  const [pagina, setPagina] = useState(1);
  const { data, isLoading, error } = useQuery({
    queryKey: ["minhas-avaliacoes", pagina],
    queryFn: () => api<MinhasAvaliacoesResumo>(`/avaliacoes/minhas?pagina=${pagina}`),
  });

  return (
    <section>
      <h1>Minhas avaliações</h1>
      {isLoading && <p className="suave">Carregando…</p>}
      {error && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}
      {data && data.total_avaliacoes === 0 && (
        <p className="suave">Você ainda não recebeu avaliações.</p>
      )}
      {data && data.total_avaliacoes > 0 && (
        <>
          <article className="cartao">
            <p className="acoes">
              <Estrelas nota={data.nota_media ?? 0} />
              <strong>Nota média {data.nota_media?.toFixed(1)}</strong>
              <span className="suave">
                {data.total_avaliacoes} {data.total_avaliacoes === 1 ? "avaliação" : "avaliações"}
              </span>
            </p>
          </article>
          {data.itens.map((a) => (
            <article key={a.id} className="cartao">
              <p className="acoes">
                <Estrelas nota={a.nota} rotulo={false} />
                <span className="suave">{formatarDataHora(a.criado_em)}</span>
              </p>
              {a.comentario ? <p>{a.comentario}</p> : <p className="suave">Sem comentário.</p>}
              <p className="suave">Consulta de {formatarDataHora(a.consulta_inicio)}</p>
            </article>
          ))}
          {data.paginas > 1 && (
            <p className="acoes">
              <button className="secundario" disabled={pagina <= 1} onClick={() => setPagina(pagina - 1)}>
                Anterior
              </button>
              <span className="suave">
                Página {data.pagina} de {data.paginas}
              </span>
              <button className="secundario" disabled={pagina >= data.paginas} onClick={() => setPagina(pagina + 1)}>
                Próxima
              </button>
            </p>
          )}
        </>
      )}
    </section>
  );
}
