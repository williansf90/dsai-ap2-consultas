import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { UnidadeRef } from "@/features/atendimento/tipos";
import { api, salvarBlob } from "@/shared/api";
import { useAuth } from "@/shared/auth";
import { diaLocal, formatarPreco, somarDias } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";
import { gerarCsvFinanceiro } from "./csv";
import type { DiaFinanceiro, Financeiro, ProfissionalRef } from "./tipos";

const FORMAS: Record<string, string> = { cartao: "Cartão", pix: "Pix", dinheiro: "Dinheiro" };

/** Rótulo curto de dinheiro para o gráfico ("R$ 250"). */
function reaisCurto(centavos: number): string {
  return (centavos / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
}

/** Gráfico de barras em CSS da evolução diária do recebido (estornado no tooltip). */
function GraficoFinanceiro({ porDia }: { porDia: DiaFinanceiro[] }) {
  const maximo = Math.max(1, ...porDia.map((d) => d.recebido_centavos));
  return (
    <div className="grafico" role="img" aria-label="Evolução financeira diária do período">
      <div className="grafico-barras">
        {porDia.map((dia) => (
          <div
            key={dia.data}
            className="grafico-coluna"
            title={`${dia.data}: ${formatarPreco(dia.recebido_centavos)} recebido; ${formatarPreco(dia.estornado_centavos)} estornado`}
          >
            <span className="grafico-valor">{reaisCurto(dia.recebido_centavos)}</span>
            <div
              className="grafico-barra"
              style={{ height: `${(dia.recebido_centavos / maximo) * 100}%` }}
              aria-hidden="true"
            />
            <span className="grafico-rotulo">{`${dia.data.slice(8, 10)}/${dia.data.slice(5, 7)}`}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

/** Painel financeiro de caixa (aba "Financeiro" dos relatórios). Valores em reais na tela. */
export default function Financeiro() {
  const { usuario } = useAuth();
  const ehAdmin = usuario?.perfil === "admin";
  const [inicio, setInicio] = useState(() => somarDias(diaLocal(new Date().toISOString()), -29));
  const [fim, setFim] = useState(() => diaLocal(new Date().toISOString()));
  const [unidade, setUnidade] = useState("");
  const [profissional, setProfissional] = useState("");

  const { data: unidades } = useQuery({
    queryKey: ["financeiro", "unidades"],
    queryFn: () => api<UnidadeRef[]>("/fila/unidades"),
  });
  const unidadeAtiva = unidade || (!ehAdmin && unidades?.[0] ? String(unidades[0].id) : "");

  const { data: profissionais } = useQuery({
    queryKey: ["financeiro", "profissionais", unidadeAtiva],
    queryFn: () =>
      api<ProfissionalRef[]>(`/relatorios/profissionais${unidadeAtiva ? `?unidade_id=${unidadeAtiva}` : ""}`),
  });

  const { data, isLoading, error } = useQuery({
    queryKey: ["financeiro", inicio, fim, unidadeAtiva, profissional],
    queryFn: () => {
      const params = new URLSearchParams({ data_inicio: inicio, data_fim: fim });
      if (unidadeAtiva) params.set("unidade_id", unidadeAtiva);
      if (profissional) params.set("profissional_id", profissional);
      return api<Financeiro>(`/relatorios/financeiro?${params}`);
    },
    enabled: Boolean(inicio && fim && (ehAdmin || unidadeAtiva)),
  });

  function exportarCsv() {
    if (!data) return;
    salvarBlob(
      new Blob([gerarCsvFinanceiro(data)], { type: "text/csv;charset=utf-8" }),
      `financeiro-${inicio}-a-${fim}.csv`,
    );
  }

  const ind = data?.indicadores;
  const semMovimento = Boolean(
    ind && ind.recebido_centavos === 0 && ind.pendente_centavos === 0 && ind.estornado_centavos === 0,
  );

  return (
    <>
      <p className="suave">
        Painel de caixa por período: recebido considera pagamentos confirmados (pago); estornos reduzem a receita
        líquida. Convênios e consultas anteriores aos pagamentos não aparecem aqui.
      </p>

      <div className="relatorio-filtros">
        <label className="campo">
          Data inicial
          <input
            type="date"
            aria-label="Data inicial financeiro"
            value={inicio}
            onChange={(e) => e.target.value && setInicio(e.target.value)}
          />
        </label>
        <label className="campo">
          Data final
          <input
            type="date"
            aria-label="Data final financeiro"
            value={fim}
            onChange={(e) => e.target.value && setFim(e.target.value)}
          />
        </label>
        <label className="campo">
          Unidade
          <select
            aria-label="Unidade financeiro"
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
            aria-label="Profissional financeiro"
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
        <button className="secundario" disabled={!data || semMovimento} onClick={exportarCsv}>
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
              <span className="indicador-rotulo">Total recebido</span>
              <strong className="indicador-valor">{formatarPreco(ind.recebido_centavos)}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Total pendente</span>
              <strong className="indicador-valor">{formatarPreco(ind.pendente_centavos)}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Total estornado</span>
              <strong className="indicador-valor">{formatarPreco(ind.estornado_centavos)}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Receita líquida</span>
              <strong className="indicador-valor">{formatarPreco(ind.receita_liquida_centavos)}</strong>
            </li>
            <li className="cartao indicador-cartao">
              <span className="indicador-rotulo">Pagamentos por status</span>
              <strong className="indicador-valor">
                {ind.pagos} pagos · {ind.pendentes} pendentes · {ind.estornados} estornados
              </strong>
            </li>
          </ul>

          {semMovimento ? (
            <EstadoVazio titulo="Nenhum pagamento no período." />
          ) : (
            <>
              <h2>Evolução financeira</h2>
              <GraficoFinanceiro porDia={data.por_dia} />

              <h2>Distribuição por forma de pagamento</h2>
              <div className="tabela-rolagem">
                <table>
                  <caption className="sr-only">Recebido por forma de pagamento no período</caption>
                  <thead>
                    <tr>
                      <th scope="col">Forma</th>
                      <th scope="col">Recebido</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.por_forma.map((item) => (
                      <tr key={item.forma}>
                        <td>{FORMAS[item.forma] ?? item.forma}</td>
                        <td>{formatarPreco(item.valor_centavos)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <h2>Recebido por unidade</h2>
              <div className="tabela-rolagem">
                <table>
                  <caption className="sr-only">Recebido por unidade no período</caption>
                  <thead>
                    <tr>
                      <th scope="col">Unidade</th>
                      <th scope="col">Recebido</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.por_unidade.map((item) => (
                      <tr key={item.unidade_id}>
                        <td>{item.nome}</td>
                        <td>{formatarPreco(item.valor_centavos)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <h2>Recebido por profissional</h2>
              <div className="tabela-rolagem">
                <table>
                  <caption className="sr-only">Recebido por profissional no período</caption>
                  <thead>
                    <tr>
                      <th scope="col">Profissional</th>
                      <th scope="col">Recebido</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.por_profissional.map((item) => (
                      <tr key={item.profissional_id}>
                        <td>{item.nome}</td>
                        <td>{formatarPreco(item.valor_centavos)}</td>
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
