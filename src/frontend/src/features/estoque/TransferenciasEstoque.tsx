/** Transferências entre unidades: solicitar e listar. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { ErroAdmin, Secao, useListaAdmin } from "@/features/clinicas/ListaAdmin";
import { criarTransferencia } from "./service";
import type { TransferenciaEstoqueIn, TransferenciaItemIn } from "./types";

type TransferenciaForm = Omit<TransferenciaEstoqueIn, "unidade_origem_id" | "unidade_destino_id" | "itens"> & {
  unidade_origem_id: number;
  unidade_destino_id: number;
  itens: TransferenciaItemIn[];
};

const VAZIO: TransferenciaForm = {
  unidade_origem_id: 0,
  unidade_destino_id: 0,
  itens: [{ produto_id: 0, quantidade: 1, numero_lote: "", data_validade: "" }],
};

export default function TransferenciasEstoque() {
  const [form, setForm] = useState(VAZIO);
  const queryClient = useQueryClient();
  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["estoque/transferencias"] });

  const criar = useMutation({
    mutationFn: () => criarTransferencia(form),
    onSuccess: () => {
      setForm(VAZIO);
      return atualizar();
    },
  });

  const adicionarItem = () => setForm({ ...form, itens: [...form.itens, { produto_id: 0, quantidade: 1, numero_lote: "", data_validade: "" }] });
  const removerItem = (idx: number) => setForm({ ...form, itens: form.itens.filter((_, i) => i !== idx) });

  return (
    <section>
      <h1>Transferências entre unidades</h1>
      <Secao titulo="Nova transferência">
        <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          criar.mutate();
        }}>
          <label>
            Unidade origem (id)
            <input type="number" min={0} value={form.unidade_origem_id} onChange={(e) => setForm({ ...form, unidade_origem_id: Number(e.target.value) || 0 })} required />
          </label>
          <label>
            Unidade destino (id)
            <input type="number" min={0} value={form.unidade_destino_id} onChange={(e) => setForm({ ...form, unidade_destino_id: Number(e.target.value) || 0 })} required />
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
                Lote (id)
                <input type="number" min={0} value={item.lote_id ?? 0} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], lote_id: Number(e.target.value) || null };
                  setForm({ ...form, itens });
                }} />
              </label>
              <label>
                Número do lote
                <input value={item.numero_lote} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], numero_lote: e.target.value };
                  setForm({ ...form, itens });
                }} />
              </label>
              <label>
                Validade
                <input type="date" value={item.data_validade ?? ""} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], data_validade: e.target.value };
                  setForm({ ...form, itens });
                }} />
              </label>
              <label>
                Quantidade
                <input type="number" min={1} value={item.quantidade} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], quantidade: Number(e.target.value) || 1 };
                  setForm({ ...form, itens });
                }} required />
              </label>
              <button type="button" onClick={() => removerItem(i)}>Remover</button>
            </div>
          ))}
          <button type="button" onClick={adicionarItem}>Adicionar item</button>
          <ErroAdmin erro={criar.error} />
          <button type="submit" disabled={criar.isPending}>Solicitar transferência</button>
        </form>
      </Secao>
    </section>
  );
}
