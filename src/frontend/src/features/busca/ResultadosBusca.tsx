import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { Estrelas } from "@/features/avaliacoes/Estrelas";
import { api } from "@/shared/api";
import AvatarProfissional from "@/shared/AvatarProfissional";
import { formatarDataHora, formatarPreco } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Paginacao from "@/shared/ui/Paginacao";
import Spinner from "@/shared/ui/Spinner";
import FormularioBusca from "./FormularioBusca";
import { CAMPOS_FILTRO, type PaginaBusca } from "./tipos";

export default function ResultadosBusca() {
  const [params, setParams] = useSearchParams();
  const consulta = new URLSearchParams();
  for (const campo of [...CAMPOS_FILTRO, "pagina"]) {
    const valor = params.get(campo);
    if (valor) consulta.set(campo, valor);
  }
  const { data, isLoading, error } = useQuery({
    queryKey: ["busca", consulta.toString()],
    queryFn: () => api<PaginaBusca>(`/publico/profissionais?${consulta}`),
  });

  function trocar(campo: string, valor: string) {
    const novos = new URLSearchParams(params);
    if (valor) novos.set(campo, valor);
    else novos.delete(campo);
    if (campo !== "pagina") novos.delete("pagina");
    setParams(novos);
  }

  return (
    <section>
      <h1>Profissionais</h1>
      <FormularioBusca key={params.toString()} inicial={params} aoBuscar={setParams} />
      <div className="acoes">
        <label>
          Ordenar por
          <select value={params.get("ordem") ?? "proximo"} onChange={(e) => trocar("ordem", e.target.value)}>
            <option value="proximo">Próximo horário livre</option>
            <option value="preco">Menor preço</option>
          </select>
        </label>
        {data && <span className="suave">{data.total} profissional(is) encontrado(s)</span>}
      </div>
      {isLoading && <Spinner rotulo="Buscando…" />}
      {error && <p className="erro">{(error as Error).message}</p>}
      {data?.itens.map((p) => (
        <article key={p.id} className="cartao cartao-profissional">
          <div className="cartao-profissional-topo">
            <AvatarProfissional nome={p.nome} fotoUrl={p.foto_url} tamanho={56} />
            <div>
              <h2>
                <Link to={`/profissionais/${p.id}`}>{p.nome}</Link>
              </h2>
              <p className="suave">{p.especialidades.join(", ")}</p>
            </div>
          </div>
          <span className="cartao-profissional-nota">
            {p.nota_media !== null ? (
              <>
                <Estrelas nota={p.nota_media} />
                <strong>Nota {p.nota_media.toFixed(1)}</strong>
                <span className="suave">
                  ({p.total_avaliacoes} {p.total_avaliacoes === 1 ? "avaliação" : "avaliações"})
                </span>
              </>
            ) : (
              <span className="suave">Ainda sem avaliações</span>
            )}
          </span>
          <p className="suave">{p.unidades.join(" · ")}</p>
          {p.preco_centavos !== null && <p className="suave">A partir de {formatarPreco(p.preco_centavos)}</p>}
          {p.proximo_horario ? (
            <p className="sucesso">
              Próximo horário: {formatarDataHora(p.proximo_horario.inicio)} ({p.proximo_horario.unidade_nome})
            </p>
          ) : (
            <p className="suave">{p.aviso}</p>
          )}
          <Link className="botao" to={`/profissionais/${p.id}`}>
            Ver horários
          </Link>
        </article>
      ))}
      {data && data.itens.length === 0 && (
        <EstadoVazio
          titulo="Nenhum profissional encontrado com esses filtros."
          descricao="Tente mudar a especialidade, a unidade ou a data."
        />
      )}
      {data && <Paginacao pagina={data.pagina} paginas={data.paginas} aoMudar={(p) => trocar("pagina", String(p))} />}
    </section>
  );
}
