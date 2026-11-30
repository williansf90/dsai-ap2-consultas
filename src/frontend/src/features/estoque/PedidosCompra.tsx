/** Pedidos de compra: criar e listar. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { ErroAdmin, Secao, useListaAdmin } from "@/features/clinicas/ListaAdmin";
import { listarPedidos, criarPedido } from "./service";
import type { PedidoCompraIn, PedidoCompraOut } from "./types";

type PedidoForm = Omit<PedidoCompraIn, "fornecedor_id" | "unidade_destino_id" | "itens"> & {
  fornecedor_id: number;
  unidade_destino_id: number;
  desconto_centavos: number;
  frete_centavos: number;
  condicoes_pagamento: string;
  prazo_previsto: string;
  itens: Array<{ produto_id: number; quantidade_pedida: number; preco_unitario_centavos: number; desconto_centavos: number }>;
};

const VAZIO: PedidoForm = {
  fornecedor_id: 0,
  unidade_destino_id: 0,
  desconto_centavos: 0,
  frete_centavos: 0,
  condicoes_pagamento: "",
  prazo_previsto: "",
  itens: [{ produto_id: 0, quantidade_pedida: 1, preco_unitario_centavos: 0, desconto_centavos: 0 }],
};

export default function PedidosCompra() {
  const [filtroUnidade, setFiltroUnidade] = useState<number | null>(null);
  const [filtroStatus, setFiltroStatus] = useState("");
  const lista = useListaAdmin<PedidoCompraOut>("estoque/pedidos");
  const queryClient = useQueryClient();
  const [form, setForm] = useState(VAZIO);
  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["estoque/pedidos"] });

  const criar = useMutation({
    mutationFn: () => criarPedido(form),
    onSuccess: () => {
      setForm(VAZIO);
      return atualizar();
    },
  });

  const adicionarItem = () => setForm({ ...form, itens: [...form.itens, { produto_id: 0, quantidade_pedida: 1, preco_unitario_centavos: 0, desconto_centavos: 0 }] });
  const removerItem = (idx: number) => setForm({ ...form, itens: form.itens.filter((_, i) => i !== idx) });

  return (
    <section>
      <h1>Pedidos de compra</h1>
      <div className="formulario linha">
        <label>
          Unidade destino
          <select value={filtroUnidade ?? ""} onChange={(e) => setFiltroUnidade(e.target.value === "" ? null : Number(e.target.value))}>
            <option value="">Todas</option>
          </select>
        </label>
        <label>
          Status
          <select value={filtroStatus} onChange={(e) => setFiltroStatus(e.target.value)}>
            <option value="">Todos</option>
            <option value="rascunho">Rascunho</option>
            <option value="aprovado">Aprovado</option>
            <option value="enviado">Enviado</option>
            <option value="parcialmente_recebido">Parcialmente recebido</option>
            <option value="recebido">Recebido</option>
            <option value="cancelado">Cancelado</option>
          </select>
        </label>
      </div>
      {lista.controles}

      <Secao titulo="Novo pedido de compra">
        <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          criar.mutate();
        }}>
          <label>
            Fornecedor (id)
            <input type="number" min={0} value={form.fornecedor_id} onChange={(e) => setForm({ ...form, fornecedor_id: Number(e.target.value) || 0 })} required />
          </label>
          <label>
            Unidade destino (id)
            <input type="number" min={0} value={form.unidade_destino_id} onChange={(e) => setForm({ ...form, unidade_destino_id: Number(e.target.value) || 0 })} required />
          </label>
          {campoNumero("desconto_centavos", "Desconto (centavos)", form.desconto_centavos, (v) => setForm({ ...form, desconto_centavos: v }))}
          {campoNumero("frete_centavos", "Frete (centavos)", form.frete_centavos, (v) => setForm({ ...form, frete_centavos: v }))}
          <label>
            Condições de pagamento
            <input value={form.condicoes_pagamento} onChange={(e) => setForm({ ...form, condicoes_pagamento: e.target.value })} />
          </label>
          <label>
            Prazo previsto
            <input type="date" value={form.prazo_previsto} onChange={(e) => setForm({ ...form, prazo_previsto: e.target.value })} />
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
                Qtd pedida
                <input type="number" min={1} value={item.quantidade_pedida} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], quantidade_pedida: Number(e.target.value) || 1 };
                  setForm({ ...form, itens });
                }} required />
              </label>
              <label>
                Preço unitário (centavos)
                <input type="number" min={0} value={item.preco_unitario_centavos} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], preco_unitario_centavos: Number(e.target.value) || 0 };
                  setForm({ ...form, itens });
                }} required />
              </label>
              <label>
                Desconto (centavos)
                <input type="number" min={0} value={item.desconto_centavos} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], desconto_centavos: Number(e.target.value) || 0 };
                  setForm({ ...form, itens });
                }} />
              </label>
              <button type="button" onClick={() => removerItem(i)}>Remover</button>
            </div>
          ))}
          <button type="button" onClick={adicionarItem}>Adicionar item</button>
          <ErroAdmin erro={criar.error} />
          <button type="submit">Criar pedido</button>
        </form>
      </Secao>

      <div className="tabela-rolagem">
        <table className="tabela">
          <thead>
            <tr>
              <th>ID</th>
              <th>Fornecedor</th>
              <th>Unidade destino</th>
              <th>Responsável</th>
              <th>Status</th>
              <th>Total</th>
              <th>Itens</th>
              <th>Criado em</th>
            </tr>
          </thead>
          <tbody>
            {lista.data?.itens
              .filter((p) => (filtroUnidade ? p.unidade_destino_id === filtroUnidade : true))
              .filter((p) => (filtroStatus ? p.status === filtroStatus : true))
              .map((p) => (
                <tr key={p.id}>
                  <td>{p.id}</td>
                  <td>{p.fornecedor_nome}</td>
                  <td>{p.unidade_destino_nome}</td>
                  <td>{p.responsavel_nome}</td>
                  <td>{p.status}</td>
                  <td>{p.total_centavos / 100}</td>
                  <td>{p.itens.length}</td>
                  <td>{p.criado_em}</td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
      {lista.paginacao}
    </section>
  );
}

function campoNumero(nome: string, rotulo: string, valor: number, aoMudar: (v: number) => void) {
  return (
    <label>
      {rotulo}
      <input type="number" min={0} value={valor} onChange={(e) => aoMudar(Number(e.target.value) || 0)} />
    </label>
  );
}
