import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import type { UnidadeRef } from "@/features/atendimento/tipos";
import type { ProfissionalRef } from "@/features/relatorios/tipos";
import { api, salvarBlob } from "@/shared/api";
import { diaLocal, formatarDataHora, formatarPreco, somarDias } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Paginacao from "@/shared/ui/Paginacao";
import Spinner from "@/shared/ui/Spinner";
import { gerarCsvRepasses, gerarCsvResumoRepasses } from "./csv";
import type {
  AjusteRepasse,
  Pagina,
  RegraRepasse,
  RepasseDetalhe,
  RepasseItem,
  ResumoProfissionalRepasse,
} from "./tipos";

const ROTULO_SITUACAO: Record<string, string> = {
  pendente: "Pendente",
  liquidado: "Liquidado",
  cancelado: "Cancelado",
};

const FORMAS: Record<string, string> = { cartao: "Cartão", pix: "Pix", dinheiro: "Dinheiro" };

function padraoPeriodo() {
  return { inicio: somarDias(diaLocal(new Date().toISOString()), -29), fim: diaLocal(new Date().toISOString()) };
}

/** Célula de situação com badge semântico. */
function Situacao({ valor }: { valor: string }) {
  return <span className="badge">{ROTULO_SITUACAO[valor] ?? valor}</span>;
}

/** Detalhe do repasse: snapshot do cálculo e a consulta relacionada (sem dados do paciente). */
function DetalheRepasse({ item }: { item: RepasseDetalhe }) {
  return (
    <div className="cartao">
      <h3>Detalhe do repasse #{item.id}</h3>
      <p><strong>Consulta:</strong> #{item.consulta_id} · {formatarDataHora(item.consulta_inicio)} · {item.tipo_consulta}</p>
      <p><strong>Pagamento:</strong> {FORMAS[item.forma_pagamento] ?? item.forma_pagamento}</p>
      <p><strong>Valor recebido:</strong> {formatarPreco(item.valor_recebido_centavos)}</p>
      <p><strong>Regra aplicada:</strong> #{item.regra_id} · {item.tipo_aplicado === "percentual"
        ? `${item.percentual_aplicado}%` : `fixo ${formatarPreco(item.valor_fixo_aplicado_centavos ?? 0)}`}</p>
      <p><strong>Valor do repasse:</strong> {formatarPreco(item.valor_repasse_centavos)}</p>
      <p><strong>Situação:</strong> <Situacao valor={item.situacao} /></p>
      {item.liquidado_em && (
        <p><strong>Liquidado:</strong> {formatarDataHora(item.liquidado_em)} por {item.liquidado_por_nome} · {formatarPreco(item.liquidado_valor_centavos ?? item.valor_repasse_centavos)}</p>
      )}
      {item.cancelado_em && (
        <p><strong>Cancelado:</strong> {formatarDataHora(item.cancelado_em)}</p>
      )}
    </div>
  );
}

/** Aba "Visão geral": filtros, cards, lista com liquidação/detalhe e fechamento por profissional. */
function VisaoGeral() {
  const queryClient = useQueryClient();
  const { inicio: inicioPadrao, fim: fimPadrao } = padraoPeriodo();
  const [inicio, setInicio] = useState(inicioPadrao);
  const [fim, setFim] = useState(fimPadrao);
  const [profissional, setProfissional] = useState("");
  const [unidade, setUnidade] = useState("");
  const [situacao, setSituacao] = useState("");
  const [pagina, setPagina] = useState(1);
  const [detalheId, setDetalheId] = useState<number | null>(null);
  const [confirmandoId, setConfirmandoId] = useState<number | null>(null);

  const parametros = () => {
    const params = new URLSearchParams({ data_inicio: inicio, data_fim: fim });
    if (profissional) params.set("profissional_id", profissional);
    if (unidade) params.set("unidade_id", unidade);
    if (situacao) params.set("situacao", situacao);
    return params;
  };

  const { data: unidades } = useQuery({
    queryKey: ["repasses", "unidades"],
    queryFn: () => api<UnidadeRef[]>("/fila/unidades"),
  });
  const { data: profissionais } = useQuery({
    queryKey: ["repasses", "profissionais"],
    queryFn: () => api<ProfissionalRef[]>("/relatorios/profissionais"),
  });

  const { data, isLoading, error } = useQuery({
    queryKey: ["repasses", inicio, fim, profissional, unidade, situacao, pagina],
    queryFn: () =>
      api<Pagina<RepasseItem>>(`/repasses?${parametros()}&pagina=${pagina}&por_pagina=20`),
    enabled: Boolean(inicio && fim),
  });
  const { data: resumo } = useQuery({
    queryKey: ["repasses", "resumo", inicio, fim, profissional, unidade],
    queryFn: () => api<ResumoProfissionalRepasse[]>(`/repasses/resumo?${new URLSearchParams(
      { data_inicio: inicio, data_fim: fim, ...(profissional ? { profissional_id: profissional } : {}),
        ...(unidade ? { unidade_id: unidade } : {}) })}`),
    enabled: Boolean(inicio && fim),
  });

  const detalhe = useQuery({
    queryKey: ["repasses", "detalhe", String(detalheId)],
    queryFn: () => api<RepasseDetalhe>(`/repasses/${detalheId}`),
    enabled: detalheId !== null,
  });

  const liquidar = useMutation({
    mutationFn: (id: number) => api<RepasseDetalhe>(`/repasses/${id}/liquidar`, { method: "POST" }),
    onSuccess: () => {
      setConfirmandoId(null);
      queryClient.invalidateQueries({ queryKey: ["repasses"] });
    },
  });

  async function exportarCsv() {
    const tudo = await api<Pagina<RepasseItem>>(`/repasses?${parametros()}&pagina=1&por_pagina=100`);
    salvarBlob(new Blob([gerarCsvRepasses(tudo.itens)], { type: "text/csv;charset=utf-8" }),
      `repasses-${inicio}-a-${fim}.csv`);
  }
  function exportarCsvResumo() {
    if (!resumo) return;
    salvarBlob(new Blob([gerarCsvResumoRepasses(resumo)], { type: "text/csv;charset=utf-8" }),
      `fechamento-repasses-${inicio}-a-${fim}.csv`);
  }

  const totais = (resumo ?? []).reduce(
    (acc, r) => ({
      pendente: acc.pendente + r.pendente_centavos,
      liquidado: acc.liquidado + r.liquidado_centavos,
      cancelado: acc.cancelado + r.cancelado_centavos,
    }),
    { pendente: 0, liquidado: 0, cancelado: 0 },
  );

  return (
    <>
      <p className="suave">
        Repasses gerados automaticamente quando a consulta particular é realizada e o pagamento está pago.
        Convênios não geram repasse neste MVP.
      </p>
      <div className="relatorio-filtros">
        <label className="campo">
          Data inicial
          <input type="date" aria-label="Data inicial repasses" value={inicio}
                 onChange={(e) => { if (e.target.value) { setInicio(e.target.value); setPagina(1); } }} />
        </label>
        <label className="campo">
          Data final
          <input type="date" aria-label="Data final repasses" value={fim}
                 onChange={(e) => { if (e.target.value) { setFim(e.target.value); setPagina(1); } }} />
        </label>
        <label className="campo">
          Profissional
          <select aria-label="Profissional repasses" value={profissional}
                  onChange={(e) => { setProfissional(e.target.value); setPagina(1); }}>
            <option value="">Todos</option>
            {(profissionais ?? []).map((p) => (
              <option key={p.id} value={p.id}>{p.nome}</option>
            ))}
          </select>
        </label>
        <label className="campo">
          Unidade
          <select aria-label="Unidade repasses" value={unidade}
                  onChange={(e) => { setUnidade(e.target.value); setPagina(1); }}>
            <option value="">Todas as unidades</option>
            {(unidades ?? []).map((u) => (
              <option key={u.id} value={u.id}>{u.nome}</option>
            ))}
          </select>
        </label>
        <label className="campo">
          Situação
          <select aria-label="Situação repasses" value={situacao}
                  onChange={(e) => { setSituacao(e.target.value); setPagina(1); }}>
            <option value="">Todas</option>
            <option value="pendente">Pendente</option>
            <option value="liquidado">Liquidado</option>
            <option value="cancelado">Cancelado</option>
          </select>
        </label>
        <button className="secundario" disabled={!data || data.total === 0} onClick={exportarCsv}>
          Exportar CSV
        </button>
      </div>

      {isLoading && <Spinner />}
      {error && <p role="alert" className="erro">{(error as Error).message}</p>}
      {liquidar.isError && (
        <p role="alert" className="erro">{(liquidar.error as Error).message}</p>
      )}

      {resumo && resumo.length > 0 && (
        <ul className="indicadores-grade">
          <li className="cartao indicador-cartao">
            <span className="indicador-rotulo">Pendente</span>
            <strong className="indicador-valor">{formatarPreco(totais.pendente)}</strong>
          </li>
          <li className="cartao indicador-cartao">
            <span className="indicador-rotulo">Liquidado</span>
            <strong className="indicador-valor">{formatarPreco(totais.liquidado)}</strong>
          </li>
          <li className="cartao indicador-cartao">
            <span className="indicador-rotulo">Cancelado</span>
            <strong className="indicador-valor">{formatarPreco(totais.cancelado)}</strong>
          </li>
        </ul>
      )}

      {data && data.total === 0 ? (
        <EstadoVazio titulo="Nenhum repasse no período." descricao="Repasses são gerados quando a consulta é realizada e o pagamento particular está pago." />
      ) : (
        data && (
          <>
            <div className="tabela-rolagem">
              <table>
                <caption className="sr-only">Repasses do período</caption>
                <thead>
                  <tr>
                    <th scope="col">Consulta</th>
                    <th scope="col">Profissional</th>
                    <th scope="col">Unidade</th>
                    <th scope="col">Recebido</th>
                    <th scope="col">Repasse</th>
                    <th scope="col">Situação</th>
                    <th scope="col">Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {data.itens.map((item) => (
                    <tr key={item.id}>
                      <td>{formatarDataHora(item.consulta_inicio)} · {item.tipo_consulta}</td>
                      <td>{item.profissional_nome}</td>
                      <td>{item.unidade_nome}</td>
                      <td>{formatarPreco(item.valor_recebido_centavos)}</td>
                      <td>{formatarPreco(item.valor_repasse_centavos)}</td>
                      <td><Situacao valor={item.situacao} /></td>
                      <td className="acoes">
                        {item.situacao === "pendente" && (
                          confirmandoId === item.id ? (
                            <>
                              <button onClick={() => liquidar.mutate(item.id)}>Confirmar</button>
                              <button className="secundario" onClick={() => setConfirmandoId(null)}>Cancelar</button>
                            </>
                          ) : (
                            <button className="secundario" onClick={() => setConfirmandoId(item.id)}>Liquidar</button>
                          )
                        )}
                        <button className="secundario"
                                onClick={() => setDetalheId(detalheId === item.id ? null : item.id)}>
                          Detalhe
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Paginacao pagina={data.pagina} paginas={data.paginas} aoMudar={setPagina}
                       resumo={`${data.total} repasse(s)`} />
            {detalhe.isLoading && <Spinner />}
            {detalhe.data && detalheId !== null && <DetalheRepasse item={detalhe.data} />}
          </>
        )
      )}

      <h2>Fechamento do período por profissional</h2>
      {resumo && resumo.length === 0 && <EstadoVazio titulo="Nenhum repasse no período." />}
      {resumo && resumo.length > 0 && (
        <>
          <div className="tabela-rolagem">
            <table>
              <caption className="sr-only">Resumo de repasses por profissional</caption>
              <thead>
                <tr>
                  <th scope="col">Profissional</th>
                  <th scope="col">Pendente</th>
                  <th scope="col">Liquidado</th>
                  <th scope="col">Cancelado</th>
                  <th scope="col">Quantidade</th>
                  <th scope="col">Débitos pendentes</th>
                </tr>
              </thead>
              <tbody>
                {resumo.map((r) => (
                  <tr key={r.profissional_id}>
                    <td>{r.nome}</td>
                    <td>{formatarPreco(r.pendente_centavos)}</td>
                    <td>{formatarPreco(r.liquidado_centavos)}</td>
                    <td>{formatarPreco(r.cancelado_centavos)}</td>
                    <td>{r.quantidade}</td>
                    <td>{formatarPreco(r.debitos_pendentes_centavos)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <button className="secundario" onClick={exportarCsvResumo}>Exportar CSV do resumo</button>
        </>
      )}
    </>
  );
}

/** Aba "Ajustes": débitos por estorno após liquidação, com compensação. */
function Ajustes() {
  const queryClient = useQueryClient();
  const { inicio: inicioPadrao, fim: fimPadrao } = padraoPeriodo();
  const [inicio, setInicio] = useState(inicioPadrao);
  const [fim, setFim] = useState(fimPadrao);
  const [confirmandoId, setConfirmandoId] = useState<number | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ["repasses", "ajustes", inicio, fim],
    queryFn: () =>
      api<AjusteRepasse[]>(`/repasses/ajustes?${new URLSearchParams({ data_inicio: inicio, data_fim: fim })}`),
    enabled: Boolean(inicio && fim),
  });

  const compensar = useMutation({
    mutationFn: (id: number) => api(`/repasses/ajustes/${id}/compensar`, { method: "POST" }),
    onSuccess: () => {
      setConfirmandoId(null);
      queryClient.invalidateQueries({ queryKey: ["repasses", "ajustes"] });
      queryClient.invalidateQueries({ queryKey: ["repasses", "resumo"] });
    },
  });

  return (
    <>
      <p className="suave">
        Débitos gerados quando um pagamento é estornado depois da liquidação do repasse: o histórico permanece
        e o valor a recuperar fica registrado aqui até a compensação.
      </p>
      <div className="relatorio-filtros">
        <label className="campo">
          Data inicial
          <input type="date" aria-label="Data inicial ajustes" value={inicio}
                 onChange={(e) => e.target.value && setInicio(e.target.value)} />
        </label>
        <label className="campo">
          Data final
          <input type="date" aria-label="Data final ajustes" value={fim}
                 onChange={(e) => e.target.value && setFim(e.target.value)} />
        </label>
      </div>
      {isLoading && <Spinner />}
      {error && <p role="alert" className="erro">{(error as Error).message}</p>}
      {compensar.isError && <p role="alert" className="erro">{(compensar.error as Error).message}</p>}
      {data && data.length === 0 && <EstadoVazio titulo="Nenhum ajuste no período." />}
      {data && data.length > 0 && (
        <div className="tabela-rolagem">
          <table>
            <caption className="sr-only">Ajustes de repasses</caption>
            <thead>
              <tr>
                <th scope="col">Data</th>
                <th scope="col">Profissional</th>
                <th scope="col">Consulta</th>
                <th scope="col">Valor</th>
                <th scope="col">Motivo</th>
                <th scope="col">Situação</th>
                <th scope="col">Ações</th>
              </tr>
            </thead>
            <tbody>
              {data.map((a) => (
                <tr key={a.id}>
                  <td>{formatarDataHora(a.criado_em)}</td>
                  <td>{a.profissional_nome}</td>
                  <td>#{a.consulta_id}</td>
                  <td>{formatarPreco(a.valor_centavos)}</td>
                  <td>{a.motivo}</td>
                  <td><span className="badge">{a.situacao === "pendente" ? "Pendente" : "Compensado"}</span></td>
                  <td className="acoes">
                    {a.situacao === "pendente" && (
                      confirmandoId === a.id ? (
                        <>
                          <button onClick={() => compensar.mutate(a.id)}>Confirmar</button>
                          <button className="secundario" onClick={() => setConfirmandoId(null)}>Cancelar</button>
                        </>
                      ) : (
                        <button className="secundario" onClick={() => setConfirmandoId(a.id)}>Compensar</button>
                      )
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

/** Aba "Regras": configuração por profissional e unidade, com vigência. */
function Regras() {
  const queryClient = useQueryClient();
  const vazio = { profissional_id: "", unidade_id: "", tipo: "percentual", percentual: "30",
                  valor_fixo: "", vigencia_inicio: "", vigencia_fim: "" };
  const [form, setForm] = useState(vazio);
  const [edicaoId, setEdicaoId] = useState<number | null>(null);

  const { data: regras, isLoading, error } = useQuery({
    queryKey: ["repasses", "regras"],
    queryFn: () => api<RegraRepasse[]>("/repasses/regras"),
  });
  const { data: unidades } = useQuery({
    queryKey: ["repasses", "regras", "unidades"],
    queryFn: () => api<UnidadeRef[]>("/fila/unidades"),
  });
  const { data: profissionais } = useQuery({
    queryKey: ["repasses", "regras", "profissionais"],
    queryFn: () => api<ProfissionalRef[]>("/relatorios/profissionais"),
  });

  const salvar = useMutation({
    mutationFn: () => {
      const corpo = {
        profissional_id: Number(form.profissional_id),
        unidade_id: Number(form.unidade_id),
        tipo: form.tipo,
        percentual: form.tipo === "percentual" ? Number(form.percentual) : null,
        valor_fixo_centavos: form.tipo === "fixo" ? Math.round(Number(form.valor_fixo) * 100) : null,
        vigencia_inicio: form.vigencia_inicio,
        vigencia_fim: form.vigencia_fim || null,
      };
      return api(edicaoId === null ? "/repasses/regras" : `/repasses/regras/${edicaoId}`, {
        method: edicaoId === null ? "POST" : "PATCH",
        body: JSON.stringify(corpo),
      });
    },
    onSuccess: () => {
      setForm(vazio);
      setEdicaoId(null);
      queryClient.invalidateQueries({ queryKey: ["repasses", "regras"] });
    },
  });

  function aoSubmeter(e: FormEvent) {
    e.preventDefault();
    salvar.mutate();
  }

  function editar(regra: RegraRepasse) {
    setEdicaoId(regra.id);
    setForm({
      profissional_id: String(regra.profissional_id),
      unidade_id: String(regra.unidade_id),
      tipo: regra.tipo,
      percentual: regra.percentual !== null ? String(regra.percentual) : "30",
      valor_fixo: regra.valor_fixo_centavos !== null ? String(regra.valor_fixo_centavos / 100) : "",
      vigencia_inicio: regra.vigencia_inicio,
      vigencia_fim: regra.vigencia_fim ?? "",
    });
  }

  const rotuloTipo = (r: RegraRepasse) =>
    r.tipo === "percentual" ? `${r.percentual}% do valor recebido` : `fixo ${formatarPreco(r.valor_fixo_centavos ?? 0)}`;

  return (
    <>
      <p className="suave">
        Regras por profissional e unidade. Edições valem para cálculos futuros: repasses já gerados mantêm
        o snapshot original.
      </p>
      <h2>{edicaoId === null ? "Nova regra" : "Editar regra"}</h2>
      <form className="formulario linha" onSubmit={aoSubmeter}>
        <label className="campo">
          Profissional
          <select aria-label="Profissional da regra" required value={form.profissional_id}
                  disabled={edicaoId !== null}
                  onChange={(e) => setForm({ ...form, profissional_id: e.target.value })}>
            <option value="">Selecione</option>
            {(profissionais ?? []).map((p) => (
              <option key={p.id} value={p.id}>{p.nome}</option>
            ))}
          </select>
        </label>
        <label className="campo">
          Unidade
          <select aria-label="Unidade da regra" required value={form.unidade_id}
                  disabled={edicaoId !== null}
                  onChange={(e) => setForm({ ...form, unidade_id: e.target.value })}>
            <option value="">Selecione</option>
            {(unidades ?? []).map((u) => (
              <option key={u.id} value={u.id}>{u.nome}</option>
            ))}
          </select>
        </label>
        <label className="campo">
          Tipo
          <select aria-label="Tipo da regra" value={form.tipo}
                  onChange={(e) => setForm({ ...form, tipo: e.target.value })}>
            <option value="percentual">Percentual do recebido</option>
            <option value="fixo">Valor fixo por consulta</option>
          </select>
        </label>
        {form.tipo === "percentual" ? (
          <label className="campo">
            Percentual (%)
            <input type="number" min={1} max={100} required aria-label="Percentual da regra"
                   value={form.percentual}
                   onChange={(e) => setForm({ ...form, percentual: e.target.value })} />
          </label>
        ) : (
          <label className="campo">
            Valor fixo (R$)
            <input type="number" min="0.01" step="0.01" required aria-label="Valor fixo da regra"
                   value={form.valor_fixo}
                   onChange={(e) => setForm({ ...form, valor_fixo: e.target.value })} />
          </label>
        )}
        <label className="campo">
          Vigência inicial
          <input type="date" required aria-label="Vigência inicial da regra" value={form.vigencia_inicio}
                 onChange={(e) => setForm({ ...form, vigencia_inicio: e.target.value })} />
        </label>
        <label className="campo">
          Vigência final
          <input type="date" aria-label="Vigência final da regra" value={form.vigencia_fim}
                 onChange={(e) => setForm({ ...form, vigencia_fim: e.target.value })} />
        </label>
        <div className="acoes">
          <button type="submit" disabled={salvar.isPending}>
            {edicaoId === null ? "Criar regra" : "Salvar alterações"}
          </button>
          {edicaoId !== null && (
            <button type="button" className="secundario" onClick={() => { setEdicaoId(null); setForm(vazio); }}>
              Cancelar edição
            </button>
          )}
        </div>
      </form>
      {salvar.isError && <p role="alert" className="erro">{(salvar.error as Error).message}</p>}

      <h2>Regras cadastradas</h2>
      {isLoading && <Spinner />}
      {error && <p role="alert" className="erro">{(error as Error).message}</p>}
      {regras && regras.length === 0 && <EstadoVazio titulo="Nenhuma regra cadastrada." />}
      {regras && regras.length > 0 && (
        <div className="tabela-rolagem">
          <table>
            <caption className="sr-only">Regras de repasse cadastradas</caption>
            <thead>
              <tr>
                <th scope="col">Profissional</th>
                <th scope="col">Unidade</th>
                <th scope="col">Cálculo</th>
                <th scope="col">Vigência</th>
                <th scope="col">Ações</th>
              </tr>
            </thead>
            <tbody>
              {regras.map((r) => (
                <tr key={r.id}>
                  <td>{r.profissional_nome}</td>
                  <td>{r.unidade_nome}</td>
                  <td>{rotuloTipo(r)}</td>
                  <td>{r.vigencia_inicio} até {r.vigencia_fim ?? "sem fim"}</td>
                  <td className="acoes">
                    <button className="secundario" onClick={() => editar(r)}>Editar</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

/** Gestão de repasses e comissões (admin): visão geral, ajustes e regras. */
export default function RepassesAdmin() {
  const [aba, setAba] = useState<"visao" | "ajustes" | "regras">("visao");
  return (
    <section>
      <h1>Repasses e comissões</h1>
      <div className="abas" role="tablist" aria-label="Repasses">
        <button role="tab" aria-selected={aba === "visao"} className={aba === "visao" ? "" : "secundario"}
                onClick={() => setAba("visao")}>
          Visão geral
        </button>
        <button role="tab" aria-selected={aba === "ajustes"} className={aba === "ajustes" ? "" : "secundario"}
                onClick={() => setAba("ajustes")}>
          Ajustes
        </button>
        <button role="tab" aria-selected={aba === "regras"} className={aba === "regras" ? "" : "secundario"}
                onClick={() => setAba("regras")}>
          Regras
        </button>
      </div>
      {aba === "visao" ? <VisaoGeral /> : aba === "ajustes" ? <Ajustes /> : <Regras />}
    </section>
  );
}
