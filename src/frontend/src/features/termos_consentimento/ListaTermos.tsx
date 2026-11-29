/** Listagem de modelos de termos de consentimento (clínica).
 *
 * Perfis autorizados: admin, recepcao, profissional.
 * Filtros: categoria, ativo, unidade_id. Paginação.
 * Ações: ativar, desativar, editar.
 */
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import { ROTULOS_STATUS, TermoConsentimentoList, type PaginaTermos } from "./tipos";
import { listarTermos, ativarTermo, desativarTermo } from "./service";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Paginacao from "@/shared/ui/Paginacao";
import Spinner from "@/shared/ui/Spinner";

export default function ListaTermos() {
  const [categoria, setCategoria] = useState("");
  const [ativo, setAtivo] = useState<"" | "true" | "false">("");
  const [unidadeId, setUnidadeId] = useState("");
  const [pagina, setPagina] = useState(1);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const { data, isLoading, error } = useQuery<PaginaTermos>({
    queryKey: ["termos", categoria, ativo, unidadeId, pagina],
    queryFn: () =>
      listarTermos({
        categoria: categoria || undefined,
        ativo: ativo === "" ? undefined : ativo === "true",
        unidade_id: unidadeId ? Number(unidadeId) : undefined,
        pagina,
      }),
    enabled: true,
  });

  const mutar = useMutation({
    mutationFn: ({ id, ativo: a }: { id: number; ativo: boolean }) =>
      (a ? ativarTermo(id) : desativarTermo(id)).then(() => ({ id, ativo: a })),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["termos"] });
    },
  });

  function aoFiltrar() {
    setPagina(1);
  }

  return (
    <section>
      <h1>Termos de consentimento</h1>
      <p className="suave">
        Cadastre, edite e gerencie modelos de termos de consentimento. Só modelos ativos podem ser
        disponibilizados a pacientes.
      </p>

      <div className="relatorio-filtros">
        <label className="campo">
          Categoria
          <input
            aria-label="Categoria"
            value={categoria}
            onChange={(e) => setCategoria(e.target.value)}
          />
        </label>
        <label className="campo">
          Situação
          <select
            aria-label="Situação"
            value={ativo}
            onChange={(e) => setAtivo(e.target.value as "" | "true" | "false")}
          >
            <option value="">Todos</option>
            <option value="true">Ativo</option>
            <option value="false">Inativo</option>
          </select>
        </label>
        <label className="campo">
          Unidade
          <input
            aria-label="Unidade"
            type="number"
            value={unidadeId}
            onChange={(e) => setUnidadeId(e.target.value)}
          />
        </label>
        <button onClick={aoFiltrar}>Filtrar</button>
      </div>

      {isLoading && <Spinner rotulo="Carregando termos…" />}
      {error && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}

      {data && data.total === 0 && (
        <EstadoVazio
          titulo="Nenhum termo de consentimento encontrado."
          descricao="Ajuste os filtros ou cadastre um novo modelo."
          acao={
            <Link to="/termos-consentimento/cadastrar" className="botao">
              Cadastrar termo
            </Link>
          }
        />
      )}

      {data && data.total > 0 && (
        <>
          <ul className="documentos-lista">
            {data.itens.map((termo) => (
              <li key={termo.id} className="cartao">
                <p className="fila-topo">
                  <strong>{termo.titulo}</strong>
                  <span className="badge">{termo.categoria}</span>
                  <span className={termo.ativo ? "status status-aceito" : "status status-expirado"}>
                    {termo.ativo ? "Ativo" : "Inativo"}
                  </span>
                </p>
                <p className="suave">
                  Versão {termo.numero_versao} · Unidade {termo.unidade_nome ?? termo.unidade_id} ·{" "}
                  Criado em {formatarDataHora(termo.criado_em)}
                </p>
                <p className="acoes">
                  <Link to={`/termos-consentimento/${termo.id}/editar`} className="secundario">
                    Editar
                  </Link>
                  <button
                    className="secundario"
                    onClick={() =>
                      mutar.mutate({ id: termo.id, ativo: !termo.ativo })
                    }
                    disabled={mutar.isPending}
                  >
                    {termo.ativo ? "Desativar" : "Ativar"}
                  </button>
                </p>
              </li>
            ))}
          </ul>
          <Paginacao
            pagina={data.pagina}
            paginas={data.paginas}
            aoMudar={setPagina}
            resumo={`${data.total} termo(s) — página ${data.pagina} de ${data.paginas}`}
          />
        </>
      )}
    </section>
  );
}
