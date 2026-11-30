/** Dashboard do módulo de estoque: indicadores e entrada para os sub-módulos. */

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { listarIndicadores } from "./service";
import { formatarPreco } from "@/shared/datas";
import { ErroAdmin, Secao } from "@/features/clinicas/ListaAdmin";

export type NavegacaoItem = { para: string; rotulo: string };

export default function DashboardEstoque() {
  const [filtroUnidade, setFiltroUnidade] = useState<number | undefined>(undefined);
  const consulta = useQuery({
    queryKey: ["estoque-indicadores", filtroUnidade],
    queryFn: () => listarIndicadores({ unidade_id: filtroUnidade }),
    retry: false,
  });

  const modulos: NavegacaoItem[] = [
    { para: "/estoque/produtos", rotulo: "Produtos / insumos" },
    { para: "/estoque/fornecedores", rotulo: "Fornecedores" },
    { para: "/estoque/saldos", rotulo: "Saldos por produto" },
    { para: "/estoque/lotes", rotulo: "Lotes e validade" },
    { para: "/estoque/movimentacoes", rotulo: "Movimentações / ajustes" },
    { para: "/estoque/requisicoes", rotulo: "Requisições de compra" },
    { para: "/estoque/pedidos", rotulo: "Pedidos de compra" },
    { para: "/estoque/recebimentos", rotulo: "Recebimentos" },
    { para: "/estoque/transferencias", rotulo: "Transferências" },
    { para: "/estoque/inventarios", rotulo: "Inventário físico" },
    { para: "/estoque/kits", rotulo: "Kits de consumo" },
    { para: "/estoque/consumo", rotulo: "Consumo clínico" },
  ];

  return (
    <section>
      <h1>Estoque e compras</h1>
      <Secao titulo="Visão geral">
        <label>
          Filtrar por unidade
          <select
            value={filtroUnidade ?? ""}
            onChange={(e) => setFiltroUnidade(e.target.value === "" ? undefined : Number(e.target.value))}
          >
            <option value="">Todas</option>
          </select>
          {consulta.isLoading && <span className="suave"> carregando…</span>}
        </label>
        <ErroAdmin erro={consulta.error} />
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
        </div>
      </Secao>
      <Secao titulo="Módulos">
        <ul className="modulos">
          {modulos.map((m) => (
            <li key={m.para}>
              <Link to={m.para}>{m.rotulo}</Link>
            </li>
          ))}
        </ul>
      </Secao>
    </section>
  );
}
