/** Detalhe de um evento de saída (dados minimizados, sem dados clínicos sensíveis). */

import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Secao } from "@/features/clinicas/ListaAdmin";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import { obterEvento, type EventoSaidaOut } from "./service";

export default function EventoDetalhe() {
  const { id } = useParams<{ id?: string }>();
  const eventoId = id ? Number(id) : NaN;

  const consulta = useQuery({
    queryKey: ["integracoes-evento", eventoId],
    queryFn: () => obterEvento(eventoId),
    enabled: Number.isFinite(eventoId),
    retry: false,
  });

  const evento = consulta.data as EventoSaidaOut | undefined;

  return (
    <section>
      <h1>Detalhe do Evento</h1>
      {consulta.isLoading && <span className="suave"> carregando…</span>}
      {consulta.error && <p className="erro">{(consulta.error as Error).message}</p>}
      {!consulta.isLoading && !consulta.error && !evento && (
        <EstadoVazio titulo="Evento não encontrado" descricao="O evento solicitado não existe." />
      )}
      {!consulta.isLoading && !consulta.error && evento && (
        <>
          <Secao titulo="Dados do evento">
            <table className="tabela">
              <tbody>
                <tr><th>ID</th><td>{evento.id}</td></tr>
                <tr><th>Nome do evento</th><td>{evento.nome_evento}</td></tr>
                <tr><th>Versão do contrato</th><td>{evento.versao_contrato}</td></tr>
                <tr><th>Unidade</th><td>{String(evento.unidade_id ?? "—")}</td></tr>
                <tr><th>Tipo da entidade de origem</th><td>{evento.tipo_entidade_origem ?? "—"}</td></tr>
                <tr><th>ID da entidade de origem</th><td>{String(evento.entidade_origem_id ?? "—")}</td></tr>
                <tr><th>Correlação</th><td>{evento.correlacao_id ?? "—"}</td></tr>
                <tr><th>Causalidade</th><td>{evento.causalidade_id ?? "—"}</td></tr>
                <tr><th>Chave de idempotência</th><td>{evento.chave_idempotencia ?? "—"}</td></tr>
                <tr><th>Situação</th><td>{evento.situacao}</td></tr>
                <tr><th>Tentativas</th><td>{evento.tentativas}</td></tr>
                <tr><th>Ocorrido em</th><td>{evento.ocorrido_em}</td></tr>
                <tr><th>Processado em</th><td>{evento.processado_em ?? "—"}</td></tr>
                <tr><th>Criado em</th><td>{evento.criado_em}</td></tr>
                {evento.erro_tecnico && (
                  <tr><th>Erro técnico</th><td>{evento.erro_tecnico}</td></tr>
                )}
              </tbody>
            </table>
          </Secao>
          <Secao titulo="Dados (JSON)">
            <pre className="json">{JSON.stringify(evento.dados, null, 2)}</pre>
          </Secao>
          <Secao titulo="Metadados (JSON)">
            <pre className="json">{JSON.stringify(evento.metadados, null, 2)}</pre>
          </Secao>
        </>
      )}
    </section>
  );
}
