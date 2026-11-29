import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { UnidadeRef } from "@/features/atendimento/tipos";
import { api, salvarBlob } from "@/shared/api";
import { useAuth } from "@/shared/auth";
import { diaLocal, somarDias } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";
import { gerarCsvRelatorio, porcentagem } from "./csv";
import Financeiro from "./Financeiro";
import type { ConsultasPorDia, ProfissionalRef, Relatorio } from "./tipos";

/** Dia curto (dd/mm) para o eixo do gráfico. */
function diaCurto(data: string): string {
  return `${data.slice(8, 10)}/${data.slice(5, 7)}`;
}

/** Gráfico de barras em CSS, sem dependências externas. */
function GraficoDiario({ dias }: { dias: ConsultasPorDia[] }) {
  const maximo = Math.max(1, ...dias.map((d) => d.total));
  return (
    <div className="grafico" role="img" aria-label="Evolução diária de consultas no período">
      <div className="grafico-barras">
        {dias.map((dia) => (
          <div key={dia.data} className="grafico-coluna" title={`${dia.data}: ${dia.total} consulta(s)`}>
            <span className="grafico-valor">{dia.total}</span>
            <div
              className="grafico-barra"
              style={{ height: `${(dia.total / maximo) * 100}%` }}
              aria-hidden="true"
            />
            <span className="grafico-rotulo">{diaCurto(dia.data)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

/** Relatórios operacionais de gestão (admin e recepção). Admin vê todas as unidades. */
function Operacional() {
  const { usuario } = useAuth();
  const ehAdmin = usuario?.perfil === "admin";
  const [inicio, setInicio] = useState(() => somarDias(diaLocal(new Date().toISOString()), -29));
  const [fim, setFim] = useState(() => diaLocal(new Date().toISOString()));
  const [unidade, setUnidade] = useState(""); // "" = todas (admin) ou primeira vinculada (recepção)
  const [profissional, setProfissional] = useState(""); // "" = todos

  const { data: unidades } = useQuery({
    queryKey: ["relatorios", "unidades"],
    queryFn: () => api<UnidadeRef[]>("/fila/unidades"),
  });
  const unidadeAtiva = unidade || (!ehAdmin && unidades?.[0] ? String(unidades[0].id) : "");

  const { data: profissionais } = useQuery({
    queryKey: ["relatorios", "profissionais", unidadeAtiva],
    queryFn: () =>
      api<ProfissionalRef[]>(`/relatorios/profissionais${unidadeAtiva ? `?unidade_id=${unidadeAtiva}` : ""}`),
  });

  const { data: relatorio, isLoading, error } = useQuery({
    queryKey: ["relatorios", inicio, fim, unidadeAtiva, profissional],
    queryFn: () => {
      const params = new URLSearchParams({ data_inicio: inicio, data_fim: fim });
      if (unidadeAtiva) params.set("unidade_id", unidadeAtiva);
      if (profissional) params.set("profissional_id", profissional);
      return api<Relatorio>(`/relatorios/indicadores?${params}`);
    },
    enabled: Boolean(inicio && fim && (ehAdmin || unidadeAtiva)),
  });

  function exportarCsv() {
    if (!relatorio) return;
    salvarBlob(
      new Blob([gerarCsvRelatorio(relatorio)], { type: "text/csv;charset=utf-8" }),
      `relatorio-${inicio}-a-${fim}.csv`,
    );
  }

  const ind = relatorio?.indicadores;
  const semConsultas = Boolean(relatorio && relatorio.indicadores.total === 0);

  return (
    <>
      <p className="suave">
        Indicadores de gestão por período, unidade e profissional. Os números consideram a data da consulta.
      </p>

      <div className="relatorio-filtros">
        <label className="campo">
          Data inicial
          <input
            type="date"
            aria-label="Data inicial"
            value={inicio}
            onChange={(e) => e.target.value && setInicio(e.target.value)}
          />
        </label>
        <label className="campo">
          Data final
          <input
            type="date"
            aria-label="Data final"
            value={fim}
            onChange={(e) => e.target.value && setFim(e.target.value)}
          />
        </label>
        <label className="campo">
          Unidade
          <select
            aria-label="Unidade"
            value={unidadeAtiva}
            onChange={(e) => {
              setUnidade(e.target.value);
              setProfissional("");
            }}
          >
            {ehAdmin && <option value="">Todas as unidades</option>}
            {(unidades ?? []).map((u) => (
              <option key={u.id} value={u.id}>
                {u.nome}
              </option>
            ))}
          </select>
        </label>
        <label className="campo">
          Profissional
          <select
            aria-label="Profissional"
            value={profissional}
            onChange={(e) => setProfissional(e.target.value)}
          >
            <option value="">Todos</option>
            {(profissionais ?? []).map((p) => (
              <option key={p.id} value={p.id}>
                {p.nome}
              </option>
            ))}
          </select>
        </label>
        <button className="secundario" disabled={!relatorio || semConsultas} onClick={exportarCsv}>
          Exportar CSV
        </button>
      </div>

      {unidades && unidades.length === 0 && <p className="suave">Nenhuma unidade vinculada ao seu acesso.</p>}
      {isLoading && <Spinner />}
      {error && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}

      {ind && (
        <>
          <ul className="indicadores-grade">
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Total de consultas</span>
              <strong className="indicador-valor">{ind.total}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Realizadas</span>
              <strong className="indicador-valor">{ind.realizadas}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Agendadas</span>
              <strong className="indicador-valor">{ind.agendadas}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Canceladas</span>
              <strong className="indicador-valor">{ind.canceladas}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Faltas</span>
              <strong className="indicador-valor">{ind.faltas}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Taxa de comparecimento</span>
              <strong className="indicador-valor">{porcentagem(ind.taxa_comparecimento)}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Taxa de cancelamento</span>
              <strong className="indicador-valor">{porcentagem(ind.taxa_cancelamento)}</strong>
            </li>
          </ul>

          {semConsultas ? (
            <EstadoVazio titulo="Nenhuma consulta no período." />
          ) : (
            <>
              <h2>Evolução diária</h2>
              <GraficoDiario dias={relatorio.por_dia} />
              <h2>Desempenho por profissional</h2>
              <div className="tabela-rolagem">
                <table>
                  <caption className="sr-only">Desempenho por profissional no período</caption>
                  <thead>
                    <tr>
                      <th scope="col">Profissional</th>
                      <th scope="col">Total</th>
                      <th scope="col">Realizadas</th>
                      <th scope="col">Canceladas</th>
                      <th scope="col">Faltas</th>
                    </tr>
                  </thead>
                  <tbody>
                    {relatorio.por_profissional.map((p) => (
                      <tr key={p.profissional_id}>
                        <td>{p.nome}</td>
                        <td>{p.total}</td>
                        <td>{p.realizadas}</td>
                        <td>{p.canceladas}</td>
                        <td>{p.faltas}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </>
      )}
    </>
  );
}

/** Relatórios com abas: operacional (consultas) e financeiro (caixa). */
export default function Relatorios() {
  const [aba, setAba] = useState<"operacional" | "financeiro">("operacional");
  return (
    <section>
      <h1>Relatórios</h1>
      <div className="abas" role="tablist" aria-label="Relatórios">
        <button
          role="tab"
          aria-selected={aba === "operacional"}
          className={aba === "operacional" ? "" : "secundario"}
          onClick={() => setAba("operacional")}
        >
          Operacional
        </button>
        <button
          role="tab"
          aria-selected={aba === "financeiro"}
          className={aba === "financeiro" ? "" : "secundario"}
          onClick={() => setAba("financeiro")}
        >
          Financeiro
        </button>
      </div>
      {aba === "operacional" ? <Operacional /> : <Financeiro />}
    </section>
  );
}
