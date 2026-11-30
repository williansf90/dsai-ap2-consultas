/** Gerenciamento de tokens de API: listagem, criação (segredo exibido uma vez) e revogação. */

import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  listarTokens,
  criarToken,
  revogarToken,
  type TokenAPIOut,
} from "./service";
import { Secao } from "@/features/clinicas/ListaAdmin";
import EstadoVazio from "@/shared/ui/EstadoVazio";

export default function Tokens() {
  const queryClient = useQueryClient();

  const consulta = useQuery({
    queryKey: ["integracoes-tokens"],
    queryFn: listarTokens,
    retry: false,
  });

  const [tokenPuro, setTokenPuro] = useState<string | null>(null);
  const [tokenCriado, setTokenCriado] = useState<TokenAPIOut | null>(null);

  const criarMutacao = useMutation({
    mutationFn: criarToken,
    onSuccess: (resultado) => {
      setTokenPuro(resultado.token);
      setTokenCriado(resultado);
      queryClient.invalidateQueries({ queryKey: ["integracoes-tokens"] });
    },
  });

  const revogarMutacao = useMutation({
    mutationFn: revogarToken,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integracoes-tokens"] });
    },
  });

  const tokens = consulta.data ?? [];

  return (
    <section>
      <h1>Tokens de API</h1>
      <Secao titulo="Criar token de API">
        {tokenCriado && tokenPuro ? (
          <>
            <div className="alerta-sucesso">
              <p>Token criado com sucesso. Copie o valor abaixo: ele será exibido apenas esta vez.</p>
              <code className="token-puro">{tokenPuro}</code>
              <button
                className="secundario"
                onClick={() => {
                  setTokenPuro(null);
                  setTokenCriado(null);
                }}
              >
                Fechar
              </button>
            </div>
          </>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const dados = {
                nome: (form.elements.namedItem("nome") as HTMLInputElement).value,
                finalidade: (form.elements.namedItem("finalidade") as HTMLInputElement).value,
                escopos: Array.from(
                  (form.elements.namedItem("escopos") as HTMLSelectElement).selectedOptions,
                ).map((o) => o.value),
                expira_em: (form.elements.namedItem("expira_em") as HTMLInputElement).value || null,
                unidade_id:
                  Number((form.elements.namedItem("unidade_id") as HTMLInputElement).value) ||
                  null,
              };
              criarMutacao.mutate(dados as any);
            }}
          >
            <div className="formulario linha">
              <label>
                Nome
                <input name="nome" required minLength={1} maxLength={120} />
              </label>
              <label>
                Finalidade
                <input name="finalidade" required minLength={1} maxLength={120} />
              </label>
            </div>
            <div className="formulario linha">
              <label>
                Escopos
                <select name="escopos" multiple size={5}>
                  <option value="appointments:read">appointments:read</option>
                  <option value="appointments:write">appointments:write</option>
                  <option value="availability:read">availability:read</option>
                  <option value="patients:read">patients:read</option>
                  <option value="professionals:read">professionals:read</option>
                  <option value="clinics:read">clinics:read</option>
                  <option value="events:read">events:read</option>
                  <option value="payments:read">payments:read</option>
                </select>
                <p className="suave">Selecione um ou mais escopos.</p>
              </label>
            </div>
            <div className="formulario linha">
              <label>
                Expira em (opcional)
                <input name="expira_em" type="datetime-local" />
              </label>
              <label>
                Unidade (id, opcional)
                <input name="unidade_id" type="number" min="1" />
              </label>
            </div>
            <div className="formulario linha">
              <button
                type="submit"
                disabled={criarMutacao.isPending}
                className={criarMutacao.isPending ? "desabilitado" : undefined}
              >
                {criarMutacao.isPending ? "Criando…" : "Criar token"}
              </button>
            </div>
            {criarMutacao.error && (
              <div role="alert" className="erro">
                {(criarMutacao.error as Error).message}
              </div>
            )}
          </form>
        )}
      </Secao>

      <Secao titulo="Tokens existentes">
        {consulta.isLoading && <span className="suave"> carregando…</span>}
        {consulta.error && <p className="erro">{(consulta.error as Error).message}</p>}
        {!consulta.isLoading && !consulta.error && tokens.length === 0 && (
          <EstadoVazio
            titulo="Nenhum token cadastrado"
            descricao="Crie um token para permitir que sistemas externos acessem a API."
          />
        )}
        {!consulta.isLoading && !consulta.error && tokens.length > 0 && (
          <table className="tabela">
            <thead>
              <tr>
                <th>Nome</th>
                <th>Finalidade</th>
                <th>Escopos</th>
                <th>Unidade</th>
                <th>Ativo</th>
                <th>Último uso</th>
                <th>Criado em</th>
                <th>Ações</th>
              </tr>
            </thead>
            <tbody>
              {tokens.map((t) => (
                <tr key={t.id}>
                  <td>{t.nome}</td>
                  <td>{t.finalidade}</td>
                  <td>{t.escopos.join(", ") || "—"}</td>
                  <td>{String(t.unidade_id ?? "sistema")}</td>
                  <td>{t.ativo ? "Sim" : "Não"}</td>
                  <td>{t.ultimo_uso_em ?? "—"}</td>
                  <td>{t.criado_em}</td>
                  <td>
                    {t.ativo && (
                      <button
                        onClick={() => revogarMutacao.mutate(t.id)}
                        disabled={revogarMutacao.isPending}
                        className="destructivo"
                      >
                        Revogar
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Secao>
    </section>
  );
}
