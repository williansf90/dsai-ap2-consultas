/** Cadastro, edição, desativação e listagem de produtos/insumos de estoque. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "@/shared/api";
import { ErroAdmin, Secao, useListaAdmin } from "@/features/clinicas/ListaAdmin";
import Modal from "@/shared/ui/Modal";
import { listarProdutos, criarProduto, editarProduto, desativarProduto } from "./service";
import type { ProdutoEstoqueIn, ProdutoEstoqueOut, ProdutoEstoqueEdicao } from "./types";

type ProdutoForm = Omit<ProdutoEstoqueIn, "codigo_interno" | "nome" | "unidade_medida" | "unidade_compra"> & {
  codigo_interno: string;
  nome: string;
  descricao: string;
  unidade_medida: string;
  unidade_compra: string;
};

const VAZIO: ProdutoForm = {
  codigo_interno: "",
  codigo_barras: "",
  nome: "",
  descricao: "",
  categoria_id: null,
  fabricante: "",
  marca: "",
  unidade_medida: "un",
  unidade_compra: "un",
  fator_conversao: 1,
  estoque_minimo: 0,
  estoque_maximo: 0,
  ponto_reposicao: 0,
  controle_lote: false,
  controle_validade: false,
  armazenamento_especial: false,
  observacoes: "",
};

export default function AdminProdutos() {
  const lista = useListaAdmin<ProdutoEstoqueOut>("estoque/produtos");
  const queryClient = useQueryClient();
  const [form, setForm] = useState(VAZIO);
  const [editandoId, setEditandoId] = useState<number | null>(null);
  const [desativandoId, setDesativandoId] = useState<number | null>(null);
  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["produtos"] });

  const criar = useMutation({
    mutationFn: () => criarProduto(form),
    onSuccess: () => {
      setForm(VAZIO);
      return atualizar();
    },
  });

  const editar = useMutation({
    mutationFn: () => {
      if (editandoId === null) throw new Error("nenhum produto selecionado");
      return editarProduto(editandoId, form as unknown as ProdutoEstoqueEdicao);
    },
    onSuccess: () => {
      setForm(VAZIO);
      setEditandoId(null);
      return atualizar();
    },
  });

  const desativar = useMutation({
    mutationFn: (id: number) => desativarProduto(id),
    onSuccess: atualizar,
  });

  const campo = (nome: keyof ProdutoForm, rotulo: string, tipo?: string) => (
    <label>
      {rotulo}
      <input type={tipo ?? "text"} value={String(form[nome] ?? "")} onChange={(e) => setForm({ ...form, [nome]: e.target.value })} required />
    </label>
  );

  const numero = (nome: keyof ProdutoForm, rotulo: string) => (
    <label>
      {rotulo}
      <input type="number" min={0} value={String(form[nome] ?? 0)} onChange={(e) => setForm({ ...form, [nome]: Number(e.target.value) || 0 })} />
    </label>
  );

  const checkbox = (nome: keyof ProdutoForm, rotulo: string) => (
    <label className="linha">
      <input
        type="checkbox"
        checked={Boolean(form[nome])}
        onChange={(e) => setForm({ ...form, [nome]: e.target.checked })}
      />
      {rotulo}
    </label>
  );

  return (
    <section>
      <h1>Produtos / insumos</h1>
      <Secao titulo={editandoId !== null ? "Editar produto" : "Novo produto"}>
        <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          if (editandoId !== null) editar.mutate(); else criar.mutate();
        }}>
          {campo("codigo_interno", "Código interno")}
          {campo("codigo_barras", "Código de barras")}
          {campo("nome", "Nome")}
          {campo("descricao", "Descrição")}
          <label>
            Categoria (id)
            <input type="number" min={0} value={String(form.categoria_id ?? "")} onChange={(e) => setForm({ ...form, categoria_id: e.target.value === "" ? null : Number(e.target.value) })} />
          </label>
          {campo("fabricante", "Fabricante")}
          {campo("marca", "Marca")}
          {campo("unidade_medida", "Unidade de medida")}
          {campo("unidade_compra", "Unidade de compra")}
          {numero("fator_conversao", "Fator de conversão")}
          {numero("estoque_minimo", "Estoque mínimo")}
          {numero("estoque_maximo", "Estoque máximo")}
          {numero("ponto_reposicao", "Ponto de reposição")}
          {checkbox("controle_lote", "Controla lote")}
          {checkbox("controle_validade", "Controla validade")}
          {checkbox("armazenamento_especial", "Armazenamento especial")}
          {campo("observacoes", "Observações")}
          <ErroAdmin erro={editandoId === null ? criar.error : editar.error} />
          <button type="submit">{editandoId !== null ? "Salvar alterações" : "Cadastrar produto"}</button>
          {editandoId !== null && (
            <button type="button" className="secundario" onClick={() => setEditandoId(null)}>
              Cancelar
            </button>
          )}
        </form>
      </Secao>
      {lista.controles}
      <ErroAdmin erro={desativar.error} />
      <div className="tabela-rolagem">
        <table className="tabela">
          <thead>
            <tr>
              <th>Código</th>
              <th>Nome</th>
              <th>Categoria</th>
              <th>Und. medida</th>
              <th>Mín.</th>
              <th>Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {lista.data?.itens.map((p) => (
              <tr key={p.id}>
                <td>{p.codigo_interno}</td>
                <td>{p.nome}</td>
                <td>{p.categoria_nome ?? "—"}</td>
                <td>{p.unidade_medida}</td>
                <td>{p.estoque_minimo}</td>
                <td>{p.ativo ? <span className="badge">Ativo</span> : <span className="badge">Desativado</span>}</td>
                <td>
                  {p.ativo ? (
                    <>
                      <button className="secundario" onClick={() => {
                        setForm({
                          codigo_interno: p.codigo_interno,
                          codigo_barras: p.codigo_barras ?? "",
                          nome: p.nome,
                          descricao: p.descricao,
                          categoria_id: p.categoria_id,
                          fabricante: p.fabricante,
                          marca: p.marca,
                          unidade_medida: p.unidade_medida,
                          unidade_compra: p.unidade_compra,
                          fator_conversao: p.fator_conversao,
                          estoque_minimo: p.estoque_minimo,
                          estoque_maximo: p.estoque_maximo,
                          ponto_reposicao: p.ponto_reposicao,
                          controle_lote: p.controle_lote,
                          controle_validade: p.controle_validade,
                          armazenamento_especial: p.armazenamento_especial,
                          observacoes: p.observacoes,
                        });
                        setEditandoId(p.id);
                      }}>
                        Editar
                      </button>
                      <button onClick={() => setDesativandoId(p.id)}>Desativar</button>
                    </>
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {lista.paginacao}
      <Modal
        aberto={desativandoId !== null}
        titulo="Desativar produto"
        aoFechar={() => setDesativandoId(null)}
        acoes={
          <>
            <button className="secundario" onClick={() => setDesativandoId(null)}>
              Voltar
            </button>
            <button
              disabled={desativar.isPending}
              onClick={() => {
                if (desativandoId !== null) desativar.mutate(desativandoId);
                setDesativandoId(null);
              }}
            >
              Confirmar desativação
            </button>
          </>
        }
      >
        <p>Desativar este produto? Produtos com movimentação histórica não são excluídos, apenas desativados.</p>
      </Modal>
    </section>
  );
}
