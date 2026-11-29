import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "@/shared/api";
import { diaLocal, formatarHora } from "@/shared/datas";
import { ErroAdmin } from "@/features/clinicas/ListaAdmin";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Modal from "@/shared/ui/Modal";
import Paginacao from "@/shared/ui/Paginacao";
import Spinner from "@/shared/ui/Spinner";
import { ROTULO_TIPO_SALA, TIPOS_SALA, type OcupacaoItem, type Sala } from "./tipos";

type Pagina<T> = { itens: T[]; total: number; pagina: number; paginas: number };
type Unidade = { id: number; nome: string; endereco: string };

/** Gestão de salas (admin) e ocupação diária (admin e recepção vinculada). */
export default function Salas({ gerencia }: { gerencia: boolean }) {
  const queryClient = useQueryClient();
  const [unidadeId, setUnidadeId] = useState("");
  const [tipo, setTipo] = useState("");
  const [q, setQ] = useState("");
  const [pagina, setPagina] = useState(1);
  const [form, setForm] = useState({ unidade_id: "", nome: "", codigo: "", tipo: "consultorio" });
  const [editando, setEditando] = useState<Sala | null>(null);
  const [desativando, setDesativando] = useState<Sala | null>(null);
  const [dia, setDia] = useState(() => diaLocal(new Date().toISOString()));
  const [ocupUnidade, setOcupUnidade] = useState("");
  const [ocupTipo, setOcupTipo] = useState("");

  const { data: unidades } = useQuery({
    queryKey: ["salas", "unidades"],
    queryFn: () =>
      gerencia
        ? api<{ unidades: Unidade[] }>("/publico/filtros").then((r) => r.unidades)
        : api<Unidade[]>(`/fila/unidades`),
  });

  const params = new URLSearchParams({
    pagina: String(pagina),
    ...(unidadeId ? { unidade_id: unidadeId } : {}),
    ...(tipo ? { tipo } : {}),
    ...(q ? { q } : {}),
  });
  const { data: lista, isLoading, error } = useQuery({
    queryKey: ["salas", params.toString()],
    queryFn: () => api<Pagina<Sala>>(`/salas?${params}`),
  });

  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["salas"] });
  const salvar = useMutation({
    mutationFn: (dados: { unidade_id?: number; nome: string; codigo: string; tipo: string }) =>
      api<Sala>(`/salas${editando ? `/${editando.id}` : ""}`, {
        method: editando ? "PATCH" : "POST",
        body: JSON.stringify(dados),
      }),
    onSuccess: () => {
      setForm({ unidade_id: "", nome: "", codigo: "", tipo: "consultorio" });
      setEditando(null);
      return atualizar();
    },
  });
  const mudarAtiva = useMutation({
    mutationFn: (sala: Sala) =>
      api<Sala>(`/salas/${sala.id}/${sala.ativa ? "desativar" : "reativar"}`, { method: "POST" }),
    onSuccess: atualizar,
  });

  const ocupacao = useQuery({
    queryKey: ["salas", "ocupacao", ocupUnidade, dia, ocupTipo],
    queryFn: () =>
      api<OcupacaoItem[]>(
        `/salas/ocupacao?unidade_id=${ocupUnidade}&data=${dia}${ocupTipo ? `&tipo=${ocupTipo}` : ""}`,
      ),
    enabled: ocupUnidade !== "",
  });

  const selectUnidade = (valor: string, aoMudar: (v: string) => void, rotulo: string) => (
    <label>
      {rotulo}
      <select value={valor} onChange={(e) => aoMudar(e.target.value)}>
        <option value="">Todas</option>
        {(unidades ?? []).map((u) => (
          <option key={u.id} value={u.id}>
            {u.nome}
          </option>
        ))}
      </select>
    </label>
  );
  const selectTipo = (valor: string, aoMudar: (v: string) => void, rotulo: string) => (
    <label>
      {rotulo}
      <select value={valor} onChange={(e) => aoMudar(e.target.value)}>
        <option value="">Todos</option>
        {TIPOS_SALA.map((t) => (
          <option key={t} value={t}>
            {ROTULO_TIPO_SALA[t]}
          </option>
        ))}
      </select>
    </label>
  );

  const porSala = new Map<string, OcupacaoItem[]>();
  for (const item of ocupacao.data ?? []) {
    const chave = `${item.sala.nome} (${item.sala.codigo})`;
    porSala.set(chave, [...(porSala.get(chave) ?? []), item]);
  }

  return (
    <section>
      <h1>Salas e recursos</h1>
      {gerencia && (
        <article className="cartao">
          <h2>{editando ? `Editar ${editando.nome}` : "Nova sala"}</h2>
          <form
            className="formulario duas-colunas"
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              salvar.mutate(
                editando
                  ? { nome: form.nome, codigo: form.codigo, tipo: form.tipo }
                  : { ...form, unidade_id: Number(form.unidade_id) },
              );
            }}
          >
            <label>
              Unidade
              <select
                required
                disabled={editando !== null}
                value={editando ? String(editando.unidade_id) : form.unidade_id}
                onChange={(e) => setForm({ ...form, unidade_id: e.target.value })}
              >
                <option value="">Escolha</option>
                {(unidades ?? []).map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.nome}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Nome
              <input
                required
                value={form.nome}
                onChange={(e) => setForm({ ...form, nome: e.target.value })}
                placeholder="Consultório 1"
              />
            </label>
            <label>
              Código
              <input
                required
                value={form.codigo}
                onChange={(e) => setForm({ ...form, codigo: e.target.value })}
                placeholder="C1"
              />
            </label>
            {selectTipo(form.tipo, (v) => setForm({ ...form, tipo: v }), "Tipo")}
            <ErroAdmin erro={salvar.error} />
            <span className="acoes">
              {editando && (
                <button
                  type="button"
                  className="secundario"
                  onClick={() => {
                    setEditando(null);
                    setForm({ unidade_id: "", nome: "", codigo: "", tipo: "consultorio" });
                  }}
                >
                  Cancelar edição
                </button>
              )}
              <button type="submit" disabled={salvar.isPending}>
                {editando ? "Salvar alterações" : "Cadastrar sala"}
              </button>
            </span>
          </form>
        </article>
      )}

      <article className="cartao">
        <h2>Ocupação do dia</h2>
        <div className="formulario linha">
          <label>
            Unidade
            <select value={ocupUnidade} onChange={(e) => setOcupUnidade(e.target.value)}>
              <option value="">Escolha</option>
              {(unidades ?? []).map((u) => (
                <option key={u.id} value={u.id}>
                  {u.nome}
                </option>
              ))}
            </select>
          </label>
          <input type="date" aria-label="Data" value={dia} onChange={(e) => e.target.value && setDia(e.target.value)} />
          {selectTipo(ocupTipo, setOcupTipo, "Tipo de sala")}
        </div>
        {ocupacao.error && (
          <p role="alert" className="erro">
            {(ocupacao.error as Error).message}
          </p>
        )}
        {ocupacao.isLoading && <Spinner />}
        {ocupacao.data && ocupacao.data.length === 0 && !ocupacao.isLoading && (
          <EstadoVazio titulo="Nenhuma consulta com sala neste dia." />
        )}
        {[...porSala.entries()].map(([sala, itens]) => (
          <div key={sala} className="cartao-interno">
            <h3>{sala}</h3>
            <ul>
              {itens.map((item) => (
                <li key={item.consulta_id}>
                  <strong>
                    {formatarHora(item.inicio)}–{formatarHora(item.fim)}
                  </strong>{" "}
                  <span>{item.paciente.nome}</span>
                  <span className="suave">
                    {" "}
                    · {item.profissional.nome} · {item.tipo_consulta.nome}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </article>

      <article className="cartao">
        <h2>{gerencia ? "Salas cadastradas" : "Salas das unidades vinculadas"}</h2>
        <div className="formulario linha">
          {selectUnidade(unidadeId, (v) => { setUnidadeId(v); setPagina(1); }, "Unidade")}
          {selectTipo(tipo, (v) => { setTipo(v); setPagina(1); }, "Tipo")}
          <label>
            Filtrar
            <input
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setPagina(1);
              }}
              placeholder="Nome ou código"
            />
          </label>
        </div>
        <ErroAdmin erro={mudarAtiva.error} />
        {isLoading && <Spinner />}
        {error && (
          <p role="alert" className="erro">
            {(error as Error).message}
          </p>
        )}
        {lista && lista.itens.length === 0 && !isLoading && (
          <EstadoVazio titulo="Nenhuma sala encontrada." />
        )}
        {lista && lista.itens.length > 0 && (
          <>
            <div className="tabela-rolagem">
              <table className="tabela">
                <thead>
                  <tr>
                    <th>Nome</th>
                    <th>Código</th>
                    <th>Tipo</th>
                    <th>Unidade</th>
                    <th>Situação</th>
                    {gerencia && <th />}
                  </tr>
                </thead>
                <tbody>
                  {lista.itens.map((s) => (
                    <tr key={s.id}>
                      <td>{s.nome}</td>
                      <td>{s.codigo}</td>
                      <td>{ROTULO_TIPO_SALA[s.tipo] ?? s.tipo}</td>
                      <td>{s.unidade.nome}</td>
                      <td>{s.ativa ? <span className="badge">Ativa</span> : <span className="badge">Desativada</span>}</td>
                      {gerencia && (
                        <td className="acoes">
                          <button
                            className="secundario"
                            onClick={() => {
                              setEditando(s);
                              setForm({ unidade_id: String(s.unidade_id), nome: s.nome, codigo: s.codigo, tipo: s.tipo });
                            }}
                          >
                            Editar
                          </button>
                          <button className="secundario" onClick={() => setDesativando(s)}>
                            {s.ativa ? "Desativar" : "Reativar"}
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Paginacao
              pagina={lista.pagina}
              paginas={lista.paginas}
              resumo={`Página ${lista.pagina} de ${lista.paginas} · ${lista.total} sala(s)`}
              aoMudar={setPagina}
            />
          </>
        )}
      </article>

      <Modal
        aberto={desativando !== null}
        titulo={`${desativando?.ativa ? "Desativar" : "Reativar"} sala`}
        aoFechar={() => setDesativando(null)}
        acoes={
          <>
            <button className="secundario" onClick={() => setDesativando(null)}>
              Voltar
            </button>
            <button
              disabled={mudarAtiva.isPending}
              onClick={() => {
                if (desativando) mudarAtiva.mutate(desativando);
                setDesativando(null);
              }}
            >
              Confirmar
            </button>
          </>
        }
      >
        <p>
          {desativando?.ativa
            ? "Desativar esta sala? Ela deixa de ser oferecida para novas consultas; as alocações já feitas são preservadas."
            : "Reativar esta sala? Ela volta a ser oferecida para novas consultas."}
        </p>
      </Modal>
    </section>
  );
}
