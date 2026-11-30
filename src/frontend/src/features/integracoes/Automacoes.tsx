/** Central de automações: criação, edição, ativa/desativa, teste e execuções. */

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  listarAutomacoes,
  criarAutomacao,
  editarAutomacao,
  ativarAutomacao,
  desativarAutomacao,
  listarExecucoesAutomacao,
  testarAutomacao,
  type AutomacaoOut,
  type AutomacaoCreate,
  type CondicaoAutomacaoIn,
  type AcaoAutomacaoIn,
} from "./service";
import { Secao } from "@/features/clinicas/ListaAdmin";
import EstadoVazio from "@/shared/ui/EstadoVazio";

export default function Automacoes() {
  const queryClient = useQueryClient();

  const consulta = useQuery({
    queryKey: ["integracoes-automacoes"],
    queryFn: () => listarAutomacoes(),
    retry: false,
  });

  const [editando, setEditando] = useState<AutomacaoOut | null>(null);
  const [execucoesAberta, setExecucoesAberta] = useState<number | null>(null);
  const [statusTeste, setStatusTeste] = useState<{ mensagem: string } | null>(null);
  const [condicoes, setCondicoes] = useState<CondicaoAutomacaoIn[]>([
    { campo: "", operador: "", valor: "" },
  ]);
  const [acoes, setAcoes] = useState<AcaoAutomacaoIn[]>([{ tipo: "", parametros: {} }]);

  const automacoes = consulta.data ?? [];

  const criarMutacao = useMutation({
    mutationFn: criarAutomacao,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integracoes-automacoes"] });
      setEditando(null);
      setCondicoes([{ campo: "", operador: "", valor: "" }]);
      setAcoes([{ tipo: "", parametros: {} }]);
    },
  });

  const editarMutacao = useMutation({
    mutationFn: ({ id, dados }: { id: number; dados: any }) => editarAutomacao(id, dados),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integracoes-automacoes"] });
      setEditando(null);
    },
  });

  const ativarMutacao = useMutation({
    mutationFn: ativarAutomacao,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["integracoes-automacoes"] }),
  });

  const desativarMutacao = useMutation({
    mutationFn: desativarAutomacao,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["integracoes-automacoes"] }),
  });

  const testarMutacao = useMutation({
    mutationFn: testarAutomacao,
    onSuccess: (resultado) => {
      setStatusTeste(resultado);
      queryClient.invalidateQueries({ queryKey: ["integracoes-automacoes"] });
    },
  });

  const adicionarCondicao = () =>
    setCondicoes([...condicoes, { campo: "", operador: "", valor: "" }]);
  const removerCondicao = (i: number) =>
    setCondicoes(condicoes.filter((_, idx) => idx !== i));
  const adicionarAcao = () => setAcoes([...acoes, { tipo: "", parametros: {} }]);
  const removerAcao = (i: number) => setAcoes(acoes.filter((_, idx) => idx !== i));

  return (
    <section>
      <h1>Automações</h1>
      <Secao titulo="Criar automação">
        {editando ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const dados: any = {
                nome: (form.elements.namedItem("nome") as HTMLInputElement).value || undefined,
                descricao: (form.elements.namedItem("descricao") as HTMLInputElement).value || null,
                evento_disparador: (form.elements.namedItem("evento_disparador") as HTMLInputElement).value || undefined,
                unidade_id: (form.elements.namedItem("unidade_id") as HTMLInputElement).value || null,
                condicoes: condicoes.filter((c) => c.campo && c.operador),
                acoes: acoes.filter((a) => a.tipo),
              };
              editarMutacao.mutate({ id: editando!.id, dados });
            }}
          >
            <div className="formulario linha">
              <label>
                Nome
                <input name="nome" defaultValue={editando.nome} required />
              </label>
              <label>
                Evento disparador
                <input
                  name="evento_disparador"
                  defaultValue={editando.evento_disparador}
                  required
                />
              </label>
              <label>
                Descrição
                <input name="descricao" defaultValue={editando.descricao ?? ""} />
              </label>
              <label>
                Unidade (id, opcional)
                <input name="unidade_id" type="number" defaultValue={String(editando.unidade_id ?? "")} />
              </label>
            </div>
            <div className="formulario">
              <h3>Condições</h3>
              {condicoes.map((c, i) => (
                <div key={i} className="condicao linha">
                  <label>
                    Campo
                    <input
                      value={c.campo}
                      onChange={(ev) => {
                        const n = [...condicoes];
                        n[i] = { ...n[i], campo: ev.target.value };
                        setCondicoes(n);
                      }}
                    />
                  </label>
                  <label>
                    Operador
                    <input
                      value={c.operador}
                      onChange={(ev) => {
                        const n = [...condicoes];
                        n[i] = { ...n[i], operador: ev.target.value };
                        setCondicoes(n);
                      }}
                    />
                  </label>
                  <label>
                    Valor
                    <input
                      value={String(c.valor)}
                      onChange={(ev) => {
                        const n = [...condicoes];
                        n[i] = { ...n[i], valor: ev.target.value };
                        setCondicoes(n);
                      }}
                    />
                  </label>
                  <button type="button" onClick={() => removerCondicao(i)}>Remover</button>
                </div>
              ))}
              <button type="button" onClick={adicionarCondicao}>+ Adicionar condição</button>
            </div>
            <div className="formulario">
              <h3>Ações</h3>
              {acoes.map((a, i) => (
                <div key={i} className="acao linha">
                  <label>
                    Tipo
                    <input
                      value={a.tipo}
                      onChange={(ev) => {
                        const n = [...acoes];
                        n[i] = { ...n[i], tipo: ev.target.value };
                        setAcoes(n);
                      }}
                    />
                  </label>
                  <label>
                    Parâmetros (JSON)
                    <input
                      value={JSON.stringify(a.parametros)}
                      onChange={(ev) => {
                        try {
                          const n = [...acoes];
                          n[i] = { ...n[i], parametros: JSON.parse(ev.target.value || "{}") };
                          setAcoes(n);
                        } catch {}
                      }}
                    />
                  </label>
                  <button type="button" onClick={() => removerAcao(i)}>Remover</button>
                </div>
              ))}
              <button type="button" onClick={adicionarAcao}>+ Adicionar ação</button>
            </div>
            <div className="formulario linha">
              <button type="submit" disabled={editarMutacao.isPending}>
                Salvar alterações
              </button>
              <button
                type="button"
                onClick={() => setEditando(null)}
                className="secundario"
              >
                Cancelar
              </button>
            </div>
          </form>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const dados: AutomacaoCreate = {
                nome: (form.elements.namedItem("nome") as HTMLInputElement).value,
                descricao: (form.elements.namedItem("descricao") as HTMLInputElement).value || null,
                evento_disparador: (form.elements.namedItem("evento_disparador") as HTMLInputElement).value,
                unidade_id: Number((form.elements.namedItem("unidade_id") as HTMLInputElement).value) || null,
                condicoes: condicoes.filter((c) => c.campo && c.operador),
                acoes: acoes.filter((a) => a.tipo),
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
                Evento disparador
                <input
                  name="evento_disparador"
                  placeholder="ex.: appointment.created"
                  required
                />
              </label>
              <label>
                Descrição
                <input name="descricao" />
              </label>
              <label>
                Unidade (id, opcional)
                <input name="unidade_id" type="number" min="1" />
              </label>
            </div>
            <div className="formulario">
              <h3>Condições</h3>
              {condicoes.map((c, i) => (
                <div key={i} className="condicao linha">
                  <label>
                    Campo
                    <input
                      value={c.campo}
                      onChange={(ev) => {
                        const n = [...condicoes];
                        n[i] = { ...n[i], campo: ev.target.value };
                        setCondicoes(n);
                      }}
                    />
                  </label>
                  <label>
                    Operador
                    <input
                      value={c.operador}
                      onChange={(ev) => {
                        const n = [...condicoes];
                        n[i] = { ...n[i], operador: ev.target.value };
                        setCondicoes(n);
                      }}
                    />
                  </label>
                  <label>
                    Valor
                    <input
                      value={String(c.valor)}
                      onChange={(ev) => {
                        const n = [...condicoes];
                        n[i] = { ...n[i], valor: ev.target.value };
                        setCondicoes(n);
                      }}
                    />
                  </label>
                  <button type="button" onClick={() => removerCondicao(i)}>Remover</button>
                </div>
              ))}
              <button type="button" onClick={adicionarCondicao}>+ Adicionar condição</button>
            </div>
            <div className="formulario">
              <h3>Ações</h3>
              {acoes.map((a, i) => (
                <div key={i} className="acao linha">
                  <label>
                    Tipo
                    <input
                      value={a.tipo}
                      onChange={(ev) => {
                        const n = [...acoes];
                        n[i] = { ...n[i], tipo: ev.target.value };
                        setAcoes(n);
                      }}
                    />
                  </label>
                  <label>
                    Parâmetros (JSON)
                    <input
                      value={JSON.stringify(a.parametros)}
                      onChange={(ev) => {
                        try {
                          const n = [...acoes];
                          n[i] = { ...n[i], parametros: JSON.parse(ev.target.value || "{}") };
                          setAcoes(n);
                        } catch {}
                      }}
                    />
                  </label>
                  <button type="button" onClick={() => removerAcao(i)}>Remover</button>
                </div>
              ))}
              <button type="button" onClick={adicionarAcao}>+ Adicionar ação</button>
            </div>
            <div className="formulario linha">
              <button type="submit" disabled={criarMutacao.isPending}>
                {criarMutacao.isPending ? "Criando…" : "Criar automação"}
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

      <Secao titulo="Automações cadastradas">
        {consulta.isLoading && <span className="suave"> carregando…</span>}
        {consulta.error && <p className="erro">{(consulta.error as Error).message}</p>}
        {!consulta.isLoading && !consulta.error && automacoes.length === 0 && (
          <EstadoVazio
            titulo="Nenhuma automação cadastrada"
            descricao="Crie uma automação para reagir a eventos de negócio."
          />
        )}
        {!consulta.isLoading && !consulta.error && automacoes.length > 0 && (
          <table className="tabela">
            <thead>
              <tr>
                <th>Nome</th>
                <th>Evento disparador</th>
                <th>Unidade</th>
                <th>Situação</th>
                <th>Criado em</th>
                <th>Ações</th>
              </tr>
            </thead>
            <tbody>
              {automacoes.map((a) => (
                <tr key={a.id}>
                  <td>{a.nome}</td>
                  <td>{a.evento_disparador}</td>
                  <td>{String(a.unidade_id ?? "—")}</td>
                  <td>{a.ativo ? "Ativa" : "Inativa"}</td>
                  <td>{a.criado_em}</td>
                  <td>
                    {a.ativo ? (
                      <button onClick={() => desativarMutacao.mutate(a.id)} className="destructivo">
                        Desativar
                      </button>
                    ) : (
                      <button onClick={() => ativarMutacao.mutate(a.id)}>Ativar</button>
                    )}
                    <button onClick={() => setEditando(a)}>Editar</button>
                    <button onClick={() => testarMutacao.mutate(a.id)}>Testar</button>
                    <button onClick={() => setExecucoesAberta(a.id)}>Execuções</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Secao>

      {statusTeste && (
        <Secao titulo="Resultado do teste">
          <p>{statusTeste.mensagem}</p>
          <button
            onClick={() => setStatusTeste(null)}
            className="secundario"
          >
            Fechar
          </button>
        </Secao>
      )}

      {execucoesAberta !== null && (
        <Secao
          titulo={`Execuções da automação #${execucoesAberta}`}
        >
          <button
            onClick={() => setExecucoesAberta(null)}
            className="secundario"
          >
            Fechar
          </button>
        </Secao>
      )}
    </section>
  );
}
