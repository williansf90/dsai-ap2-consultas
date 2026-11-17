import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import InscricaoForm from "./InscricaoForm";
import { ROTULO_PERIODO, ROTULO_STATUS_INSCRICAO, type Inscricao } from "./tipos";

/** Lista de espera do paciente: formulário + inscrições com cancelamento. */
export default function MinhasInscricoes() {
  const queryClient = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["minhas-inscricoes"],
    queryFn: () => api<Inscricao[]>("/espera/inscricoes"),
  });
  const cancelar = useMutation({
    mutationFn: (id: number) => api(`/espera/inscricoes/${id}/cancelar`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["minhas-inscricoes"] }),
  });

  return (
    <section>
      <h1>Lista de espera</h1>
      <InscricaoForm aoCriar={() => queryClient.invalidateQueries({ queryKey: ["minhas-inscricoes"] })} />
      <h2>Minhas inscrições</h2>
      {isLoading && <p className="suave">Carregando…</p>}
      {error && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}
      {cancelar.error && (
        <p role="alert" className="erro">
          {(cancelar.error as Error).message}
        </p>
      )}
      {data && data.length === 0 && (
        <p className="suave">Você ainda não tem inscrições na lista de espera.</p>
      )}
      {data?.map((i) => (
        <article key={i.id} className="cartao">
          <p className="acoes">
            <strong>{i.especialidade.nome}</strong>
            <span className="suave">{ROTULO_STATUS_INSCRICAO[i.status] ?? i.status}</span>
          </p>
          <p>
            {i.tipo_consulta ? i.tipo_consulta.nome : "Qualquer tipo compatível"} ·{" "}
            {i.profissional ? i.profissional.nome : "Qualquer profissional compatível"} ·{" "}
            {i.unidade ? i.unidade.nome : "Qualquer unidade compatível"}
          </p>
          <p className="suave">
            De {i.data_inicio} a {i.data_fim} · {i.periodo ? ROTULO_PERIODO[i.periodo] ?? i.periodo : "Qualquer período"} ·{" "}
            inscrita em {formatarDataHora(i.criado_em)}
          </p>
          {i.status === "ativa" && (
            <p className="acoes">
              <button
                className="secundario"
                disabled={cancelar.isPending}
                onClick={() => {
                  if (window.confirm("Cancelar esta inscrição?")) cancelar.mutate(i.id);
                }}
              >
                Cancelar inscrição
              </button>
            </p>
          )}
        </article>
      ))}
    </section>
  );
}
