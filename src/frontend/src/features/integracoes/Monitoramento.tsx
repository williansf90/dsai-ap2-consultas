/** Monitoramento de integrações: fila de tarefas, entregas, execuções e erros recentes. */

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/shared/api";
import { Secao } from "@/features/clinicas/ListaAdmin";
import EstadoVazio from "@/shared/ui/EstadoVazio";

type ItemLista = { id: number; [key: string]: unknown };

export default function Monitoramento() {
  const [filtroUnidade, setFiltroUnidade] = useState<number | undefined>(undefined);

  const entregas = useQuery({
    queryKey: ["monitoramento-entregas", filtroUnidade],
    queryFn: () =>
      api<ItemLista[]>(
        `/integracoes/webhooks/1/entregas?unidade_id=${filtroUnidade ?? ""}`,
      ),
    enabled: false,
    retry: false,
  });

  return (
    <section>
      <h1>Monitoramento</h1>
      <Secao titulo="Filtros">
        <label>
          Unidade
          <select
            value={filtroUnidade ?? ""}
            onChange={(e) =>
              setFiltroUnidade(e.target.value === "" ? undefined : Number(e.target.value))
            }
          >
            <option value="">Todas</option>
            <option value="1">Unidade 1</option>
            <option value="2">Unidade 2</option>
          </select>
        </label>
      </Secao>

      <Secao titulo="Entregas de webhook">
        {entregas.isLoading && <span className="suave"> carregando…</span>}
        {entregas.error && <p className="erro">{(entregas.error as Error).message}</p>}
        {!entregas.isLoading && !entregas.error && entregas.data && entregas.data.length === 0 && (
          <EstadoVazio titulo="Nenhuma entrega" descricao="Não há entregas de webhook registradas." />
        )}
      </Secao>

      <Secao titulo="Execuções de automação">
        <EstadoVazio
          titulo="Execuções de automação"
          descricao="As execuções de automação são registradas pelo worker de integrações."
        />
      </Secao>

      <Secao titulo="Tarefas pendentes">
        <EstadoVazio
          titulo="Tarefas pendentes"
          descricao="Não há tarefas na fila de processamento."
        />
      </Secao>

      <Secao titulo="Erros recentes">
        <EstadoVazio
          titulo="Erros recentes"
          descricao="Não há erros recentes registrados."
        />
      </Secao>
    </section>
  );
}
