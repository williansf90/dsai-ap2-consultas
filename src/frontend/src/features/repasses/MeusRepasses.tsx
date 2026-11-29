import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, salvarBlob } from "@/shared/api";
import { diaLocal, formatarDataHora, formatarPreco, somarDias } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";
import { gerarCsvRepasses } from "./csv";
import type { ExtratoRepasse, RepasseDetalhe, RepasseItem } from "./tipos";

const ROTULO_SITUACAO: Record<string, string> = {
  pendente: "Pendente",
  liquidado: "Liquidado",
  cancelado: "Cancelado",
};

/** Extrato do profissional autenticado: totais, histórico e detalhamento do cálculo. */
export default function MeusRepasses() {
  const [inicio, setInicio] = useState(() => somarDias(diaLocal(new Date().toISOString()), -29));
  const [fim, setFim] = useState(() => diaLocal(new Date().toISOString()));
  const [detalheId, setDetalheId] = useState<number | null>(null);

  const { data: resumo, isLoading: resumoCarregando, error: erroResumo } = useQuery({
    queryKey: ["repasses", "minhas", "resumo"],
    queryFn: () => api<ExtratoRepasse>("/repasses/minhas/resumo"),
  });

  const { data, isLoading, error } = useQuery({
    queryKey: ["repasses", "minhas", inicio, fim],
    queryFn: () =>
      api<RepasseItem[]>(`/repasses/minhas?${new URLSearchParams({ data_inicio: inicio, data_fim: fim })}`),
    enabled: Boolean(inicio && fim),
  });

  const detalhe = useQuery({
    queryKey: ["repasses", "minhas", "detalhe", String(detalheId)],
    queryFn: () => api<RepasseDetalhe>(`/repasses/minhas/${detalheId}`),
    enabled: detalheId !== null,
  });

  async function exportarCsv() {
    if (!data) return;
    salvarBlob(new Blob([gerarCsvRepasses(data)], { type: "text/csv;charset=utf-8" }),
      `meus-repasses-${inicio}-a-${fim}.csv`);
  }

  return (
    <section>
      <h1>Meus repasses</h1>
      <p className="suave">
        Valores devidos pelas consultas particulares realizadas e pagas. Os repasses são gerados
        automaticamente; a liquidação é registrada pela clínica.
      </p>

      {resumoCarregando && <Spinner />}
      {erroResumo && <p role="alert" className="erro">{(erroResumo as Error).message}</p>}
      {resumo && (
        <ul className="indicadores-grade">
          <li className="cartao indicador-cartao">
            <span className="indicador-rotulo">A receber (pendente)</span>
            <strong className="indicador-valor">{formatarPreco(resumo.pendente_centavos)}</strong>
          </li>
          <li className="cartao indicador-cartao">
            <span className="indicador-rotulo">Liquidado (pago)</span>
            <strong className="indicador-valor">{formatarPreco(resumo.liquidado_centavos)}</strong>
          </li>
          <li className="cartao indicador-cartao">
            <span className="indicador-rotulo">Débitos pendentes</span>
            <strong className="indicador-valor">{formatarPreco(resumo.debitos_pendentes_centavos)}</strong>
          </li>
          <li className="cartao indicador-cartao">
            <span className="indicador-rotulo">Repasses</span>
            <strong className="indicador-valor">{resumo.quantidade}</strong>
          </li>
        </ul>
      )}

      <h2>Histórico</h2>
      <div className="relatorio-filtros">
        <label className="campo">
          Data inicial
          <input type="date" aria-label="Data inicial do extrato" value={inicio}
                 onChange={(e) => e.target.value && setInicio(e.target.value)} />
        </label>
        <label className="campo">
          Data final
          <input type="date" aria-label="Data final do extrato" value={fim}
                 onChange={(e) => e.target.value && setFim(e.target.value)} />
        </label>
        <button className="secundario" disabled={!data || data.length === 0} onClick={exportarCsv}>
          Exportar CSV
        </button>
      </div>

      {isLoading && <Spinner />}
      {error && <p role="alert" className="erro">{(error as Error).message}</p>}
      {data && data.length === 0 && (
        <EstadoVazio titulo="Nenhum repasse no período."
                     descricao="Repasses aparecem aqui quando suas consultas particulares são realizadas e pagas." />
      )}
      {data && data.length > 0 && (
        <>
          <div className="tabela-rolagem">
            <table>
              <caption className="sr-only">Histórico de repasses</caption>
              <thead>
                <tr>
                  <th scope="col">Consulta</th>
                  <th scope="col">Tipo</th>
                  <th scope="col">Unidade</th>
                  <th scope="col">Recebido</th>
                  <th scope="col">Repasse</th>
                  <th scope="col">Situação</th>
                  <th scope="col">Ações</th>
                </tr>
              </thead>
              <tbody>
                {data.map((item) => (
                  <tr key={item.id}>
                    <td>{formatarDataHora(item.consulta_inicio)}</td>
                    <td>{item.tipo_consulta}</td>
                    <td>{item.unidade_nome}</td>
                    <td>{formatarPreco(item.valor_recebido_centavos)}</td>
                    <td>{formatarPreco(item.valor_repasse_centavos)}</td>
                    <td><span className="badge">{ROTULO_SITUACAO[item.situacao] ?? item.situacao}</span></td>
                    <td className="acoes">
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
          {detalhe.isLoading && <Spinner />}
          {detalhe.data && detalheId !== null && (
            <div className="cartao">
              <h3>Detalhe do repasse #{detalhe.data.id}</h3>
              <p><strong>Consulta:</strong> #{detalhe.data.consulta_id} · {formatarDataHora(detalhe.data.consulta_inicio)} · {detalhe.data.tipo_consulta}</p>
              <p><strong>Valor recebido:</strong> {formatarPreco(detalhe.data.valor_recebido_centavos)}</p>
              <p><strong>Regra aplicada:</strong> #{detalhe.data.regra_id} · {detalhe.data.tipo_aplicado === "percentual"
                ? `${detalhe.data.percentual_aplicado}%` : `fixo ${formatarPreco(detalhe.data.valor_fixo_aplicado_centavos ?? 0)}`}</p>
              <p><strong>Valor do repasse:</strong> {formatarPreco(detalhe.data.valor_repasse_centavos)}</p>
              {detalhe.data.liquidado_em && (
                <p><strong>Liquidado:</strong> {formatarDataHora(detalhe.data.liquidado_em)} por {detalhe.data.liquidado_por_nome}</p>
              )}
              {detalhe.data.cancelado_em && (
                <p><strong>Cancelado:</strong> {formatarDataHora(detalhe.data.cancelado_em)}</p>
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}
