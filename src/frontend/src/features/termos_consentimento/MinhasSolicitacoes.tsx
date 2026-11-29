/** Histórico de solicitações de aceite do paciente autenticado.
 *
 * Endpoint: GET /api/termos-consentimento/minhas-solicitacoes.
 * Permissão: apenas o próprio paciente (exige_perfil("paciente")).
 */
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import { ROTULOS_STATUS, CLASSE_STATUS, type SolicitacaoAceiteList } from "./tipos";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Paginacao from "@/shared/ui/Paginacao";
import Spinner from "@/shared/ui/Spinner";

export default function MinhasSolicitacoes() {
  const [status, setStatus] = useState("");
  const [pagina, setPagina] = useState(1);

  const { data, isLoading, error } = useQuery<{
    itens: SolicitacaoAceiteList[];
    total: number;
    pagina: number;
    paginas: number;
  }>({
    queryKey: ["minhas-solicitacoes", status, pagina],
    queryFn: () =>
      api<{
        itens: SolicitacaoAceiteList[];
        total: number;
        pagina: number;
        paginas: number;
      }>(
        `/termos-consentimento/minhas-solicitacoes?${new URLSearchParams({
          ...(status ? { status } : {}),
          pagina: String(pagina),
        })}`
      ),
    enabled: true,
  });

  function aoFiltrar() {
    setPagina(1);
  }

  return (
    <section>
      <h1>Meus termos de consentimento</h1>
      <p className="suave">
        Histórico das solicitações de aceite e recusa de termos vinculadas ao seu prontuário.
      </p>

      <div className="relatorio-filtros">
        <label className="campo">
          Situação
          <select
            aria-label="Situação"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPagina(1);
            }}
          >
            <option value="">Todas</option>
            <option value="pendente">Pendente</option>
            <option value="aceito">Aceito</option>
            <option value="recusado">Recusado</option>
            <option value="expirado">Expirado</option>
          </select>
        </label>
      </div>

      {isLoading && <Spinner rotulo="Carregando solicitações…" />}
      {error && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}

      {data && data.total === 0 && (
        <EstadoVazio
          titulo="Nenhuma solicitação de termo encontrada."
          descricao="Os termos disponibilizados a você aparecerão aqui com a respectiva situação."
        />
      )}

      {data && data.total > 0 && (
        <>
          <ul className="documentos-lista">
            {data.itens.map((solicitacao) => (
              <li key={solicitacao.id} className="cartao">
                <p className="fila-topo">
                  <strong>{solicitacao.titulo}</strong>
                  <span className={CLASSE_STATUS[solicitacao.status]}>
                    {ROTULOS_STATUS[solicitacao.status]}
                  </span>
                </p>
                <p className="suave">
                  {solicitacao.categoria} · Versão {solicitacao.numero_versao} ·{" "}
                  Solicitado em {formatarDataHora(solicitacao.criado_em)}
                  {solicitacao.data_resposta && (
                    <>
                      · Respondido em {formatarDataHora(solicitacao.data_resposta)}
                    </>
                  )}
                </p>
                {solicitacao.status === "pendente" && (
                  <p className="suave">
                    Aguardando sua decisão. Expira em{" "}
                    {formatarDataHora(solicitacao.data_expiracao)}.
                  </p>
                )}
              </li>
            ))}
          </ul>
          <Paginacao
            pagina={data.pagina}
            paginas={data.paginas}
            aoMudar={setPagina}
            resumo={`${data.total} solicitação(ões) — página ${data.pagina} de ${data.paginas}`}
          />
        </>
      )}
    </section>
  );
}
