import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "@/shared/api";
import { diaLocal, formatarDataHora, formatarHora, formatarPreco } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";
import { ROTULO_FORMA, type Caixa } from "./tipos";

type UnidadeRef = { id: number; nome: string; endereco: string };

export default function CaixaDoDia() {
  const queryClient = useQueryClient();
  const [unidadeId, setUnidadeId] = useState<number | null>(null);
  const [data, setData] = useState(() => diaLocal(new Date().toISOString()));
  const unidades = useQuery({ queryKey: ["fila-unidades"], queryFn: () => api<UnidadeRef[]>("/fila/unidades") });
  const caixa = useQuery({
    queryKey: ["caixa", unidadeId, data],
    queryFn: () => api<Caixa>(`/pagamentos/caixa?unidade_id=${unidadeId}&data=${data}`),
    enabled: unidadeId !== null,
  });
  const confirmar = useMutation({
    mutationFn: (id: number) => api(`/pagamentos/${id}/confirmar`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["caixa"] }),
  });

  return (
    <section>
      <h1>Caixa do dia</h1>
      <div className="formulario linha">
        <label>
          Unidade
          <select value={unidadeId ?? ""} onChange={(e) => setUnidadeId(Number(e.target.value) || null)}>
            <option value="">Escolha…</option>
            {unidades.data?.map((u) => (
              <option key={u.id} value={u.id}>
                {u.nome}
              </option>
            ))}
          </select>
        </label>
        <label>
          Dia
          <input type="date" value={data} onChange={(e) => setData(e.target.value)} />
        </label>
      </div>
      {unidadeId === null && <EstadoVazio titulo="Escolha uma unidade para ver o caixa do dia." />}
      {unidadeId !== null && caixa.isLoading && <Spinner />}
      {caixa.error && <p role="alert" className="erro">{(caixa.error as Error).message}</p>}
      {caixa.data && (
        <>
          <article className="cartao">
            <h2>Total recebido hoje</h2>
            <ul>
              {(["cartao", "pix", "dinheiro"] as const).map((forma) => (
                <li key={forma}>
                  {ROTULO_FORMA[forma]}: <strong>{formatarPreco(caixa.data.totais[forma] ?? 0)}</strong>
                </li>
              ))}
            </ul>
          </article>
          <article className="cartao">
            <h2>Pendentes do dia</h2>
            {caixa.data.pendentes.length === 0 && <EstadoVazio titulo="Nenhum pagamento pendente neste dia." />}
            <div className="tabela-rolagem">
              <table className="tabela">
                <thead>
                  <tr>
                    <th>Horário</th>
                    <th>Paciente</th>
                    <th>Forma</th>
                    <th>Valor</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {caixa.data.pendentes.map((p) => (
                    <tr key={p.pagamento_id}>
                      <td>{formatarDataHora(p.inicio)}</td>
                      <td>{p.paciente}</td>
                      <td>{ROTULO_FORMA[p.forma] ?? p.forma}</td>
                      <td>{formatarPreco(p.valor_centavos)}</td>
                      <td>
                        <button
                          disabled={confirmar.isPending}
                          onClick={() => confirmar.mutate(p.pagamento_id)}
                        >
                          Confirmar recebimento
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {caixa.data.pendentes.some((p) => p.codigo_pix) && (
              <div className="cartao">
                <h3>Códigos Pix do dia</h3>
                <ul>
                  {caixa.data.pendentes
                    .filter((p) => p.codigo_pix)
                    .map((p) => (
                      <li key={p.pagamento_id}>
                        {p.paciente} · {formatarHora(p.inicio)} · <code>{p.codigo_pix}</code>
                      </li>
                    ))}
                </ul>
              </div>
            )}
            {confirmar.error && (
              <p role="alert" className="erro">
                {(confirmar.error as Error).message}
              </p>
            )}
          </article>
        </>
      )}
    </section>
  );
}
