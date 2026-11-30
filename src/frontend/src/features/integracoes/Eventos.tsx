/** Catálogo de eventos de saída com filtros, paginação e link para o detalhe. */

import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  listarEventos,
  obterEvento,
  type EventoSaidaOut,
  type EventoSaidaFiltro,
} from "./service";
import { Secao } from "@/features/clinicas/ListaAdmin";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Paginacao from "@/shared/ui/Paginacao";

export default function Eventos() {
  const [filtro, setFiltro] = useState<EventoSaidaFiltro & { pagina?: number; por_pagina?: number }>({
    pagina: 1,
    por_pagina: 20,
  });

  const consulta = useQuery({
    queryKey: ["integracoes-eventos", filtro],
    queryFn: () => listarEventos(filtro),
    retry: false,
  });

  const eventos = consulta.data ?? { itens: [], total: 0, pagina: 1, paginas: 1 };

  return (
    <section>
      <h1>Eventos de Negócio</h1>
      <Secao titulo="Filtros">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const form = e.currentTarget;
            setFiltro({
              nome_evento: (form.elements.namedItem("nome_evento") as HTMLInputElement).value || undefined,
              situacao: (form.elements.namedItem("situacao") as HTMLSelectElement).value || undefined,
              unidade_id:
                Number((form.elements.namedItem("unidade_id") as HTMLInputElement).value) ||
                undefined,
              data_inicio: (form.elements.namedItem("data_inicio") as HTMLInputElement).value || undefined,
              data_fim: (form.elements.namedItem("data_fim") as HTMLInputElement).value || undefined,
              pagina: 1,
              por_pagina: 20,
            });
          }}
        >
          <div className="formulario linha">
            <label>
              Nome do evento
              <input
                name="nome_evento"
                placeholder="ex.: appointment.created"
                value={filtro.nome_evento ?? ""}
                onChange={(e) => setFiltro({ ...filtro, nome_evento: e.target.value || undefined })}
              />
            </label>
            <label>
              Situação
              <select
                name="situacao"
                value={filtro.situacao ?? ""}
                onChange={(e) =>
                  setFiltro({ ...filtro, situacao: e.target.value || undefined })
                }
              >
                <option value="">Todas</option>
                <option value="pendente">Pendente</option>
                <option value="processado">Processado</option>
                <option value="falho">Falho</option>
              </select>
            </label>
            <label>
              Unidade (id)
              <input
                name="unidade_id"
                type="number"
                value={filtro.unidade_id !== undefined ? String(filtro.unidade_id) : ""}
                onChange={(e) =>
                  setFiltro({
                    ...filtro,
                    unidade_id: e.target.value ? Number(e.target.value) : undefined,
                  })
                }
              />
            </label>
            <label>
              De
              <input
                name="data_inicio"
                type="datetime-local"
                value={filtro.data_inicio ?? ""}
                onChange={(e) => setFiltro({ ...filtro, data_inicio: e.target.value || undefined })}
              />
            </label>
            <label>
              Até
              <input
                name="data_fim"
                type="datetime-local"
                value={filtro.data_fim ?? ""}
                onChange={(e) => setFiltro({ ...filtro, data_fim: e.target.value || undefined })}
              />
            </label>
            <div className="formulario linha">
              <button type="submit">Filtrar</button>
              <button
                type="button"
                onClick={() =>
                  setFiltro({ nome_evento: undefined, situacao: undefined, unidade_id: undefined, data_inicio: undefined, data_fim: undefined, pagina: 1, por_pagina: 20 })
                }
              >
                Limpar
              </button>
            </div>
          </div>
        </form>
      </Secao>

      <Secao titulo="Eventos">
        {consulta.isLoading && <span className="suave"> carregando…</span>}
        {consulta.error && <p className="erro">{(consulta.error as Error).message}</p>}
        {!consulta.isLoading && !consulta.error && eventos.itens.length === 0 && (
          <EstadoVazio
            titulo="Nenhum evento encontrado"
            descricao="Ajuste os filtros ou aguarde a geração de novos eventos pelos módulos do sistema."
          />
        )}
        {!consulta.isLoading && !consulta.error && eventos.itens.length > 0 && (
          <div>
            <table className="tabela">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Evento</th>
                  <th>Unidade</th>
                  <th>Entidade</th>
                  <th>Situação</th>
                  <th>Tentativas</th>
                  <th>Ocorrido em</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {eventos.itens.map((e) => (
                  <tr key={e.id}>
                    <td>{e.id}</td>
                    <td>{e.nome_evento}</td>
                    <td>{String(e.unidade_id ?? "—")}</td>
                    <td>
                      {e.tipo_entidade_origem ?? "—"} {e.entidade_origem_id !== null ? `#${e.entidade_origem_id}` : ""}
                    </td>
                    <td>{e.situacao}</td>
                    <td>{e.tentativas}</td>
                    <td>{e.ocorrido_em}</td>
                    <td>
                      <Link to={`/integracoes/eventos/${e.id}`} className="secundario">
                        Detalhe
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Paginacao
              pagina={eventos.pagina}
              paginas={eventos.paginas}
              resumo={`Página ${eventos.pagina} de ${eventos.paginas} · ${eventos.total} registro(s)`}
              aoMudar={(pagina) => setFiltro({ ...filtro, pagina })}
            />
          </div>
        )}
      </Secao>
    </section>
  );
}
