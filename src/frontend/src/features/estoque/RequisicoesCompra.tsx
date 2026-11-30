/** Requisições de compra: criar, aprovar e rejeitar. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { ErroAdmin, Secao, useListaAdmin } from "@/features/clinicas/ListaAdmin";
import { listarRequisicoes, criarRequisicao, aprovarRequisicao, rejeitarRequisicao } from "./service";
import type { RequisicaoCompraIn, RequisicaoCompraOut } from "./types";

type RequisicaoForm = Omit<RequisicaoCompraIn, "unidade_id" | "justificativa" | "itens"> & {
  unidade_id: number;
  justificativa: string;
  prioridade: string;
  itens: Array<{ produto_id: number; quantidade: number; observacoes: string }>;
};

const VAZIO: RequisicaoForm = {
  unidade_id: 0,
  justificativa: "",
  prioridade: "media",
  itens: [{ produto_id: 0, quantidade: 1, observacoes: "" }],
};

export default function RequisicoesCompra() {
  const [filtroUnidade, setFiltroUnidade] = useState<number | null>(null);
  const [filtroStatus, setFiltroStatus] = useState("");
  const lista = useListaAdmin<RequisicaoCompraOut>("estoque/requisicoes");
  const queryClient = useQueryClient();
  const [form, setForm] = useState(VAZIO);
  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["estoque/requisicoes"] });

  const criar = useMutation({
    mutationFn: () => criarRequisicao(form),
    onSuccess: () => {
      setForm(VAZIO);
      return atualizar();
    },
  });

  const aprovar = useMutation({
    mutationFn: (id: number) => aprovarRequisicao(id),
    onSuccess: atualizar,
  });

  const rejeitar = useMutation({
    mutationFn: (id: number) => rejeitarRequisicao(id),
    onSuccess: atualizar,
  });

  const adicionarItem = () => setForm({ ...form, itens: [...form.itens, { produto_id: 0, quantidade: 1, observacoes: "" }] });
  const removerItem = (idx: number) => setForm({ ...form, itens: form.itens.filter((_, i) => i !== idx) });

  return (
    <section>
      <h1>Requisições de compra</h1>
      <div className="formulario linha">
        <label>
          Unidade
          <select value={filtroUnidade ?? ""} onChange={(e) => setFiltroUnidade(e.target.value === "" ? null : Number(e.target.value))}>
            <option value="">Todas</option>
          </select>
        </label>
        <label>
          Status
          <select value={filtroStatus} onChange={(e) => setFiltroStatus(e.target.value)}>
            <option value="">Todos</option>
            <option value="rascunho">Rascunho</option>
            <option value="enviado">Enviado</option>
            <option value="aprovacao">Aprovação</option>
            <option value="aprovada">Aprovada</option>
            <option value="rejeitada">Rejeitada</option>
          </select>
        </label>
      </div>
      {lista.controles}

      <Secao titulo="Nova requisição">
        <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          criar.mutate();
        }}>
          <label>
            Unidade (id)
            <input type="number" min={0} value={form.unidade_id} onChange={(e) => setForm({ ...form, unidade_id: Number(e.target.value) || 0 })} required />
          </label>
          <label>
            Justificativa
            <textarea value={form.justificativa} onChange={(e) => setForm({ ...form, justificativa: e.target.value })} required />
          </label>
          <label>
            Prioridade
            <select value={form.prioridade} onChange={(e) => setForm({ ...form, prioridade: e.target.value })}>
              <option value="baixa">Baixa</option>
              <option value="media">Média</option>
              <option value="alta">Alta</option>
            </select>
          </label>
          <h3>Itens</h3>
          {form.itens.map((item, i) => (
            <div key={i} className="formulario linha">
              <label>
                Produto (id)
                <input type="number" min={0} value={item.produto_id} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], produto_id: Number(e.target.value) || 0 };
                  setForm({ ...form, itens });
                }} required />
              </label>
              <label>
                Qtd
                <input type="number" min={1} value={item.quantidade} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], quantidade: Number(e.target.value) || 1 };
                  setForm({ ...form, itens });
                }} required />
              </label>
              <label>
                Observações
                <input value={item.observacoes} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], observacoes: e.target.value };
                  setForm({ ...form, itens });
                }} />
              </label>
              <button type="button" onClick={() => removerItem(i)}>Remover</button>
            </div>
          ))}
          <button type="button" onClick={adicionarItem}>Adicionar item</button>
          <ErroAdmin erro={criar.error} />
          <button type="submit">Criar requisição</button>
        </form>
      </Secao>

      <ErroAdmin erro={aprovar.error ?? rejeitar.error} />
      <div className="tabela-rolagem">
        <table className="tabela">
          <thead>
            <tr>
              <th>ID</th>
              <th>Unidade</th>
              <th>Responsável</th>
              <th>Prioridade</th>
              <th>Status</th>
              <th>Itens</th>
              <th>Criado em</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {lista.data?.itens
              .filter((r) => (filtroUnidade ? r.unidade_id === filtroUnidade : true))
              .filter((r) => (filtroStatus ? r.status === filtroStatus : true))
              .map((r) => (
                <tr key={r.id}>
                  <td>{r.id}</td>
                  <td>{r.unidade_nome}</td>
                  <td>{r.responsavel_nome}</td>
                  <td>{r.prioridade}</td>
                  <td>{r.status}</td>
                  <td>{r.itens.length}</td>
                  <td>{r.criado_em}</td>
                  <td>
                    {r.status === "enviado" || r.status === "aprovacao" ? (
                      <>
                        <button
                          className="secundario"
                          onClick={() => {
                            aprovar.mutate(r.id);
                          }}
                        >
                          Aprovar
                        </button>
                        <button
                          className="secundario"
                          onClick={() => {
                            rejeitar.mutate(r.id);
                          }}
                        >
                          Rejeitar
                        </button>
                      </>
                    ) : null}
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
      {lista.paginacao}
    </section>
  );
}
