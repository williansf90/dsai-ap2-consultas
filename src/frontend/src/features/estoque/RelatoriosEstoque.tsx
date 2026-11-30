/** Relatórios e indicadores de estoque. */

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { listarIndicadores } from "./service";
import { formatarPreco } from "@/shared/datas";
import { ErroAdmin, Secao } from "@/features/clinicas/ListaAdmin";
import type { IndicadorEstoqueOut } from "./types";

export default function RelatoriosEstoque() {
  const [filtroUnidade, setFiltroUnidade] = useState<number | undefined>(undefined);
  const [dataInicio, setDataInicio] = useState("");
  const [dataFim, setDataFim] = useState("");

  const consulta = useQuery<IndicadorEstoqueOut>({
    queryKey: ["estoque-indicadores", filtroUnidade, dataInicio, dataFim],
    queryFn: () => listarIndicadores({ unidade_id: filtroUnidade, data_inicio: dataInicio || undefined, data_fim: dataFim || undefined }),
    retry: false,
  });

  return (
    <section>
      <h1>Relatórios de estoque</h1>
      <div className="formulario linha">
        <label>
          Unidade
          <select value={filtroUnidade ?? ""} onChange={(e) => setFiltroUnidade(e.target.value === "" ? undefined : Number(e.target.value))}>
            <option value="">Todas</option>
          </select>
        </label>
        <label>
          De
          <input type="date" value={dataInicio} onChange={(e) => setDataInicio(e.target.value)} />
        </label>
        <label>
          Até
          <input type="date" value={dataFim} onChange={(e) => setDataFim(e.target.value)} />
        </label>
      </div>
      <ErroAdmin erro={consulta.error} />

      <Secao titulo="Indicadores">
        <div className="indicadores">
          <div className="cartao indicador">
            <p className="rotulo">Valor total em estoque</p>
            <p className="valor">{consulta.data ? formatarPreco(consulta.data.valor_total_estoque_centavos) : "—"}</p>
          </div>
          <div className="cartao indicador">
            <p className="rotulo">Produtos ativos</p>
            <p className="valor">{consulta.data ? consulta.data.produtos_ativos : "—"}</p>
          </div>
          <div className="cartao indicador">
            <p className="rotulo">Abaixo do mínimo</p>
            <p className="valor">{consulta.data ? consulta.data.produtos_abaixo_minimo : "—"}</p>
          </div>
          <div className="cartao indicador">
            <p className="rotulo">Próximos do vencimento</p>
            <p className="valor">{consulta.data ? consulta.data.produtos_proximos_vencimento : "—"}</p>
          </div>
          <div className="cartao indicador">
            <p className="rotulo">Vencidos</p>
            <p className="valor">{consulta.data ? consulta.data.produtos_vencidos : "—"}</p>
          </div>
          <div className="cartao indicador">
            <p className="rotulo">Compras no período</p>
            <p className="valor">{consulta.data ? formatarPreco(consulta.data.compras_periodo_centavos) : "—"}</p>
          </div>
          <div className="cartao indicador">
            <p className="rotulo">Consumo no período</p>
            <p className="valor">{consulta.data ? formatarPreco(consulta.data.consumo_periodo_centavos) : "—"}</p>
          </div>
          <div className="cartao indicador">
            <p className="rotulo">Perdas no período</p>
            <p className="valor">{consulta.data ? formatarPreco(consulta.data.perdas_periodo_centavos) : "—"}</p>
          </div>
          <div className="cartao indicador">
            <p className="rotulo">Transferências pendentes</p>
            <p className="valor">{consulta.data ? consulta.data.transferencias_pendentes : "—"}</p>
          </div>
          <div className="cartao indicador">
            <p className="rotulo">Requisições aguardando aprovação</p>
            <p className="valor">{consulta.data ? consulta.data.requisicoes_aprovacao : "—"}</p>
          </div>
          <div className="cartao indicador">
            <p className="rotulo">Pedidos parcialmente recebidos</p>
            <p className="valor">{consulta.data ? consulta.data.pedidos_parcialmente_recebidos : "—"}</p>
          </div>
        </div>
      </Secao>
    </section>
  );
}
