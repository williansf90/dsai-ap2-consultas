import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Modal from "@/shared/ui/Modal";
import Spinner from "@/shared/ui/Spinner";
import InscricaoForm from "./InscricaoForm";
import { ROTULO_PERIODO, ROTULO_STATUS_INSCRICAO, type Inscricao } from "./tipos";

/** Lista de espera do paciente: formulário + inscrições com cancelamento. */
export default function MinhasInscricoes() {
  const queryClient = useQueryClient();
  const [cancelandoId, setCancelandoId] = useState<number | null>(null);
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
      {isLoading && <Spinner />}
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
      {data && data.length === 0 && <EstadoVazio titulo="Você ainda não tem inscrições na lista de espera." />}
      {data?.map((i) => (
        <article key={i.id} className="cartao cartao-inscricao">
          <p className="inscricao-topo">
            <strong>{i.especialidade.nome}</strong>
            <span className="badge">{ROTULO_STATUS_INSCRICAO[i.status] ?? i.status}</span>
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
              <button className="secundario" disabled={cancelar.isPending} onClick={() => setCancelandoId(i.id)}>
                Cancelar inscrição
              </button>
            </p>
          )}
        </article>
      ))}
      <Modal
        aberto={cancelandoId !== null}
        titulo="Cancelar inscrição"
        aoFechar={() => setCancelandoId(null)}
        acoes={
          <>
            <button className="secundario" onClick={() => setCancelandoId(null)}>
              Voltar
            </button>
            <button
              disabled={cancelar.isPending}
              onClick={() => {
                if (cancelandoId !== null) cancelar.mutate(cancelandoId);
                setCancelandoId(null);
              }}
            >
              Confirmar cancelamento
            </button>
          </>
        }
      >
        <p>Cancelar esta inscrição na lista de espera? Você deixará de receber oportunidades para os critérios escolhidos.</p>
      </Modal>
    </section>
  );
}
