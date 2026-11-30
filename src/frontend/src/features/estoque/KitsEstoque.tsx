/** Kits de consumo clínico: criar e listar. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { ErroAdmin, Secao, useListaAdmin } from "@/features/clinicas/ListaAdmin";
import { listarKits, criarKit } from "./service";
import type { KitEstoqueIn, KitEstoqueOut, KitItemIn } from "./types";

type KitForm = Omit<KitEstoqueIn, "nome" | "unidade_id" | "itens"> & {
  nome: string;
  descricao: string;
  tipo_consulta_id: number | null;
  procedimento: string;
  unidade_id: number | null;
  itens: KitItemIn[];
};

const VAZIO: KitForm = {
  nome: "",
  descricao: "",
  tipo_consulta_id: null,
  procedimento: "",
  unidade_id: null,
  itens: [{ produto_id: 0, quantidade: 1, unidade_medida: "un" }],
};

export default function KitsEstoque() {
  const [filtroUnidade, setFiltroUnidade] = useState<number | null>(null);
  const lista = useListaAdmin<KitEstoqueOut>("estoque/kits");
  const queryClient = useQueryClient();
  const [form, setForm] = useState(VAZIO);
  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["estoque/kits"] });

  const criar = useMutation({
    mutationFn: () => criarKit(form),
    onSuccess: () => {
      setForm(VAZIO);
      return atualizar();
    },
  });

  const adicionarItem = () => setForm({ ...form, itens: [...form.itens, { produto_id: 0, quantidade: 1, unidade_medida: "un" }] });
  const removerItem = (idx: number) => setForm({ ...form, itens: form.itens.filter((_, i) => i !== idx) });

  return (
    <section>
      <h1>Kits de consumo clínico</h1>
      <div className="formulario linha">
        <label>
          Unidade
          <select value={filtroUnidade ?? ""} onChange={(e) => setFiltroUnidade(e.target.value === "" ? null : Number(e.target.value))}>
            <option value="">Todas</option>
          </select>
        </label>
      </div>
      {lista.controles}

      <Secao titulo="Novo kit">
        <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          criar.mutate();
        }}>
          <label>
            Nome
            <input value={form.nome} onChange={(e) => setForm({ ...form, nome: e.target.value })} required />
          </label>
          <label>
            Descrição
            <input value={form.descricao} onChange={(e) => setForm({ ...form, descricao: e.target.value })} />
          </label>
          <label>
            Tipo de consulta (id)
            <input type="number" min={0} value={form.tipo_consulta_id ?? 0} onChange={(e) => setForm({ ...form, tipo_consulta_id: Number(e.target.value) || null })} />
          </label>
          <label>
            Procedimento
            <input value={form.procedimento} onChange={(e) => setForm({ ...form, procedimento: e.target.value })} />
          </label>
          <label>
            Unidade (id)
            <input type="number" min={0} value={form.unidade_id ?? 0} onChange={(e) => setForm({ ...form, unidade_id: Number(e.target.value) || null })} />
          </label>
          <h3>Itens do kit</h3>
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
                Quantidade
                <input type="number" min={1} value={item.quantidade} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], quantidade: Number(e.target.value) || 1 };
                  setForm({ ...form, itens });
                }} required />
              </label>
              <label>
                Unidade de medida
                <input value={item.unidade_medida} onChange={(e) => {
                  const itens = [...form.itens];
                  itens[i] = { ...itens[i], unidade_medida: e.target.value };
                  setForm({ ...form, itens });
                }} />
              </label>
              <button type="button" onClick={() => removerItem(i)}>Remover</button>
            </div>
          ))}
          <button type="button" onClick={adicionarItem}>Adicionar item</button>
          <ErroAdmin erro={criar.error} />
          <button type="submit" disabled={criar.isPending}>Criar kit</button>
        </form>
      </Secao>

      <div className="tabela-rolagem">
        <table className="tabela">
          <thead>
            <tr>
              <th>ID</th>
              <th>Nome</th>
              <th>Procedimento</th>
              <th>Unidade</th>
              <th>Status</th>
              <th>Itens</th>
              <th>Criado em</th>
            </tr>
          </thead>
          <tbody>
            {lista.data?.itens
              .filter((k) => (filtroUnidade ? k.unidade_id === filtroUnidade : true))
              .map((k) => (
                <tr key={k.id}>
                  <td>{k.id}</td>
                  <td>{k.nome}</td>
                  <td>{k.procedimento}</td>
                  <td>{String(k.unidade_id ?? "—")}</td>
                  <td>{k.ativo ? <span className="badge">Ativo</span> : <span className="badge">Inativo</span>}</td>
                  <td>{k.itens.length}</td>
                  <td>{k.criado_em}</td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
      {lista.paginacao}
    </section>
  );
}
