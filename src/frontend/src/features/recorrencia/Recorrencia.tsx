import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, useMemo, useEffect, type FormEvent } from "react";
import { api, ErroApi } from "@/shared/api";
import { formatarDataHora, formatarHora } from "@/shared/datas";
import { ErroAdmin } from "@/features/clinicas/ListaAdmin";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Modal from "@/shared/ui/Modal";
import Paginacao from "@/shared/ui/Paginacao";
import Spinner from "@/shared/ui/Spinner";
import {
  type Periodicidade,
  type SerieResumo,
  type SerieDetalhe,
  type Pagina,
  type ConflitoOcorrencia,
  type TipoEncerramento,
  PERIODICIDADES,
  DIAS_SEMANA,
} from "./tipos";

type Unidade = { id: number; nome: string };

/** Gera as datas previstas de ocorrência para exibir uma prévia no formulário. */
function gerarDatasPrevistas(
  dataInicial: string,
  periodicidade: Periodicidade,
  diasSemana: number[] | null,
  quantidadeSessoes: number | null,
  dataFinal: string | null,
): string[] {
  const datas: string[] = [];
  let atual = new Date(`${dataInicial}T12:00:00Z`);

  while (true) {
    if (quantidadeSessoes !== null && datas.length >= quantidadeSessoes) break;
    if (dataFinal !== null) {
      const limite = new Date(`${dataFinal}T12:00:00Z`);
      if (atual > limite) break;
    }

    const diaSemana = atual.getUTCDay(); // 0 = domingo
    const diaSemanaSegunda = (diaSemana + 6) % 7; // 0 = segunda ... 6 = domingo

    if (
      (periodicidade === "semanal" || periodicidade === "quinzenal") &&
      diasSemana &&
      !diasSemana.includes(diaSemanaSegunda)
    ) {
      atual.setUTCDate(atual.getUTCDate() + 1);
      continue;
    }

    datas.push(atual.toISOString().slice(0, 10));

    if (periodicidade === "diaria") {
      atual.setUTCDate(atual.getUTCDate() + 1);
    } else if (periodicidade === "semanal") {
      atual.setUTCDate(atual.getUTCDate() + 7);
    } else if (periodicidade === "quinzenal") {
      atual.setUTCDate(atual.getUTCDate() + 14);
    } else if (periodicidade === "mensal") {
      const ano = atual.getUTCFullYear();
      const mes = atual.getUTCMonth();
      const proximoMes = mes + 1;
      const proximoAno = proximoMes === 12 ? ano + 1 : ano;
      const mesFinal = proximoMes % 12;
      const ultimoDia = new Date(Date.UTC(proximoAno, mesFinal + 1, 0)).getUTCDate();
      const novoDia = Math.min(atual.getUTCDate(), ultimoDia);
      atual = new Date(Date.UTC(proximoAno, mesFinal, novoDia));
    }
  }

  return datas;
}

export default function Recorrencia() {
  const queryClient = useQueryClient();

  // ---------- formulário de criação ----------
  const [form, setForm] = useState({
    paciente_id: "",
    profissional_id: "",
    unidade_id: "",
    tipo_consulta_id: "",
    sala_id: "",
    data_inicial: "",
    horario: "09:00",
    duracao_min: 30,
    periodicidade: "semanal" as Periodicidade,
    dias_semana: [0] as number[],
    quantidade_sessoes: "",
    data_final: "",
    tipo_encerramento: "quantidade" as TipoEncerramento,
    observacao: "",
  });
  const [preview, setPreview] = useState<string[]>([]);
  const [conflitos, setConflitos] = useState<ConflitoOcorrencia[]>([]);

  // ---------- referência ----------
  const { data: unidades } = useQuery({
    queryKey: ["recorrencia", "unidades"],
    queryFn: () => api<Unidade[]>("/fila/unidades"),
  });

  // ---------- listagem ----------
  const [pagina, setPagina] = useState(1);
  const [filtroUnidade, setFiltroUnidade] = useState("");
  const [filtroAtiva, setFiltroAtiva] = useState("");

  const params = new URLSearchParams({
    pagina: String(pagina),
    ...(filtroUnidade ? { unidade_id: filtroUnidade } : {}),
    ...(filtroAtiva ? { ativa: filtroAtiva } : {}),
  });

  const { data: lista, isLoading, error } = useQuery({
    queryKey: ["recorrencia", "series", params.toString()],
    queryFn: () => api<Pagina<SerieResumo>>(`/recorrencia/series?${params}`),
  });

  const atualizar = () => queryClient.invalidateQueries({ queryKey: ["recorrencia", "series"] });

  const criar = useMutation({
    mutationFn: (dados: typeof form) => {
      const corpo: Record<string, unknown> = {
        paciente_id: Number(dados.paciente_id),
        profissional_id: Number(dados.profissional_id),
        unidade_id: Number(dados.unidade_id),
        tipo_consulta_id: Number(dados.tipo_consulta_id),
        data_inicial: dados.data_inicial,
        horario: dados.horario,
        duracao_min: Number(dados.duracao_min),
        periodicidade: dados.periodicidade,
        observacao: dados.observacao || undefined,
      };
      if (dados.sala_id) corpo.sala_id = Number(dados.sala_id);
      if (
        (dados.periodicidade === "semanal" || dados.periodicidade === "quinzenal") &&
        dados.dias_semana
      ) {
        corpo.dias_semana = dados.dias_semana;
      }
      if (dados.tipo_encerramento === "quantidade" && dados.quantidade_sessoes) {
        corpo.quantidade_sessoes = Number(dados.quantidade_sessoes);
      } else if (dados.tipo_encerramento === "data" && dados.data_final) {
        corpo.data_final = dados.data_final;
      }
      return api<SerieDetalhe>("/recorrencia/series", {
        method: "POST",
        body: JSON.stringify(corpo),
      });
    },
    onError: (erro) => {
      const dados = (erro as ErroApi).dados;
      if (dados && "ocorrencias_conflitantes" in dados) {
        setConflitos(dados.ocorrencias_conflitantes as ConflitoOcorrencia[]);
      }
    },
    onSuccess: () => {
      setForm({
        paciente_id: "",
        profissional_id: "",
        unidade_id: "",
        tipo_consulta_id: "",
        sala_id: "",
        data_inicial: "",
        horario: "09:00",
        duracao_min: 30,
        periodicidade: "semanal",
        dias_semana: [0],
        quantidade_sessoes: "",
        data_final: "",
        tipo_encerramento: "quantidade",
        observacao: "",
      });
      setPreview([]);
      setConflitos([]);
      return atualizar();
    },
  });

  // Pré-visualização calculada a partir dos campos do formulário
  const previewCalculado = useMemo(() => {
    if (!form.data_inicial) return [];
    const qtd =
      form.tipo_encerramento === "quantidade" && form.quantidade_sessoes
        ? Number(form.quantidade_sessoes)
        : null;
    const df = form.tipo_encerramento === "data" && form.data_final ? form.data_final : null;

    // Sem limite de quantidade nem data final, mostra até 10 ocorrências na prévia
    const limite = qtd ?? (df ? null : 10);

    return gerarDatasPrevistas(
      form.data_inicial,
      form.periodicidade,
      form.periodicidade === "semanal" || form.periodicidade === "quinzenal"
        ? form.dias_semana
        : null,
      limite,
      df,
    );
  }, [form.data_inicial, form.periodicidade, form.dias_semana, form.quantidade_sessoes, form.data_final, form.tipo_encerramento]);

  useEffect(() => {
    setPreview(previewCalculado);
  }, [previewCalculado]);

  // ---------- ações em lote ----------
  const cancelarSerie = useMutation({
    mutationFn: (serieId: number) =>
      api<SerieDetalhe>(`/recorrencia/series/${serieId}/cancelar`, { method: "POST" }),
    onSuccess: atualizar,
  });

  const encerrarSerie = useMutation({
    mutationFn: (serieId: number) =>
      api<SerieDetalhe>(`/recorrencia/series/${serieId}/encerrar`, { method: "POST" }),
    onSuccess: atualizar,
  });

  // ---------- render ----------
  return (
    <section>
      <h1>Agendamentos Recorrentes</h1>

      {/* ---------- criação de série ---------- */}
      <article className="cartao">
        <h2>Nova série de consultas</h2>
        <form className="formulario" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          setConflitos([]);
          criar.mutate(form);
        }}>
          <label>
            Paciente
            <select
              required
              value={form.paciente_id}
              onChange={(e) => setForm({ ...form, paciente_id: e.target.value })}
            >
              <option value="">Escolha</option>
            </select>
          </label>
          <label>
            Profissional
            <select
              required
              value={form.profissional_id}
              onChange={(e) => setForm({ ...form, profissional_id: e.target.value })}
            >
              <option value="">Escolha</option>
            </select>
          </label>
          <label>
            Unidade
            <select
              required
              value={form.unidade_id}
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
            Tipo de consulta
            <select
              required
              value={form.tipo_consulta_id}
              onChange={(e) => setForm({ ...form, tipo_consulta_id: e.target.value })}
            >
              <option value="">Escolha</option>
            </select>
          </label>
          <label>
            Sala (opcional)
            <select
              value={form.sala_id}
              onChange={(e) => setForm({ ...form, sala_id: e.target.value })}
            >
              <option value="">Nenhuma</option>
            </select>
          </label>
          <label>
            Data inicial
            <input
              type="date"
              required
              value={form.data_inicial}
              onChange={(e) => setForm({ ...form, data_inicial: e.target.value })}
            />
          </label>
          <label>
            Horário
            <input
              type="time"
              required
              value={form.horario}
              onChange={(e) => setForm({ ...form, horario: e.target.value })}
            />
          </label>
          <label>
            Duração (min)
            <input
              type="number"
              required
              value={form.duracao_min}
              onChange={(e) => setForm({ ...form, duracao_min: Number(e.target.value) || 30 })}
              min="15"
            />
          </label>
          <label>
            Periodicidade
            <select
              required
              value={form.periodicidade}
              onChange={(e) => setForm({ ...form, periodicidade: e.target.value as Periodicidade })}
            >
              {Object.entries(PERIODICIDADES).map(([chave, rotulo]) => (
                <option key={chave} value={chave}>
                  {rotulo}
                </option>
              ))}
            </select>
          </label>

          {(form.periodicidade === "semanal" || form.periodicidade === "quinzenal") && (
            <fieldset className="formulario">
              <legend>Dias da semana</legend>
              <div className="linha">
                {DIAS_SEMANA.map((d) => (
                  <label key={d.valor} className="acao">
                    <input
                      type="checkbox"
                      checked={form.dias_semana.includes(d.valor)}
                      onChange={(e) => {
                        const selecionados = e.target.checked
                          ? [...form.dias_semana, d.valor]
                          : form.dias_semana.filter((x) => x !== d.valor);
                        setForm({ ...form, dias_semana: selecionados });
                      }}
                    />
                    {d.rotulo}
                  </label>
                ))}
              </div>
            </fieldset>
          )}

          <fieldset className="formulario">
            <legend>Condição de encerramento</legend>
            <label className="acao">
              <input
                type="radio"
                name="encerramento"
                value="quantidade"
                checked={form.tipo_encerramento === "quantidade"}
                onChange={() => setForm({ ...form, tipo_encerramento: "quantidade", data_final: "" })}
              />
              Quantidade de sessões
            </label>
            <label className="acao">
              <input
                type="radio"
                name="encerramento"
                value="data"
                checked={form.tipo_encerramento === "data"}
                onChange={() => setForm({ ...form, tipo_encerramento: "data", quantidade_sessoes: "" })}
              />
              Data final
            </label>
          </fieldset>

          {form.tipo_encerramento === "quantidade" && (
            <label>
              Quantidade de sessões
              <input
                type="number"
                required
                value={form.quantidade_sessoes}
                onChange={(e) => setForm({ ...form, quantidade_sessoes: e.target.value })}
                min="1"
              />
            </label>
          )}
          {form.tipo_encerramento === "data" && (
            <label>
              Data final
              <input
                type="date"
                required
                value={form.data_final}
                onChange={(e) => setForm({ ...form, data_final: e.target.value })}
              />
            </label>
          )}

          <label>
            Observação
            <textarea
              value={form.observacao}
              onChange={(e) => setForm({ ...form, observacao: e.target.value })}
              placeholder="Observações da série…"
            />
          </label>

          {/* ---------- prévia de ocorrências ---------- */}
          {preview.length > 0 && (
            <fieldset className="formulario">
              <legend>Prévia de ocorrências ({preview.length})</legend>
              <ul className="lista-previa">
                {preview.map((d, i) => (
                  <li key={i}>
                    Sessão {i + 1}: {d}
                  </li>
                ))}
                {preview.length > 10 && <li>… e mais {preview.length - 10} ocorrência(ões)</li>}
              </ul>
            </fieldset>
          )}

          {/* ---------- conflitos ---------- */}
          {conflitos.length > 0 && (
            <div role="alert" className="erro">
              <p>Não foi possível criar a série: existem conflitos em algumas ocorrências.</p>
              <ul>
                {conflitos.map((c) => (
                  <li key={`${c.numero_sessao}-${c.data}`}>
                    Sessão {c.numero_sessao} ({c.data} às {c.horario}): {c.motivo}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {criar.error && (
            <p role="alert" className="erro">
              {(criar.error as Error).message}
            </p>
          )}
          <ErroAdmin erro={criar.error} />

          <span className="acoes">
            <button type="submit" disabled={criar.isPending}>
              {criar.isPending ? "Criando série…" : "Criar série"}
            </button>
          </span>
        </form>
      </article>

      {/* ---------- listagem de séries ---------- */}
      <article className="cartao">
        <h2>Séries cadastradas</h2>
        <div className="formulario linha">
          <label>
            Unidade
            <select value={filtroUnidade} onChange={(e) => { setFiltroUnidade(e.target.value); setPagina(1); }}>
              <option value="">Todas</option>
              {(unidades ?? []).map((u) => (
                <option key={u.id} value={u.id}>{u.nome}</option>
              ))}
            </select>
          </label>
          <label>
            Situação
            <select value={filtroAtiva} onChange={(e) => { setFiltroAtiva(e.target.value); setPagina(1); }}>
              <option value="">Todas</option>
              <option value="true">Ativas</option>
              <option value="false">Encerradas</option>
            </select>
          </label>
        </div>
        <ErroAdmin erro={error} />
        {isLoading && <Spinner />}
        {error && (
          <p role="alert" className="erro">
            {(error as Error).message}
          </p>
        )}
        {lista && lista.itens.length === 0 && !isLoading && (
          <EstadoVazio titulo="Nenhuma série encontrada." />
        )}
        {lista && lista.itens.length > 0 && (
          <>
            <table className="tabela">
              <thead>
                <tr>
                  <th>Paciente</th>
                  <th>Profissional</th>
                  <th>Unidade</th>
                  <th>Tipo</th>
                  <th>Periodicidade</th>
                  <th>Data inicial</th>
                  <th>Ocorrências</th>
                  <th>Situação</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {lista.itens.map((s) => (
                  <tr key={s.id}>
                    <td>{s.paciente_nome}</td>
                    <td>{s.profissional_nome}</td>
                    <td>{s.unidade_nome}</td>
                    <td>{s.tipo_consulta_nome}</td>
                    <td>{PERIODICIDADES[s.periodicidade]}</td>
                    <td>{s.data_inicial}</td>
                    <td>{s.total_ocorrencias}</td>
                    <td>{s.ativa ? <span className="badge">Ativa</span> : <span className="badge">Encerrada</span>}</td>
                    <td className="acoes">
                      <button
                        className="secundario"
                        onClick={() => cancelarSerie.mutate(s.id)}
                        disabled={cancelarSerie.isPending}
                      >
                        Cancelar série
                      </button>
                      {s.ativa && (
                        <button
                          className="secundario"
                          onClick={() => encerrarSerie.mutate(s.id)}
                          disabled={encerrarSerie.isPending}
                        >
                          Encerrar
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Paginacao
              pagina={lista.pagina}
              paginas={lista.paginas}
              resumo={`Página ${lista.pagina} de ${lista.paginas} · ${lista.total} série(s)`}
              aoMudar={setPagina}
            />
          </>
        )}
      </article>
    </section>
  );
}
