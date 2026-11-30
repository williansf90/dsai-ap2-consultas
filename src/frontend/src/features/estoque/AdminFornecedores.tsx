/** Cadastro, edição e listagem de fornecedores de insumos. */

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { ErroAdmin, Secao, useListaAdmin } from "@/features/clinicas/ListaAdmin";
import { listarFornecedores, criarFornecedor, editarFornecedor } from "./service";
import type { FornecedorEstoqueIn, FornecedorEstoqueOut, FornecedorEstoqueEdicao } from "./types";

type FornecedorForm = Omit<FornecedorEstoqueIn, "razao_social"> & {
  razao_social: string;
  nome_fantasia: string;
  cnpj: string;
  inscricao_estadual: string;
  contato: string;
  telefone: string;
  email: string;
  endereco: string;
  situacao_cadastral: string;
  observacoes: string;
  prazo_medio_entrega_dias: number;
  condicoes_comerciais: string;
};

const VAZIO: FornecedorForm = {
  razao_social: "",
  nome_fantasia: "",
  cnpj: "",
  inscricao_estadual: "",
  contato: "",
  telefone: "",
  email: "",
  endereco: "",
  situacao_cadastral: "",
  observacoes: "",
  prazo_medio_entrega_dias: 0,
  condicoes_comerciais: "",
};

export default function AdminFornecedores() {
  const lista = useListaAdmin<FornecedorEstoqueOut>("fornecedores");
  const queryClient = useQueryClient();
  const [form, setForm] = useState(VAZIO);
  const [editandoId, setEditandoId] = useState<number | null>(null);
  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["fornecedores"] });

  const criar = useMutation({
    mutationFn: () => criarFornecedor(form),
    onSuccess: () => {
      setForm(VAZIO);
      return atualizar();
    },
  });

  const editar = useMutation({
    mutationFn: () => {
      if (editandoId === null) throw new Error("nenhum fornecedor selecionado");
      return editarFornecedor(editandoId, form as unknown as FornecedorEstoqueEdicao);
    },
    onSuccess: () => {
      setForm(VAZIO);
      setEditandoId(null);
      return atualizar();
    },
  });

  const campo = (nome: keyof FornecedorForm, rotulo: string, tipo?: string) => (
    <label>
      {rotulo}
      <input type={tipo ?? "text"} value={String(form[nome] ?? "")} onChange={(e) => setForm({ ...form, [nome]: e.target.value })} />
    </label>
  );

  const numero = (nome: keyof FornecedorForm, rotulo: string) => (
    <label>
      {rotulo}
      <input type="number" min={0} value={String(form[nome] ?? 0)} onChange={(e) => setForm({ ...form, [nome]: Number(e.target.value) || 0 })} />
    </label>
  );

  return (
    <section>
      <h1>Fornecedores</h1>
      <Secao titulo={editandoId !== null ? "Editar fornecedor" : "Novo fornecedor"}>
        <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          if (editandoId !== null) editar.mutate(); else criar.mutate();
        }}>
          {campo("razao_social", "Razão social", "text")}
          {campo("nome_fantasia", "Nome fantasia")}
          {campo("cnpj", "CNPJ")}
          {campo("inscricao_estadual", "Inscrição estadual")}
          {campo("contato", "Contato")}
          {campo("telefone", "Telefone")}
          {campo("email", "E-mail", "email")}
          {campo("endereco", "Endereço")}
          {campo("situacao_cadastral", "Situação cadastral")}
          {campo("observacoes", "Observações")}
          {numero("prazo_medio_entrega_dias", "Prazo médio de entrega (dias)")}
          {campo("condicoes_comerciais", "Condições comerciais")}
          <ErroAdmin erro={editandoId === null ? criar.error : editar.error} />
          <button type="submit">{editandoId !== null ? "Salvar alterações" : "Cadastrar fornecedor"}</button>
          {editandoId !== null && (
            <button type="button" className="secundario" onClick={() => setEditandoId(null)}>
              Cancelar
            </button>
          )}
        </form>
      </Secao>
      {lista.controles}
      <div className="tabela-rolagem">
        <table className="tabela">
          <thead>
            <tr>
              <th>Razão social</th>
              <th>Nome fantasia</th>
              <th>CNPJ</th>
              <th>Telefone</th>
              <th>E-mail</th>
              <th>Prazo (dias)</th>
              <th>Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {lista.data?.itens.map((f) => (
              <tr key={f.id}>
                <td>{f.razao_social}</td>
                <td>{f.nome_fantasia}</td>
                <td>{f.cnpj ?? "—"}</td>
                <td>{f.telefone}</td>
                <td>{f.email}</td>
                <td>{f.prazo_medio_entrega_dias}</td>
                <td>{f.ativo ? <span className="badge">Ativo</span> : <span className="badge">Desativado</span>}</td>
                <td>
                  {f.ativo ? (
                    <>
                      <button className="secundario" onClick={() => {
                        setForm({
                          razao_social: f.razao_social,
                          nome_fantasia: f.nome_fantasia,
                          cnpj: f.cnpj ?? "",
                          inscricao_estadual: f.inscricao_estadual ?? "",
                          contato: f.contato,
                          telefone: f.telefone,
                          email: f.email,
                          endereco: f.endereco,
                          situacao_cadastral: f.situacao_cadastral,
                          observacoes: f.observacoes,
                          prazo_medio_entrega_dias: f.prazo_medio_entrega_dias,
                          condicoes_comerciais: f.condicoes_comerciais,
                        });
                        setEditandoId(f.id);
                      }}>
                        Editar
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
