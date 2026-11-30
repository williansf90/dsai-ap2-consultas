/** Gerenciamento de webhooks: cadastro, edição, ativa/desativa, teste, entregas e reenvio. */

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  listarWebhooks,
  criarWebhook,
  editarWebhook,
  ativarWebhook,
  desativarWebhook,
  testarWebhook,
  listarEntregasWebhook,
  reenviarEntrega,
  type WebhookOut,
  type WebhookCreate,
  type WebhookUpdate,
} from "./service";
import { Secao } from "@/features/clinicas/ListaAdmin";
import EstadoVazio from "@/shared/ui/EstadoVazio";

function WebhookRow({ webhook, onAtivar, onDesativar, onEditar, onTestar, onEntregas }: any) {
  return (
    <tr key={webhook.id}>
      <td>{webhook.nome}</td>
      <td>{webhook.descricao ?? "—"}</td>
      <td>{webhook.url}</td>
      <td>{webhook.eventos.join(", ") || "—"}</td>
      <td>{String(webhook.unidade_id ?? "—")}</td>
      <td>{webhook.ativo ? "Ativo" : "Inativo"}</td>
      <td>{webhook.ultimo_envio_em ?? "—"}</td>
      <td>
        {webhook.ativo ? (
          <button onClick={() => onDesativar(webhook.id)} className="destructivo">
            Desativar
          </button>
        ) : (
          <button onClick={() => onAtivar(webhook.id)}>Ativar</button>
        )}
        <button onClick={() => onEditar(webhook)}>Editar</button>
        <button onClick={() => onTestar(webhook.id)}>Testar</button>
        <button onClick={() => onEntregas(webhook.id)}>Entregas</button>
      </td>
    </tr>
  );
}

export default function Webhooks() {
  const queryClient = useQueryClient();

  const consulta = useQuery({
    queryKey: ["integracoes-webhooks"],
    queryFn: () => listarWebhooks(),
    retry: false,
  });

  const [editando, setEditando] = useState<WebhookOut | null>(null);
  const [entregasAberta, setEntregasAberta] = useState<number | null>(null);
  const [entregas, setEntregas] = useState<WebhookOut["id"][]>([]);
  const [statusTeste, setStatusTeste] = useState<{ webhook_id: number; mensagem: string } | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  const webhooks = consulta.data ?? [];

  const criarMutacao = useMutation({
    mutationFn: criarWebhook,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integracoes-webhooks"] });
      setEditando(null);
    },
  });

  const editarMutacao = useMutation({
    mutationFn: ({ id, dados }: { id: number; dados: WebhookUpdate }) => editarWebhook(id, dados),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integracoes-webhooks"] });
      setEditando(null);
    },
  });

  const ativarMutacao = useMutation({
    mutationFn: ativarWebhook,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["integracoes-webhooks"] }),
  });

  const desativarMutacao = useMutation({
    mutationFn: desativarWebhook,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["integracoes-webhooks"] }),
  });

  const testarMutacao = useMutation({
    mutationFn: testarWebhook,
    onSuccess: (resultado) => {
      setStatusTeste(resultado);
      queryClient.invalidateQueries({ queryKey: ["integracoes-webhooks"] });
    },
  });

  const reenviarMutacao = useMutation({
    mutationFn: ({ webhookId, entregaId }: { webhookId: number; entregaId: number }) =>
      reenviarEntrega(webhookId, entregaId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integracoes-webhooks"] });
    },
  });

  const carregarEntregas = (webhookId: number) => {
    setEntregasAberta(webhookId);
    listarEntregasWebhook(webhookId).then((r) => {
      setEntregas((r as unknown as { id: number }[]).map((e) => e.id));
    });
  };

  return (
    <section>
      <h1>Webhooks</h1>
      <Secao titulo="Cadastrar webhook">
        {editando ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const dados: WebhookUpdate = {
                nome: (form.elements.namedItem("nome") as HTMLInputElement).value || undefined,
                descricao: (form.elements.namedItem("descricao") as HTMLInputElement).value || null,
                url: (form.elements.namedItem("url") as HTMLInputElement).value || undefined,
                eventos: Array.from(
                  (form.elements.namedItem("eventos") as HTMLSelectElement).selectedOptions,
                ).map((o) => o.value),
                ativo: (form.elements.namedItem("ativo") as HTMLInputElement).checked,
              };
              editarMutacao.mutate({ id: editando!.id, dados });
            }}
          >
            <div className="formulario linha">
              <label>
                Nome
                <input name="nome" defaultValue={editando.nome} required />
              </label>
              <label>
                Descrição
                <input name="descricao" defaultValue={editando.descricao ?? ""} />
              </label>
            </div>
            <div className="formulario linha">
              <label>
                URL
                <input name="url" defaultValue={editando.url} required />
              </label>
              <label>
                Ativo
                <input
                  name="ativo"
                  type="checkbox"
                  defaultChecked={editando.ativo}
                />
              </label>
            </div>
            <div className="formulario linha">
              <label>
                Eventos
                <select name="eventos" multiple size={5}>
                  <option value="appointment.created">appointment.created</option>
                  <option value="appointment.confirmed">appointment.confirmed</option>
                  <option value="appointment.cancelled">appointment.cancelled</option>
                  <option value="patient.created">patient.created</option>
                  <option value="payment.created">payment.created</option>
                </select>
              </label>
            </div>
            <div className="formulario linha">
              <button type="submit" disabled={editarMutacao.isPending}>
                Salvar alterações
              </button>
              <button
                type="button"
                onClick={() => setEditando(null)}
                className="secundario"
              >
                Cancelar
              </button>
            </div>
          </form>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const dados: WebhookCreate = {
                nome: (form.elements.namedItem("nome") as HTMLInputElement).value,
                descricao: (form.elements.namedItem("descricao") as HTMLInputElement).value || null,
                url: (form.elements.namedItem("url") as HTMLInputElement).value,
                eventos: Array.from(
                  (form.elements.namedItem("eventos") as HTMLSelectElement).selectedOptions,
                ).map((o) => o.value),
                unidade_id:
                  Number((form.elements.namedItem("unidade_id") as HTMLInputElement).value) || null,
              };
              criarMutacao.mutate(dados as any);
            }}
          >
            <div className="formulario linha">
              <label>
                Nome
                <input name="nome" required minLength={1} maxLength={120} />
              </label>
              <label>
                Descrição
                <input name="descricao" />
              </label>
            </div>
            <div className="formulario linha">
              <label>
                URL
                <input name="url" required />
              </label>
              <label>
                Unidade (id, opcional)
                <input name="unidade_id" type="number" min="1" />
              </label>
            </div>
            <div className="formulario linha">
              <label>
                Eventos
                <select name="eventos" multiple size={5}>
                  <option value="appointment.created">appointment.created</option>
                  <option value="appointment.confirmed">appointment.confirmed</option>
                  <option value="appointment.cancelled">appointment.cancelled</option>
                  <option value="patient.created">patient.created</option>
                  <option value="payment.created">payment.created</option>
                </select>
                <p className="suave">Selecione os eventos que devem disparar este webhook.</p>
              </label>
            </div>
            <div className="formulario linha">
              <button type="submit" disabled={criarMutacao.isPending}>
                {criarMutacao.isPending ? "Criando…" : "Cadastrar webhook"}
              </button>
            </div>
            {criarMutacao.error && (
              <div role="alert" className="erro">
                {(criarMutacao.error as Error).message}
              </div>
            )}
          </form>
        )}
      </Secao>

      <Secao titulo="Webhooks cadastrados">
        {consulta.isLoading && <span className="suave"> carregando…</span>}
        {consulta.error && <p className="erro">{(consulta.error as Error).message}</p>}
        {!consulta.isLoading && !consulta.error && webhooks.length === 0 && (
          <EstadoVazio
            titulo="Nenhum webhook cadastrado"
            descricao="Cadastre um webhook para receber eventos de integração."
          />
        )}
        {!consulta.isLoading && !consulta.error && webhooks.length > 0 && (
          <table className="tabela">
            <thead>
              <tr>
                <th>Nome</th>
                <th>Descrição</th>
                <th>URL</th>
                <th>Eventos</th>
                <th>Unidade</th>
                <th>Situação</th>
                <th>Último envio</th>
                <th>Ações</th>
              </tr>
            </thead>
            <tbody>
              {webhooks.map((w) => (
                <WebhookRow
                  key={w.id}
                  webhook={w}
                  onAtivar={(id: number) => ativarMutacao.mutate(id)}
                  onDesativar={(id: number) => desativarMutacao.mutate(id)}
                  onEditar={(w: WebhookOut) => setEditando(w)}
                  onTestar={(id: number) => testarMutacao.mutate(id)}
                  onEntregas={carregarEntregas}
                />
              ))}
            </tbody>
          </table>
        )}
      </Secao>

      {statusTeste && (
        <Secao titulo="Resultado do teste">
          <p>Webhook #{statusTeste.webhook_id}: {statusTeste.mensagem}</p>
          <button
            onClick={() => setStatusTeste(null)}
            className="secundario"
          >
            Fechar
          </button>
        </Secao>
      )}

      {entregasAberta !== null && (
        <Secao
          titulo={`Entregas do webhook #${entregasAberta}`}
        >
          {entregas.length === 0 && (
            <EstadoVazio titulo="Nenhuma entrega" descricao="Ainda não há entregas registradas para este webhook." />
          )}
          <button
            onClick={() => setEntregasAberta(null)}
            className="secundario"
          >
            Fechar
          </button>
        </Secao>
      )}

      {erro && <div role="alert" className="erro">{erro}</div>}
    </section>
  );
}
