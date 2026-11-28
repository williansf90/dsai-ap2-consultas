import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Estrelas } from "@/features/avaliacoes/Estrelas";
import { api } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";
import type { Painel, RealizadasPorDia } from "./tipos";

/** Percentual com vírgula decimal; "—" quando o indicador não tem denominador. */
function taxa(valor: number | null): string {
  if (valor === null) return "—";
  return `${valor.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;
}

/** Dia curto (dd/mm) para o eixo do gráfico. */
function diaCurto(data: string): string {
  return `${data.slice(8, 10)}/${data.slice(5, 7)}`;
}

/** Gráfico de barras em CSS (mesma solução da página de relatórios). */
function GraficoRealizadas({ dias }: { dias: RealizadasPorDia[] }) {
  const maximo = Math.max(1, ...dias.map((d) => d.realizadas));
  return (
    <div className="grafico" role="img" aria-label="Evolução diária das consultas realizadas">
      <div className="grafico-barras">
        {dias.map((dia) => (
          <div key={dia.data} className="grafico-coluna" title={`${dia.data}: ${dia.realizadas} realizada(s)`}>
            <span className="grafico-valor">{dia.realizadas}</span>
            <div
              className="grafico-barra"
              style={{ height: `${(dia.realizadas / maximo) * 100}%` }}
              aria-hidden="true"
            />
            <span className="grafico-rotulo">{diaCurto(dia.data)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

/** Painel do profissional: indicadores dos últimos 30 dias, evolução e avaliações. */
export default function MeuPainel() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["painel-profissional"],
    queryFn: () => api<Painel>("/painel-profissional"),
  });
  const ind = data?.indicadores;
  const semDados = Boolean(data && data.indicadores.total === 0 && data.indicadores.total_avaliacoes === 0);

  return (
    <section>
      <h1>Meu painel</h1>
      <p className="suave">
        {data ? `Olá, ${data.nome}. Resumo dos últimos 30 dias de atendimento.` : "Resumo dos últimos 30 dias de atendimento."}
      </p>

      <p className="acoes">
        <Link className="botao" to="/profissional/agenda">
          Minha agenda
        </Link>
        <Link className="botao-secundario" to="/profissional/disponibilidade">
          Disponibilidade
        </Link>
      </p>

      {isLoading && <Spinner />}
      {error && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}

      {ind && (
        <>
          <ul className="indicadores-grade">
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Total de consultas</span>
              <strong className="indicador-valor">{ind.total}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Realizadas</span>
              <strong className="indicador-valor">{ind.realizadas}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Canceladas</span>
              <strong className="indicador-valor">{ind.canceladas}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Faltas</span>
              <strong className="indicador-valor">{ind.faltas}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Taxa de comparecimento</span>
              <strong className="indicador-valor">{taxa(ind.taxa_comparecimento)}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Nota média</span>
              <strong className="indicador-valor">{ind.nota_media !== null ? ind.nota_media.toFixed(1) : "—"}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Avaliações</span>
              <strong className="indicador-valor">{ind.total_avaliacoes}</strong>
            </li>
          </ul>

          {semDados ? (
            <EstadoVazio titulo="Nenhum atendimento nos últimos 30 dias." />
          ) : (
            <>
              <h2>Evolução diária</h2>
              <GraficoRealizadas dias={data.por_dia} />
              <h2>Avaliações recentes</h2>
              {data.avaliacoes_recentes.length === 0 ? (
                <p className="suave">Você ainda não recebeu avaliações.</p>
              ) : (
                data.avaliacoes_recentes.map((a) => (
                  <article key={a.id} className="cartao">
                    <p className="acoes">
                      <Estrelas nota={a.nota} rotulo={false} />
                      <span className="suave">{formatarDataHora(a.criado_em)}</span>
                    </p>
                    {a.comentario ? <p>{a.comentario}</p> : <p className="suave">Sem comentário.</p>}
                  </article>
                ))
              )}
            </>
          )}
        </>
      )}
    </section>
  );
}
