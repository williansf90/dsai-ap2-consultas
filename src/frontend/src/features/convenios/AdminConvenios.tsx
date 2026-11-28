import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "@/shared/api";
import { ErroAdmin, Secao, useListaAdmin } from "@/features/clinicas/ListaAdmin";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";
import type { Convenio, ConvenioResumo } from "./tipos";

export default function AdminConvenios() {
  const lista = useListaAdmin<ConvenioResumo>("convenios");
  const queryClient = useQueryClient();
  const [form, setForm] = useState({ nome: "", codigo_ans: "" });
  const [selecionadoId, setSelecionadoId] = useState<number | null>(null);
  const [planoNome, setPlanoNome] = useState("");
  const [unidadeId, setUnidadeId] = useState("");
  const [profissionalId, setProfissionalId] = useState("");
  const atualizar = () => {
    queryClient.invalidateQueries({ queryKey: ["convenios"] });
    queryClient.invalidateQueries({ queryKey: ["convenio", String(selecionadoId)] });
    queryClient.invalidateQueries({ queryKey: ["unidades"] });
    queryClient.invalidateQueries({ queryKey: ["profissionais"] });
  };
  const criar = useMutation({
    mutationFn: () => api<Convenio>("/convenios", { method: "POST", body: JSON.stringify(form) }),
    onSuccess: () => {
      setForm({ nome: "", codigo_ans: "" });
      atualizar();
    },
  });
  const detalhe = useQuery({
    queryKey: ["convenio", String(selecionadoId)],
    queryFn: () => api<Convenio>(`/convenios/${selecionadoId}`),
    enabled: selecionadoId !== null,
  });
  const unidades = useQuery({
    queryKey: ["unidades"],
    queryFn: () => api<{ itens: { id: number; nome: string }[] }>("/unidades?pagina=1&ordem=nome"),
  });
  const profissionais = useQuery({
    queryKey: ["profissionais"],
    queryFn: () => api<{ itens: { id: number; nome: string }[] }>("/profissionais?pagina=1&ordem=nome"),
  });
  const criarPlano = useMutation({
    mutationFn: () =>
      api(`/convenios/${selecionadoId}/planos`, { method: "POST", body: JSON.stringify({ nome: planoNome }) }),
    onSuccess: () => {
      setPlanoNome("");
      atualizar();
    },
  });
  const associarUnidade = useMutation({
    mutationFn: () =>
      api(`/convenios/${selecionadoId}/unidades`, {
        method: "POST",
        body: JSON.stringify({ unidade_id: Number(unidadeId) }),
      }),
    onSuccess: () => {
      setUnidadeId("");
      atualizar();
    },
  });
  const desassociarUnidade = useMutation({
    mutationFn: (id: number) => api(`/convenios/${selecionadoId}/unidades/${id}`, { method: "DELETE" }),
    onSuccess: atualizar,
  });
  const associarProfissional = useMutation({
    mutationFn: () =>
      api(`/convenios/${selecionadoId}/profissionais`, {
        method: "POST",
        body: JSON.stringify({ profissional_id: Number(profissionalId) }),
      }),
    onSuccess: () => {
      setProfissionalId("");
      atualizar();
    },
  });
  const desassociarProfissional = useMutation({
    mutationFn: (id: number) => api(`/convenios/${selecionadoId}/profissionais/${id}`, { method: "DELETE" }),
    onSuccess: atualizar,
  });
  const alternarAtivo = useMutation({
    mutationFn: (convenio: Convenio) =>
      api(`/convenios/${convenio.id}`, { method: "PATCH", body: JSON.stringify({ ativo: !convenio.ativo }) }),
    onSuccess: atualizar,
  });

  return (
    <section>
      <h1>Convênios</h1>
      <Secao titulo="Cadastrados">
        {lista.controles}
        <div className="tabela-rolagem">
          <table className="tabela">
            <thead>
              <tr>
                <th>Nome</th>
                <th>ANS</th>
                <th>Situação</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {lista.data?.itens.map((c) => (
                <tr key={c.id}>
                  <td>{c.nome}</td>
                  <td>{c.codigo_ans}</td>
                  <td>{c.ativo ? <span className="badge">Ativo</span> : <span className="badge">Desativado</span>}</td>
                  <td className="acoes">
                    <button className="secundario" onClick={() => setSelecionadoId(c.id)}>
                      Gerenciar
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {lista.paginacao}
      </Secao>
      <Secao titulo="Novo convênio">
        <form
          className="formulario duas-colunas"
          onSubmit={(e: FormEvent) => {
            e.preventDefault();
            criar.mutate();
          }}
        >
          <label>
            Nome
            <input value={form.nome} onChange={(e) => setForm({ ...form, nome: e.target.value })} required />
          </label>
          <label>
            Código ANS (6 dígitos)
            <input
              value={form.codigo_ans}
              onChange={(e) => setForm({ ...form, codigo_ans: e.target.value.replace(/\D/g, "").slice(0, 6) })}
              inputMode="numeric"
              pattern="[0-9]{6}"
              required
            />
          </label>
          <ErroAdmin erro={criar.error} />
          <button type="submit">Cadastrar convênio</button>
        </form>
      </Secao>
      {selecionadoId !== null && (
        <Secao titulo="Gerenciar convênio">
          {detalhe.isLoading && <Spinner />}
          {detalhe.error && <p className="erro">{(detalhe.error as Error).message}</p>}
          {detalhe.data && (
            <>
              <p>
                <strong>{detalhe.data.nome}</strong> · ANS {detalhe.data.codigo_ans} ·{" "}
                {detalhe.data.ativo ? "ativo" : "desativado"}
                <button className="secundario" onClick={() => alternarAtivo.mutate(detalhe.data)}>
                  {detalhe.data.ativo ? "Desativar" : "Ativar"}
                </button>
              </p>
              <h3>Planos</h3>
              {detalhe.data.planos.length === 0 && <p className="suave">Nenhum plano cadastrado.</p>}
              <ul>
                {detalhe.data.planos.map((p) => (
                  <li key={p.id}>
                    {p.nome} {p.ativo ? "" : "· desativado"}
                  </li>
                ))}
              </ul>
              <ErroAdmin erro={criarPlano.error} />
              <form
                className="formulario linha"
                onSubmit={(e: FormEvent) => {
                  e.preventDefault();
                  criarPlano.mutate();
                }}
              >
                <label>
                  Nome do plano
                  <input value={planoNome} onChange={(e) => setPlanoNome(e.target.value)} required />
                </label>
                <button type="submit">Adicionar plano</button>
              </form>
              <h3>Unidades que aceitam</h3>
              <ul>
                {detalhe.data.unidades.map((u) => (
                  <li key={u.id}>
                    {u.nome}{" "}
                    <button className="secundario" onClick={() => desassociarUnidade.mutate(u.id)}>
                      Remover
                    </button>
                  </li>
                ))}
              </ul>
              <ErroAdmin erro={associarUnidade.error} />
              <form
                className="formulario linha"
                onSubmit={(e: FormEvent) => {
                  e.preventDefault();
                  associarUnidade.mutate();
                }}
              >
                <label>
                  Unidade
                  <select value={unidadeId} onChange={(e) => setUnidadeId(e.target.value)}>
                    <option value="">Escolha…</option>
                    {unidades.data?.itens
                      .filter((u) => !detalhe.data.unidades.some((v) => v.id === u.id))
                      .map((u) => (
                        <option key={u.id} value={u.id}>
                          {u.nome}
                        </option>
                      ))}
                  </select>
                </label>
                <button type="submit" disabled={!unidadeId}>
                  Associar
                </button>
              </form>
              <h3>Profissionais que aceitam</h3>
              <ul>
                {detalhe.data.profissionais.map((p) => (
                  <li key={p.id}>
                    {p.nome}{" "}
                    <button className="secundario" onClick={() => desassociarProfissional.mutate(p.id)}>
                      Remover
                    </button>
                  </li>
                ))}
              </ul>
              <ErroAdmin erro={associarProfissional.error} />
              <form
                className="formulario linha"
                onSubmit={(e: FormEvent) => {
                  e.preventDefault();
                  associarProfissional.mutate();
                }}
              >
                <label>
                  Profissional
                  <select value={profissionalId} onChange={(e) => setProfissionalId(e.target.value)}>
                    <option value="">Escolha…</option>
                    {profissionais.data?.itens
                      .filter((p) => !detalhe.data.profissionais.some((v) => v.id === p.id))
                      .map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.nome}
                        </option>
                      ))}
                  </select>
                </label>
                <button type="submit" disabled={!profissionalId}>
                  Associar
                </button>
              </form>
            </>
          )}
        </Secao>
      )}
    </section>
  );
}
