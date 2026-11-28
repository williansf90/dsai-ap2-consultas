import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "@/shared/api";
import { formatarData } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";
import type { Carteirinha, Convenio, ConvenioResumo } from "./tipos";

export default function MeusConvenios() {
  const queryClient = useQueryClient();
  const [form, setForm] = useState({ convenio_id: "", plano_id: "", numero: "", validade: "" });
  const carteirinhas = useQuery({ queryKey: ["carteirinhas"], queryFn: () => api<Carteirinha[]>("/carteirinhas") });
  const convenios = useQuery({
    queryKey: ["convenios-todos"],
    queryFn: () => api<{ itens: ConvenioResumo[] }>("/convenios?pagina=1&ordem=nome"),
  });
  const convenioSel = useQuery({
    queryKey: ["convenio", form.convenio_id],
    queryFn: () => api<Convenio>(`/convenios/${form.convenio_id}`),
    enabled: form.convenio_id !== "",
  });
  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["carteirinhas"] });
  const criar = useMutation({
    mutationFn: () =>
      api<Carteirinha>("/carteirinhas", {
        method: "POST",
        body: JSON.stringify({
          convenio_id: Number(form.convenio_id),
          plano_id: Number(form.plano_id),
          numero: form.numero,
          validade: form.validade,
        }),
      }),
    onSuccess: () => {
      setForm({ convenio_id: "", plano_id: "", numero: "", validade: "" });
      atualizar();
    },
  });
  const desativar = useMutation({
    mutationFn: (id: number) => api(`/carteirinhas/${id}`, { method: "PATCH", body: JSON.stringify({ ativa: false }) }),
    onSuccess: atualizar,
  });

  return (
    <section>
      <h1>Meus convênios</h1>
      <article className="cartao">
        <h2>Minhas carteirinhas</h2>
        {carteirinhas.isLoading && <Spinner />}
        {carteirinhas.error && <p className="erro">{(carteirinhas.error as Error).message}</p>}
        {carteirinhas.data?.length === 0 && (
          <EstadoVazio titulo="Você ainda não cadastrou nenhuma carteirinha." />
        )}
        <ul>
          {carteirinhas.data?.map((c) => (
            <li key={c.id}>
              <strong>{c.convenio.nome}</strong> — {c.plano.nome} · nº {c.numero} · validade {formatarData(c.validade)}
              {c.ativa ? (
                <button className="secundario" onClick={() => desativar.mutate(c.id)}>
                  Desativar
                </button>
              ) : (
                <span className="badge">Desativada</span>
              )}
            </li>
          ))}
        </ul>
        {desativar.error && <p className="erro">{(desativar.error as Error).message}</p>}
      </article>
      <article className="cartao">
        <h2>Nova carteirinha</h2>
        <form
          className="formulario duas-colunas"
          onSubmit={(e: FormEvent) => {
            e.preventDefault();
            criar.mutate();
          }}
        >
          <label>
            Convênio
            <select
              value={form.convenio_id}
              onChange={(e) => setForm({ ...form, convenio_id: e.target.value, plano_id: "" })}
              required
            >
              <option value="">Escolha…</option>
              {convenios.data?.itens
                .filter((c) => c.ativo)
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.nome} (ANS {c.codigo_ans})
                  </option>
                ))}
            </select>
          </label>
          <label>
            Plano
            <select
              value={form.plano_id}
              onChange={(e) => setForm({ ...form, plano_id: e.target.value })}
              disabled={!convenioSel.data}
              required
            >
              <option value="">Escolha…</option>
              {convenioSel.data?.planos
                .filter((p) => p.ativo)
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.nome}
                  </option>
                ))}
            </select>
          </label>
          <label>
            Número
            <input
              value={form.numero}
              onChange={(e) => setForm({ ...form, numero: e.target.value })}
              maxLength={30}
              required
            />
          </label>
          <label>
            Validade
            <input
              type="date"
              value={form.validade}
              onChange={(e) => setForm({ ...form, validade: e.target.value })}
              required
            />
          </label>
          {criar.error && <p className="erro">{(criar.error as Error).message}</p>}
          <button type="submit" disabled={criar.isPending}>
            {criar.isPending ? "Cadastrando…" : "Cadastrar carteirinha"}
          </button>
        </form>
      </article>
    </section>
  );
}
