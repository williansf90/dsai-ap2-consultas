/** Saldos de estoque por produto e por lote, com alerta de abaixo do mínimo. */

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { listarSaldosProduto, listarSaldosLote } from "./service";
import type { SaldoProdutoOut, SaldoLoteOut } from "./types";
import { Secao } from "@/features/clinicas/ListaAdmin";

export default function SaldosEstoque() {
  const [unidadeId, setUnidadeId] = useState<number | undefined>(undefined);
  const [abaixoMinimo, setAbaixoMinimo] = useState(false);

  const saldosProduto = useQuery({
    queryKey: ["saldos-produto", unidadeId, abaixoMinimo],
    queryFn: () => listarSaldosProduto({ unidade_id: unidadeId, abaixo_minimo: abaixoMinimo }),
    retry: false,
  });

  const saldosLote = useQuery({
    queryKey: ["saldos-lote", unidadeId],
    queryFn: () => listarSaldosLote({ unidade_id: unidadeId }),
    retry: false,
  });

  return (
    <section>
      <h1>Saldos de estoque</h1>
      <div className="formulario linha">
        <label>
          Unidade
          <select value={unidadeId ?? ""} onChange={(e) => setUnidadeId(e.target.value === "" ? undefined : Number(e.target.value))}>
            <option value="">Todas</option>
          </select>
        </label>
        <label className="linha">
          <input
            type="checkbox"
            checked={abaixoMinimo}
            onChange={(e) => setAbaixoMinimo(e.target.checked)}
          />
          Apenas abaixo do mínimo
        </label>
      </div>

      <Secao titulo="Saldo por produto">
        <table className="tabela">
          <thead>
            <tr>
              <th>Produto</th>
              <th>Código</th>
              <th>Unidade</th>
              <th>Disponível</th>
              <th>Reservado</th>
              <th>Em trânsito</th>
              <th>Mínimo</th>
              <th>Ponto reposição</th>
              <th>Situação</th>
            </tr>
          </thead>
          <tbody>
            {saldosProduto.data?.map((s) => (
              <tr key={`${s.produto_id}-${s.unidade_id}`}>
                <td>{s.produto_nome}</td>
                <td>{s.codigo_interno}</td>
                <td>{s.unidade_nome}</td>
                <td>{s.saldo_disponivel}</td>
                <td>{s.saldo_reservado}</td>
                <td>{s.saldo_em_transito}</td>
                <td>{s.estoque_minimo}</td>
                <td>{s.ponto_reposicao}</td>
                <td>
                  {s.saldo_disponivel <= s.estoque_minimo && s.estoque_minimo > 0 ? (
                    <span className="badge alerta">Abaixo do mínimo</span>
                  ) : (
                    <span className="badge">OK</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {saldosProduto.data?.length === 0 && <p className="suave">Nenhum saldo encontrado.</p>}
      </Secao>

      <Secao titulo="Saldo por lote">
        <table className="tabela">
          <thead>
            <tr>
              <th>Lote</th>
              <th>Unidade</th>
              <th>Local</th>
              <th>Quantidade</th>
              <th>Validade</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {saldosLote.data?.map((s) => (
              <tr key={s.lote_id}>
                <td>{s.numero_lote}</td>
                <td>{s.unidade_id}</td>
                <td>{String(s.local_id ?? "—")}</td>
                <td>{s.quantidade}</td>
                <td>{s.data_validade ?? "—"}</td>
                <td>{s.status}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {saldosLote.data?.length === 0 && <p className="suave">Nenhum saldo de lote encontrado.</p>}
      </Secao>
    </section>
  );
}
