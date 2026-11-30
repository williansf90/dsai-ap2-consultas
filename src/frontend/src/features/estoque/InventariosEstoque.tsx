/** Inventário físico: abrir contagem por unidade. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { ErroAdmin, Secao } from "@/features/clinicas/ListaAdmin";
import { abrirInventario } from "./service";
import type { InventarioFisicoIn, InventarioItemIn } from "./types";

type InventarioForm = Omit<InventarioFisicoIn, "unidade_id" | "itens"> & {
  unidade_id: number;
  observacoes: string;
  itens: InventarioItemIn[];
};

const VAZIO: InventarioForm = {
  unidade_id: 0,
  observacoes: "",
  itens: [{ produto_id: 0, quantidade_contada: 0 }],
};

export default function InventariosEstoque() {
  const [form, setForm] = useState(VAZIO);
  const queryClient = useQueryClient();
  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["estoque/inventarios"] });

  const abrir = useMutation({
    mutationFn: () => abrirInventario(form),
    onSuccess: () => {
      setForm(VAZIO);
      return atualizar();
    },
  });

  const adicionarItem = () => setForm({ ...form, itens: [...form.itens, { produto_id: 0, quantidade_contada: 0 }] });
  const removerItem = (idx: number) => setForm({ ...form, itens: form.itens.filter((_, i) => i !== idx) });

  return (
    <section>
      <h1>Inventário físico</h1>
      <Secao titulo="Abrir inventário">
        <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          abrir.mutate();
        }}>
          <label>
            Unidade (id)
            <input type="number" min={0} value={form.unidade_id} onChange={(e) => setForm({ ...form, unidade_id: Number(e.target.value) || 0 })} required />
          </label>
          <label>
            Observações
            <input value={form.observacoes} onChange={(e) => setForm({ ...form, observacoes: e.target.value })} />
          </label>
          <h3>Contagem de produtos</h3>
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
                Quantidade contada
                <input type="number" min={0} value={item.quantidade_contada} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], quantidade_contada: Number(e.target.value) || 0 };
                  setForm({ ...form, itens });
                }} required />
              </label>
              <button type="button" onClick={() => removerItem(i)}>Remover</button>
            </div>
          ))}
          <button type="button" onClick={adicionarItem}>Adicionar produto contado</button>
          <ErroAdmin erro={abrir.error} />
          <button type="submit" disabled={abrir.isPending}>Abrir inventário</button>
        </form>
      </Secao>
    </section>
  );
}
