/** Recebimento de compras: registrar recebimento integral/parcial com lotes, validades e custos. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { ErroAdmin, Secao } from "@/features/clinicas/ListaAdmin";
import { receberCompra } from "./service";
import type { RecebimentoCompraIn, RecebimentoItemIn } from "./types";

type RecebimentoForm = Omit<RecebimentoCompraIn, "pedido_id" | "itens"> & {
  pedido_id: number;
  documento_fiscal_referencia: string;
  observacoes: string;
  itens: RecebimentoItemIn[];
};

const VAZIO: RecebimentoForm = {
  pedido_id: 0,
  documento_fiscal_referencia: "",
  observacoes: "",
  itens: [{ pedido_item_id: 0, quantidade_recebida: 1, numero_lote: "", data_validade: "", custo_unitario_centavos: 0, status: "aceito" }],
};

export default function RecebimentosCompra() {
  const [form, setForm] = useState(VAZIO);
  const queryClient = useQueryClient();
  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["estoque/pedidos"] });

  const receber = useMutation({
    mutationFn: () => receberCompra(form),
    onSuccess: atualizar,
  });

  const adicionarItem = () => setForm({ ...form, itens: [...form.itens, { pedido_item_id: 0, quantidade_recebida: 1, numero_lote: "", data_validade: "", custo_unitario_centavos: 0, status: "aceito" }] });
  const removerItem = (idx: number) => setForm({ ...form, itens: form.itens.filter((_, i) => i !== idx) });

  return (
    <section>
      <h1>Recebimento de compras</h1>
      <Secao titulo="Novo recebimento">
        <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          receber.mutate();
        }}>
          <label>
            Pedido (id)
            <input type="number" min={0} value={form.pedido_id} onChange={(e) => setForm({ ...form, pedido_id: Number(e.target.value) || 0 })} required />
          </label>
          <label>
            Referência do documento fiscal
            <input value={form.documento_fiscal_referencia} onChange={(e) => setForm({ ...form, documento_fiscal_referencia: e.target.value })} />
          </label>
          <label>
            Observações
            <input value={form.observacoes} onChange={(e) => setForm({ ...form, observacoes: e.target.value })} />
          </label>
          <h3>Itens recebidos</h3>
          {form.itens.map((item, i) => (
            <div key={i} className="formulario linha">
              <label>
                Item do pedido (id)
                <input type="number" min={0} value={item.pedido_item_id} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], pedido_item_id: Number(e.target.value) || 0 };
                  setForm({ ...form, itens });
                }} required />
              </label>
              <label>
                Qtd recebida
                <input type="number" min={1} value={item.quantidade_recebida} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], quantidade_recebida: Number(e.target.value) || 1 };
                  setForm({ ...form, itens });
                }} required />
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
                Custo unitário (centavos)
                <input type="number" min={0} value={item.custo_unitario_centavos} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], custo_unitario_centavos: Number(e.target.value) || 0 };
                  setForm({ ...form, itens });
                }} required />
              </label>
              <button type="button" onClick={() => removerItem(i)}>Remover</button>
            </div>
          ))}
          <button type="button" onClick={adicionarItem}>Adicionar item recebido</button>
          <ErroAdmin erro={receber.error} />
          <button type="submit" disabled={receber.isPending}>Confirmar recebimento</button>
        </form>
      </Secao>
    </section>
  );
}
