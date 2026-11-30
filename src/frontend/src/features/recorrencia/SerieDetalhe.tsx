import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useParams } from "react-router-dom";
import { api } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import { ErroAdmin } from "@/features/clinicas/ListaAdmin";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Modal from "@/shared/ui/Modal";
import Spinner from "@/shared/ui/Spinner";
import { type SerieDetalhe, type OcorrenciaResumo } from "./tipos";

type Props = { aoFechar?: () => void };

export default function SerieDetalhe({ aoFechar }: Props = {}) {
  const { serieId } = useParams();
  const serieIdNum = serieId ? Number(serieId) : 0;

  const queryClient = useQueryClient();
  const [editandoOcorrencia, setEditandoOcorrencia] = useState<OcorrenciaResumo | null>(null);
  const [editandoProximas, setEditandoProximas] = useState<boolean>(false);

  const { data: serie, isLoading, error } = useQuery({
    queryKey: ["recorrencia", "serie", serieIdNum],
    queryFn: () => api<SerieDetalhe>(`/recorrencia/series/${serieIdNum}`),
  });

  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["recorrencia", "series", serieIdNum] });

  const editarOcorrencia = useMutation({
    mutationFn: (dados: { consultaId: number; inicio: string }) =>
      api<{ id: number; status: string }>(
        `/recorrencia/ocorrencias/${dados.consultaId}`,
        { method: "PATCH", body: JSON.stringify({ inicio: dados.inicio }) },
      ),
    onSuccess: () => {
      setEditandoOcorrencia(null);
      atualizar();
    },
  });

  const cancelarOcorrencia = useMutation({
    mutationFn: (consultaId: number) =>
      api<{ id: number; status: string }>(
        `/recorrencia/ocorrencias/${consultaId}/cancelar`,
        { method: "POST" },
      ),
    onSuccess: atualizar,
  });

  const cancelarSerie = useMutation({
    mutationFn: () => api<SerieDetalhe>(`/recorrencia/series/${serieIdNum}/cancelar`, { method: "POST" }),
    onSuccess: () => {
      atualizar();
      aoFechar?.();
    },
  });

  const encerrarSerie = useMutation({
    mutationFn: () => api<SerieDetalhe>(`/recorrencia/series/${serieIdNum}/encerrar`, { method: "POST" }),
    onSuccess: () => {
      atualizar();
      aoFechar?.();
    },
  });

  if (isLoading) return <Spinner rotulo="Carregando série…" />;
  if (error) {
    return (
      <div>
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
        <button onClick={aoFechar}>Fechar</button>
      </div>
    );
  }
  if (!serie) return <EstadoVazio titulo="Série não encontrada." />;

  return (
    <article className="cartao">
      <h2>
        {serie.paciente_nome} — {serie.profissional_nome}
        <span className="suave">
          · {serie.unidade_nome} · {serie.tipo_consulta_nome}
        </span>
      </h2>
      <dl className="detalhes">
        <dt>Unidade</dt>
        <dd>{serie.unidade_nome}</dd>
        <dt>Tipo de consulta</dt>
        <dd>{serie.tipo_consulta_nome}</dd>
        <dt>Periodicidade</dt>
        <dd>{serie.periodicidade.charAt(0).toUpperCase() + serie.periodicidade.slice(1)}</dd>
        {serie.dias_semana && serie.dias_semana.length > 0 && (
          <>
            <dt>Dias da semana</dt>
            <dd>
              {serie.dias_semana
                .map((d) => {
                  const nomes = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"];
                  return nomes[d];
                })
                .join(", ")}
            </dd>
          </>
        )}
        <dt>Horário</dt>
        <dd>{serie.horario}</dd>
        <dt>Duração</dt>
        <dd>{serie.duracao_min} min</dd>
        <dt>Data inicial</dt>
        <dd>{serie.data_inicial}</dd>
        {serie.data_final && (
          <>
            <dt>Data final</dt>
            <dd>{serie.data_final}</dd>
          </>
        )}
        {serie.quantidade_sessoes && (
          <>
            <dt>Quantidade de sessões</dt>
            <dd>{serie.quantidade_sessoes}</dd>
          </>
        )}
        <dt>Situação</dt>
        <dd>{serie.ativa ? <span className="badge">Ativa</span> : <span className="badge">Encerrada</span>}</dd>
        {serie.observacao && (
          <>
            <dt>Observação</dt>
            <dd>{serie.observacao}</dd>
          </>
        )}
      </dl>

      <h3>Ocorrências ({serie.ocorrencias.length})</h3>
      {serie.ocorrencias.length === 0 && <EstadoVazio titulo="Nenhuma ocorrência gerada." />}
      <table className="tabela">
        <thead>
          <tr>
            <th>Sessão</th>
            <th>Data / horário</th>
            <th>Status</th>
            <th>Sala</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {serie.ocorrencias.map((o) => (
            <tr key={o.id}>
              <td>{o.numero_sessao}</td>
              <td>{formatarDataHora(o.inicio)}</td>
              <td>
                <span className={`status-${o.status}`}>{o.status}</span>
              </td>
              <td>{o.sala ? `${o.sala.nome} (${o.sala.codigo})` : "—"}</td>
              <td className="acoes">
                {o.status === "marcada" || o.status === "confirmada" ? (
                  <>
                    <button
                      className="secundario"
                      onClick={() => setEditandoOcorrencia(o)}
                    >
                      Editar
                    </button>
                    <button
                      className="secundario"
                      onClick={() => cancelarOcorrencia.mutate(o.id)}
                    >
                      Cancelar
                    </button>
                  </>
                ) : (
                  <span className="suave">—</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {editandoOcorrencia && (
        <Modal
          aberto
          titulo={`Editar ocorrência ${editandoOcorrencia.numero_sessao}`}
          aoFechar={() => setEditandoOcorrencia(null)}
          acoes={
            <>
              <button className="secundario" onClick={() => setEditandoOcorrencia(null)}>
                Cancelar
              </button>
              <button
                className="secundario"
                disabled={editarOcorrencia.isPending}
                onClick={() => {
                  const inicio = new Date(editandoOcorrencia.inicio);
                  inicio.setUTCMinutes(inicio.getUTCMinutes() + 30);
                  editarOcorrencia.mutate({
                    consultaId: editandoOcorrencia.id,
                    inicio: inicio.toISOString(),
                  });
                }}
              >
                Salvar
              </button>
            </>
          }
        >
          <label>
            Novo horário
            <input
              type="datetime-local"
              defaultValue={editandoOcorrencia.inicio.replace("Z", "")}
            />
          </label>
        </Modal>
      )}

      <div className="acoes">
        {serie.ativa && (
          <>
            <button
              className="secundario"
              onClick={() => cancelarSerie.mutate()}
              disabled={cancelarSerie.isPending}
            >
              Cancelar série
            </button>
            <button
              className="secundario"
              onClick={() => encerrarSerie.mutate()}
              disabled={encerrarSerie.isPending}
            >
              Encerrar série
            </button>
          </>
        )}
        {!serie.ativa && <span className="suave">Série encerrada.</span>}
      </div>

      <ErroAdmin erro={error} />
    </article>
  );
}
