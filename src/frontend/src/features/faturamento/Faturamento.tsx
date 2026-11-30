/** Página principal do módulo de faturamento: tabelas de honorários, catálogo TUSS,
 * autorizações, guias, lotes, glosas, recursos e recebimentos. */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "@/shared/api";
import { formatarData, formatarPreco } from "@/shared/datas";
import { ErroAdmin, Secao } from "@/features/clinicas/ListaAdmin";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";
import type {
  AutorizacaoIn,
  AutorizacaoOut,
  CatalogoTUSSOut,
  GlosaIn,
  GlosaOut,
  GuiaIn,
  GuiaOut,
  LoteIn,
  LoteOut,
  Pagina,
  RecursoIn,
  RecursoOut,
  RecebimentoIn,
  RecebimentoOut,
  TabelaHonorarioIn,
  TabelaHonorarioOut,
  UnidadeSimples,
} from "./tipos";
import {
  cancelarAutorizacao as svcCancelarAutorizacao,
  criarAutorizacao,
  criarGlosa,
  criarGuia,
  criarLote,
  criarRecurso,
  criarRecebimento,
  criarTabelaHonorario,
  editarTabelaHonorario,
  listarAutorizacoes,
  listarCatalogoTUSS,
  listarGlosas,
  listarGuias,
  listarLotes,
  listarRecursos,
  listarRecebimentos,
  listarTabelasHonorario,
  listarUnidades,
} from "./service";

type UnidadeRef = { id: number; nome: string };

function texto(nome: string, rotulo: string, valor: string, onChange: (v: string) => void) {
  return (
    <label key={nome}>
      {rotulo}
      <input value={valor} onChange={(e) => onChange(e.target.value)} required />
    </label>
  );
}

function numero(nome: string, rotulo: string, valor: number, onChange: (v: number) => void) {
  return (
    <label key={nome}>
      {rotulo}
      <input type="number" min={0} value={valor} onChange={(e) => onChange(Number(e.target.value) || 0)} />
    </label>
  );
}

function dataInput(nome: string, rotulo: string, valor: string, onChange: (v: string) => void) {
  return (
    <label key={nome}>
      {rotulo}
      <input type="date" value={valor} onChange={(e) => onChange(e.target.value)} required />
    </label>
  );
}

export default function Faturamento() {
  const queryClient = useQueryClient();
  const unidades = useQuery<UnidadeSimples[]>({
    queryKey: ["faturamento-unidades"],
    queryFn: () => listarUnidades(),
  });

  // ==================== Tabelas de honorários ====================
  const [tabelaForm, setTabelaForm] = useState<TabelaHonorarioIn>({
    convenio_id: 0,
    plano_id: 0,
    nome: "",
    versao: "1.0",
    vigencia_inicial: "",
    vigencia_final: null,
    ativo: true,
    itens: [],
  });
  const [tabelaEditandoId, setTabelaEditandoId] = useState<number | null>(null);
  const tabelas = useQuery<Pagina<TabelaHonorarioOut>>({
    queryKey: ["tabelas-honorario"],
    queryFn: () => listarTabelasHonorario(),
  });
  const atualizarTabelas = () => queryClient.invalidateQueries({ queryKey: ["tabelas-honorario"] });

  const criarTabela = useMutation({
    mutationFn: () => criarTabelaHonorario(tabelaForm),
    onSuccess: () => {
      setTabelaForm({
        convenio_id: 0,
        plano_id: 0,
        nome: "",
        versao: "1.0",
        vigencia_inicial: "",
        vigencia_final: null,
        ativo: true,
        itens: [],
      });
      atualizarTabelas();
    },
  });

  const editarTabela = useMutation({
    mutationFn: () => {
      if (tabelaEditandoId === null) throw new Error("nenhuma tabela selecionada");
      return editarTabelaHonorario(tabelaEditandoId, tabelaForm);
    },
    onSuccess: () => {
      setTabelaEditandoId(null);
      atualizarTabelas();
    },
  });

  // ==================== Catálogo TUSS ====================
  const [tussFiltro, setTussFiltro] = useState("");
  const catalogoTuss = useQuery<Pagina<CatalogoTUSSOut>>({
    queryKey: ["catalogo-tuss", tussFiltro],
    queryFn: () => listarCatalogoTUSS({ codigo_tuss: tussFiltro || undefined, pagina: 1 }),
  });

  // ==================== Autorizações ====================
  const [autorizacaoForm, setAutorizacaoForm] = useState<AutorizacaoIn>({
    convenio_id: 0,
    paciente_id: 0,
    numero_solicitacao: "",
    itens: [],
  });
  const autorizacoes = useQuery<Pagina<AutorizacaoOut>>({
    queryKey: ["autorizacoes"],
    queryFn: () => listarAutorizacoes(),
  });
  const atualizarAutorizacoes = () => queryClient.invalidateQueries({ queryKey: ["autorizacoes"] });

  const criarAutorizacaoMut = useMutation({
    mutationFn: () => criarAutorizacao(autorizacaoForm),
    onSuccess: () => {
      setAutorizacaoForm({ convenio_id: 0, paciente_id: 0, numero_solicitacao: "", itens: [] });
      atualizarAutorizacoes();
    },
  });

  // ==================== Guias ====================
  const [guiaForm, setGuiaForm] = useState<GuiaIn>({
    convenio_id: 0,
    paciente_id: 0,
    numero_guia: "",
    tipo_guia: "consulta",
    data_atendimento: "",
    data_emissao: "",
    itens: [],
  });
  const [guiaEditandoId, setGuiaEditandoId] = useState<number | null>(null);
  const guias = useQuery<Pagina<GuiaOut>>({
    queryKey: ["guias"],
    queryFn: () => listarGuias(),
  });
  const atualizarGuias = () => queryClient.invalidateQueries({ queryKey: ["guias"] });

  const criarGuiaMut = useMutation({
    mutationFn: () => criarGuia(guiaForm),
    onSuccess: () => {
      setGuiaForm({
        convenio_id: 0,
        paciente_id: 0,
        numero_guia: "",
        tipo_guia: "consulta",
        data_atendimento: "",
        data_emissao: "",
        itens: [],
      });
      atualizarGuias();
    },
  });

  // ==================== Lotes ====================
  const [loteForm, setLoteForm] = useState<LoteIn>({
    convenio_id: 0,
    numero_lote: "",
    competencia: "",
    status: "aberto",
  });
  const lotes = useQuery<Pagina<LoteOut>>({
    queryKey: ["lotes"],
    queryFn: () => listarLotes(),
  });
  const atualizarLotes = () => queryClient.invalidateQueries({ queryKey: ["lotes"] });

  const criarLoteMut = useMutation({
    mutationFn: () => criarLote(loteForm),
    onSuccess: () => {
      setLoteForm({ convenio_id: 0, numero_lote: "", competencia: "", status: "aberto" });
      atualizarLotes();
    },
  });

  const fecharLoteMut = useMutation({
    mutationFn: (id: number) => api(`/faturamento/lotes/${id}/fechar`, { method: "POST" }),
    onSuccess: atualizarLotes,
  });
  const reabrirLoteMut = useMutation({
    mutationFn: (id: number) => api(`/faturamento/lotes/${id}/reabrir`, { method: "POST" }),
    onSuccess: atualizarLotes,
  });

  // ==================== Glosas ====================
  const [glosaForm, setGlosaForm] = useState<GlosaIn>({
    guia_id: 0,
    tipo_glosa: "parcial",
    valor_apresentado_centavos: 0,
    valor_aprovado_centavos: 0,
    valor_glosado_centavos: 0,
    codigo_motivo: "",
    descricao_motivo: "",
    responsabilidade: "externa",
    data_recebimento: "",
  });
  const glosas = useQuery<Pagina<GlosaOut>>({
    queryKey: ["glosas"],
    queryFn: () => listarGlosas(),
  });
  const atualizarGlosas = () => queryClient.invalidateQueries({ queryKey: ["glosas"] });

  const criarGlosaMut = useMutation({
    mutationFn: () => criarGlosa(glosaForm),
    onSuccess: () => {
      setGlosaForm({
        guia_id: 0,
        tipo_glosa: "parcial",
        valor_apresentado_centavos: 0,
        valor_aprovado_centavos: 0,
        valor_glosado_centavos: 0,
        codigo_motivo: "",
        descricao_motivo: "",
        responsabilidade: "externa",
        data_recebimento: "",
      });
      atualizarGlosas();
    },
  });

  // ==================== Recursos ====================
  const [recursoForm, setRecursoForm] = useState<RecursoIn>({
    guia_id: 0,
    valor_solicitado_centavos: 0,
    status: "preparado",
  });
  const [recursoGlosaId, setRecursoGlosaId] = useState<number | null>(null);
  const recursos = useQuery<Pagina<RecursoOut>>({
    queryKey: ["recursos"],
    queryFn: () => listarRecursos(),
  });
  const atualizarRecursos = () => queryClient.invalidateQueries({ queryKey: ["recursos"] });

  const criarRecursoMut = useMutation({
    mutationFn: () => {
      const payload = {
        glosa_id: recursoGlosaId ?? 0,
        guia_id: recursoForm.guia_id,
        valor_solicitado_centavos: recursoForm.valor_solicitado_centavos,
        status: recursoForm.status,
        protocolo: recursoForm.protocolo,
        destinatario: recursoForm.destinatario,
        fundamentacao: recursoForm.fundamentacao,
      };
      return criarRecurso(payload as Parameters<typeof criarRecurso>[0]);
    },
    onSuccess: () => {
      setRecursoForm({ guia_id: 0, valor_solicitado_centavos: 0, status: "preparado" });
      setRecursoGlosaId(null);
      atualizarRecursos();
    },
  });

  // ==================== Recebimentos ====================
  const [recebimentoForm, setRecebimentoForm] = useState<RecebimentoIn>({
    lote_id: 0,
    valor_recebido_centavos: 0,
    data_recebimento: "",
    status: "pendente",
  });
  const recebimentos = useQuery<Pagina<RecebimentoOut>>({
    queryKey: ["recebimentos"],
    queryFn: () => listarRecebimentos(),
  });
  const atualizarRecebimentos = () => queryClient.invalidateQueries({ queryKey: ["recebimentos"] });

  const criarRecebimentoMut = useMutation({
    mutationFn: () => criarRecebimento(recebimentoForm),
    onSuccess: () => {
      setRecebimentoForm({ lote_id: 0, valor_recebido_centavos: 0, data_recebimento: "", status: "pendente" });
      atualizarRecebimentos();
    },
  });

  return (
    <section>
      <h1>Faturamento de Convênios (TISS)</h1>

      {/* ==================== Tabelas de honorários ==================== */}
      <Secao titulo="Tabelas de honorários">
        <form
          className="formulario duas-colunas"
          onSubmit={(e: FormEvent) => {
            e.preventDefault();
            tabelaEditandoId === null ? criarTabela.mutate() : editarTabela.mutate();
          }}
        >
          {texto("nome", "Nome da tabela", tabelaForm.nome, (v) =>
            setTabelaForm({ ...tabelaForm, nome: v }),
          )}
          {texto("versao", "Versão", tabelaForm.versao, (v) =>
            setTabelaForm({ ...tabelaForm, versao: v }),
          )}
          <label>
            Convênio
            <select
              value={String(tabelaForm.convenio_id)}
              onChange={(e) =>
                setTabelaForm({ ...tabelaForm, convenio_id: Number(e.target.value) })
              }
              required
            >
              <option value="">Escolha…</option>
              {unidades.data?.map((u) => (
                <option key={u.id} value={u.id}>{u.nome}</option>
              ))}
            </select>
          </label>
          {dataInput("vigencia", "Vigência inicial", tabelaForm.vigencia_inicial, (v) =>
            setTabelaForm({ ...tabelaForm, vigencia_inicial: v }),
          )}
          {tabelaEditandoId !== null && (
            <button type="button" className="secundario" onClick={() => setTabelaEditandoId(null)}>
              Cancelar
            </button>
          )}
          <ErroAdmin erro={tabelaEditandoId === null ? criarTabela.error : editarTabela.error} />
          <button type="submit">
            {tabelaEditandoId !== null ? "Salvar tabela" : "Cadastrar tabela de honorários"}
          </button>
        </form>
        {tabelas.isLoading && <Spinner />}
        {tabelas.error && <p className="erro">{(tabelas.error as Error).message}</p>}
        {tabelas.data && (
          <>
            <div className="tabela-rolagem">
              <table className="tabela">
                <thead>
                  <tr>
                    <th>Nome</th>
                    <th>Versão</th>
                    <th>Vigência</th>
                    <th>Situação</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {tabelas.data.itens.map((t) => (
                    <tr key={t.id}>
                      <td>{t.nome}</td>
                      <td>{t.versao}</td>
                      <td>{formatarData(t.vigencia_inicial)}</td>
                      <td>
                        {t.ativo ? <span className="badge">Ativa</span> : <span className="badge">Encerrada</span>}
                      </td>
                      <td className="acoes">
                        <button
                          className="secundario"
                          onClick={() => {
                            setTabelaForm({
                              unidade_id: t.unidade_id ?? null,
                              convenio_id: t.convenio_id,
                              plano_id: t.plano_id,
                              nome: t.nome,
                              versao: t.versao,
                              vigencia_inicial: t.vigencia_inicial,
                              vigencia_final: t.vigencia_final,
                              ativo: t.ativo,
                              itens: t.itens,
                            });
                            setTabelaEditandoId(t.id);
                          }}
                        >
                          Editar
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {tabelas.data.itens.length === 0 && <EstadoVazio titulo="Nenhuma tabela de honorários cadastrada." />}
          </>
        )}
      </Secao>

      {/* ==================== Catálogo TUSS ==================== */}
      <Secao titulo="Catálogo TUSS">
        <div className="formulario linha">
          {texto("busca", "Buscar código ou descrição", tussFiltro, (v) => setTussFiltro(v))}
        </div>
        {catalogoTuss.isLoading && <Spinner />}
        {catalogoTuss.error && <p className="erro">{(catalogoTuss.error as Error).message}</p>}
        <div className="tabela-rolagem">
          <table className="tabela">
            <thead>
              <tr>
                <th>Código TUSS</th>
                <th>Descrição</th>
                <th>Grupo</th>
                <th>Subgrupo</th>
                <th>Versão</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {catalogoTuss.data?.itens.map((c) => (
                <tr key={c.id}>
                  <td>{c.codigo_tuss}</td>
                  <td>{c.descricao}</td>
                  <td>{c.grupo ?? "—"}</td>
                  <td>{c.subgrupo ?? "—"}</td>
                  <td>{c.versao_origem}</td>
                  <td>{c.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {catalogoTuss.data?.itens.length === 0 && !catalogoTuss.isLoading && (
          <EstadoVazio titulo="Nenhum procedimento TUSS encontrado." />
        )}
      </Secao>

      {/* ==================== Autorizações ==================== */}
      <Secao titulo="Autorizações">
        <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          criarAutorizacaoMut.mutate();
        }}>
          {texto("numero", "Número da solicitação", autorizacaoForm.numero_solicitacao, (v) =>
            setAutorizacaoForm({ ...autorizacaoForm, numero_solicitacao: v }),
          )}
          <label>
            Convênio
            <select
              value={String(autorizacaoForm.convenio_id)}
              onChange={(e) =>
                setAutorizacaoForm({ ...autorizacaoForm, convenio_id: Number(e.target.value) })
              }
              required
            >
              <option value="">Escolha…</option>
              {unidades.data?.map((u) => (
                <option key={u.id} value={u.id}>{u.nome}</option>
              ))}
            </select>
          </label>
          {numero("paciente", "Paciente (id)", autorizacaoForm.paciente_id, (v) =>
            setAutorizacaoForm({ ...autorizacaoForm, paciente_id: v }),
          )}
          <label>
            Itens (JSON)
            <textarea
              value={JSON.stringify(autorizacaoForm.itens)}
              onChange={(e) => {
                try {
                  setAutorizacaoForm({ ...autorizacaoForm, itens: JSON.parse(e.target.value) });
                } catch {
                  /* aguardando JSON válido */
                }
              }}
              rows={2}
              placeholder='[{"codigo_tuss":"40101019","descricao":"Consulta","quantidade":1,"valor_solicitado_centavos":20000}]'
            />
          </label>
          <ErroAdmin erro={criarAutorizacaoMut.error} />
          <button type="submit">Criar autorização</button>
        </form>
        {autorizacoes.isLoading && <Spinner />}
        {autorizacoes.error && <p className="erro">{(autorizacoes.error as Error).message}</p>}
        {autorizacoes.data && (
          <>
            <div className="tabela-rolagem">
              <table className="tabela">
                <thead>
                  <tr>
                    <th>Nº solicitação</th>
                    <th>Convênio</th>
                    <th>Paciente</th>
                    <th>Status</th>
                    <th>Protocolo</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {autorizacoes.data.itens.map((a) => (
                    <tr key={a.id}>
                      <td>{a.numero_solicitacao}</td>
                      <td>{String(a.convenio_id)}</td>
                      <td>{String(a.paciente_id)}</td>
                      <td>{a.status}</td>
                      <td>{a.protocolo ?? "—"}</td>
                      <td className="acoes">
                        <button
                          className="secundario"
                          onClick={() => svcCancelarAutorizacao(a.id).then(atualizarAutorizacoes)}
                        >
                          Cancelar
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {autorizacoes.data.itens.length === 0 && (
              <EstadoVazio titulo="Nenhuma autorização cadastrada." />
            )}
          </>
        )}
      </Secao>

      {/* ==================== Guias ==================== */}
      <Secao titulo="Guias de faturamento">
        <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          if (guiaEditandoId === null) {
            criarGuiaMut.mutate();
          } else {
            api(`/faturamento/guias/${guiaEditandoId}`, {
              method: "PATCH",
              body: JSON.stringify(guiaForm),
            }).then(() => {
              setGuiaEditandoId(null);
              atualizarGuias();
            });
          }
        }}>
          {texto("numero", "Número da guia", guiaForm.numero_guia, (v) =>
            setGuiaForm({ ...guiaForm, numero_guia: v }),
          )}
          <label>
            Tipo
            <select value={guiaForm.tipo_guia} onChange={(e) =>
              setGuiaForm({ ...guiaForm, tipo_guia: e.target.value })}>
              <option value="consulta">Consulta</option>
              <option value="SP-SADT">SP/SADT</option>
            </select>
          </label>
          {dataInput("atendimento", "Data atendimento", guiaForm.data_atendimento, (v) =>
            setGuiaForm({ ...guiaForm, data_atendimento: v }),
          )}
          {dataInput("emissao", "Data emissão", guiaForm.data_emissao, (v) =>
            setGuiaForm({ ...guiaForm, data_emissao: v }),
          )}
          <label>
            Itens (JSON)
            <textarea
              value={JSON.stringify(guiaForm.itens)}
              onChange={(e) => {
                try {
                  setGuiaForm({ ...guiaForm, itens: JSON.parse(e.target.value) });
                } catch {
                  /* aguardando JSON válido */
                }
              }}
              rows={2}
              placeholder='[{"codigo_tuss":"40101019","descricao":"Consulta","quantidade":1,"valor_unitario_centavos":20000,"valor_total_centavos":20000}]'
            />
          </label>
          {guiaEditandoId !== null && (
            <button type="button" className="secundario" onClick={() => setGuiaEditandoId(null)}>
              Cancelar
            </button>
          )}
          <ErroAdmin erro={criarGuiaMut.error} />
          <button type="submit">{guiaEditandoId !== null ? "Salvar guia" : "Gerar guia"}</button>
        </form>
        {guias.isLoading && <Spinner />}
        {guias.error && <p className="erro">{(guias.error as Error).message}</p>}
        {guias.data && (
          <>
            <div className="tabela-rolagem">
              <table className="tabela">
                <thead>
                  <tr>
                    <th>Nº guia</th>
                    <th>Tipo</th>
                    <th>Data atendimento</th>
                    <th>Situação</th>
                    <th>Valor bruto</th>
                    <th>Valor aprovado</th>
                    <th>Valor glosado</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {guias.data.itens.map((g) => (
                    <tr key={g.id}>
                      <td>{g.numero_guia}</td>
                      <td>{g.tipo_guia}</td>
                      <td>{formatarData(g.data_atendimento)}</td>
                      <td>{g.situacao}</td>
                      <td>{formatarPreco(g.valor_bruto_centavos)}</td>
                      <td>{formatarPreco(g.valor_aprovado_centavos)}</td>
                      <td>{formatarPreco(g.valor_glosado_centavos)}</td>
                      <td className="acoes">
                        <button
                          className="secundario"
                          onClick={() => {
                            setGuiaForm({
                              unidade_id: g.unidade_id ?? null,
                              convenio_id: g.convenio_id,
                              plano_id: g.plano_id ?? undefined,
                              carteirinha_id: g.carteirinha_id ?? undefined,
                              paciente_id: g.paciente_id,
                              profissional_solicitante_id: g.profissional_solicitante_id ?? undefined,
                              profissional_executante_id: g.profissional_executante_id ?? undefined,
                              consulta_id: g.consulta_id ?? undefined,
                              autorizacao_id: g.autorizacao_id ?? undefined,
                              numero_guia: g.numero_guia,
                              tipo_guia: g.tipo_guia,
                              data_atendimento: g.data_atendimento,
                              data_emissao: g.data_emissao,
                              itens: g.itens.map((i) => ({
                                codigo_tuss: i.codigo_tuss,
                                descricao: i.descricao,
                                versao_tabela: i.versao_tabela ?? undefined,
                                quantidade: i.quantidade,
                                valor_unitario_centavos: i.valor_unitario_centavos,
                                valor_total_centavos: i.valor_total_centavos,
                                valor_aprovado_centavos: i.valor_aprovado_centavos,
                                valor_glosado_centavos: i.valor_glosado_centavos,
                              })),
                            });
                            setGuiaEditandoId(g.id);
                          }}
                        >
                          Editar
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {guias.data.itens.length === 0 && <EstadoVazio titulo="Nenhuma guia cadastrada." />}
          </>
        )}
      </Secao>

      {/* ==================== Lotes ==================== */}
      <Secao titulo="Lotes de faturamento">
        <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          criarLoteMut.mutate();
        }}>
          {texto("numero", "Número do lote", loteForm.numero_lote, (v) =>
            setLoteForm({ ...loteForm, numero_lote: v }),
          )}
          {texto("competencia", "Competência (YYYY-MM)", loteForm.competencia, (v) =>
            setLoteForm({ ...loteForm, competencia: v.replace(/\D/g, "").slice(0, 7) }),
          )}
          <label>
            Convênio
            <select
              value={String(loteForm.convenio_id)}
              onChange={(e) =>
                setLoteForm({ ...loteForm, convenio_id: Number(e.target.value) })
              }
              required
            >
              <option value="">Escolha…</option>
              {unidades.data?.map((u) => (
                <option key={u.id} value={u.id}>{u.nome}</option>
              ))}
            </select>
          </label>
          <label>
            Status
            <select value={loteForm.status} onChange={(e) => setLoteForm({ ...loteForm, status: e.target.value })}>
              <option value="aberto">Aberto</option>
              <option value="fechado">Fechado</option>
              <option value="transmitido">Transmitido</option>
              <option value="aceito">Aceito</option>
              <option value="rejeitado">Rejeitado</option>
              <option value="reaberto">Reaberto</option>
            </select>
          </label>
          <ErroAdmin erro={criarLoteMut.error} />
          <button type="submit">Criar lote</button>
        </form>
        {lotes.isLoading && <Spinner />}
        {lotes.error && <p className="erro">{(lotes.error as Error).message}</p>}
        {lotes.data && (
          <>
            <div className="tabela-rolagem">
              <table className="tabela">
                <thead>
                  <tr>
                    <th>Nº lote</th>
                    <th>Competência</th>
                    <th>Status</th>
                    <th>Guias</th>
                    <th>Valor bruto</th>
                    <th>Valor aprovado</th>
                    <th>Valor glosado</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {lotes.data.itens.map((l) => (
                    <tr key={l.id}>
                      <td>{l.numero_lote}</td>
                      <td>{l.competencia}</td>
                      <td>{l.status}</td>
                      <td>{l.total_guias}</td>
                      <td>{formatarPreco(l.valor_bruto_centavos)}</td>
                      <td>{formatarPreco(l.valor_aprovado_centavos)}</td>
                      <td>{formatarPreco(l.valor_glosado_centavos)}</td>
                      <td className="acoes">
                        {l.status === "aberto" && (
                          <>
                            <button
                              className="secundario"
                              onClick={() => fecharLoteMut.mutate(l.id)}
                            >
                              Fechar
                            </button>
                            <button
                              className="secundario"
                              onClick={() => reabrirLoteMut.mutate(l.id)}
                            >
                              Reabrir
                            </button>
                          </>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {lotes.data.itens.length === 0 && <EstadoVazio titulo="Nenhum lote cadastrado." />}
          </>
        )}
      </Secao>

      {/* ==================== Glosas ==================== */}
      <Secao titulo="Glosas">
        <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          criarGlosaMut.mutate();
        }}>
          {numero("guia", "Guia (id)", glosaForm.guia_id, (v) =>
            setGlosaForm({ ...glosaForm, guia_id: v }),
          )}
          {numero("valor", "Valor apresentado (centavos)", glosaForm.valor_apresentado_centavos, (v) =>
            setGlosaForm({ ...glosaForm, valor_apresentado_centavos: v }),
          )}
          {numero("glosado", "Valor glosado (centavos)", glosaForm.valor_glosado_centavos, (v) =>
            setGlosaForm({ ...glosaForm, valor_glosado_centavos: v }),
          )}
          {texto("motivo", "Código do motivo", glosaForm.codigo_motivo, (v) =>
            setGlosaForm({ ...glosaForm, codigo_motivo: v }),
          )}
          {texto("descricao", "Descrição do motivo", glosaForm.descricao_motivo, (v) =>
            setGlosaForm({ ...glosaForm, descricao_motivo: v }),
          )}
          <label>
            Responsabilidade
            <select value={glosaForm.responsabilidade} onChange={(e) =>
              setGlosaForm({ ...glosaForm, responsabilidade: e.target.value })}>
              <option value="externa">Externa</option>
              <option value="interna">Interna</option>
            </select>
          </label>
          {dataInput("recebimento", "Data recebimento", glosaForm.data_recebimento, (v) =>
            setGlosaForm({ ...glosaForm, data_recebimento: v }),
          )}
          <ErroAdmin erro={criarGlosaMut.error} />
          <button type="submit">Registrar glosa</button>
        </form>
        {glosas.isLoading && <Spinner />}
        {glosas.error && <p className="erro">{(glosas.error as Error).message}</p>}
        {glosas.data && (
          <>
            <div className="tabela-rolagem">
              <table className="tabela">
                <thead>
                  <tr>
                    <th>Guia</th>
                    <th>Tipo</th>
                    <th>Apresentado</th>
                    <th>Glosado</th>
                    <th>Motivo</th>
                    <th>Status</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {glosas.data.itens.map((g) => (
                    <tr key={g.id}>
                      <td>{String(g.guia_id)}</td>
                      <td>{g.tipo_glosa}</td>
                      <td>{formatarPreco(g.valor_apresentado_centavos)}</td>
                      <td>{formatarPreco(g.valor_glosado_centavos)}</td>
                      <td>{g.codigo_motivo} — {g.descricao_motivo}</td>
                      <td>{g.status}</td>
                      <td className="acoes">
                        <button
                          className="secundario"
                          onClick={() => {
                            setRecursoGlosaId(g.id);
                            setRecursoForm({
                              guia_id: g.guia_id,
                              valor_solicitado_centavos: g.valor_glosado_centavos,
                              status: "preparado",
                            });
                          }}
                        >
                          Criar recurso
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {glosas.data.itens.length === 0 && <EstadoVazio titulo="Nenhuma glosa registrada." />}
          </>
        )}
      </Secao>

      {/* ==================== Recursos (formulario quando uma glosa eh selecionada) ==================== */}
      {recursoGlosaId !== null && (
        <Secao titulo={`Recurso — glosa #${recursoGlosaId}`}>
          <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
            e.preventDefault();
            criarRecursoMut.mutate();
          }}>
            {numero("guia", "Guia (id)", recursoForm.guia_id, (v) =>
              setRecursoForm({ ...recursoForm, guia_id: v }),
            )}
            {numero("valor", "Valor solicitado (centavos)", recursoForm.valor_solicitado_centavos ?? 0, (v) =>
              setRecursoForm({ ...recursoForm, valor_solicitado_centavos: v }),
            )}
            {texto("protocolo", "Protocolo", recursoForm.protocolo ?? "", (v) =>
              setRecursoForm({ ...recursoForm, protocolo: v }),
            )}
            {texto("destinatario", "Destinatário", recursoForm.destinatario ?? "", (v) =>
              setRecursoForm({ ...recursoForm, destinatario: v }),
            )}
            <label>
              Fundamentação
              <textarea
                value={recursoForm.fundamentacao ?? ""}
                onChange={(e) => setRecursoForm({ ...recursoForm, fundamentacao: e.target.value })}
                rows={2}
              />
            </label>
            <button type="button" className="secundario" onClick={() => setRecursoGlosaId(null)}>
              Cancelar
            </button>
            <ErroAdmin erro={criarRecursoMut.error} />
            <button type="submit">Criar recurso</button>
          </form>
        </Secao>
      )}
      <Secao titulo="Lista de recursos">
        {recursos.isLoading && <Spinner />}
        {recursos.error && <p className="erro">{(recursos.error as Error).message}</p>}
        {recursos.data && (
          <>
            <div className="tabela-rolagem">
              <table className="tabela">
                <thead>
                  <tr>
                    <th>Glosa</th>
                    <th>Guia</th>
                    <th>Valor solicitado</th>
                    <th>Valor recuperado</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {recursos.data.itens.map((r) => (
                    <tr key={r.id}>
                      <td>{String(r.glosa_id)}</td>
                      <td>{String(r.guia_id)}</td>
                      <td>{formatarPreco(r.valor_solicitado_centavos)}</td>
                      <td>{formatarPreco(r.valor_recuperado_centavos)}</td>
                      <td>{r.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {recursos.data.itens.length === 0 && <EstadoVazio titulo="Nenhum recurso cadastrado." />}
          </>
        )}
      </Secao>

      {/* ==================== Recebimentos ==================== */}
      <Secao titulo="Recebimentos (conciliação)">
        <form className="formulario duas-colunas" onSubmit={(e: FormEvent) => {
          e.preventDefault();
          criarRecebimentoMut.mutate();
        }}>
          {numero("lote", "Lote (id)", recebimentoForm.lote_id, (v) =>
            setRecebimentoForm({ ...recebimentoForm, lote_id: v }),
          )}
          {numero("valor", "Valor recebido (centavos)", recebimentoForm.valor_recebido_centavos, (v) =>
            setRecebimentoForm({ ...recebimentoForm, valor_recebido_centavos: v }),
          )}
          {dataInput("recebimento", "Data recebimento", recebimentoForm.data_recebimento, (v) =>
            setRecebimentoForm({ ...recebimentoForm, data_recebimento: v }),
          )}
          <label>
            Status
            <select value={recebimentoForm.status} onChange={(e) =>
              setRecebimentoForm({ ...recebimentoForm, status: e.target.value })}>
              <option value="pendente">Pendente</option>
              <option value="conciliado">Conciliado</option>
              <option value="divergente">Divergente</option>
              <option value="estornado">Estornado</option>
            </select>
          </label>
          <ErroAdmin erro={criarRecebimentoMut.error} />
          <button type="submit">Registrar recebimento</button>
        </form>
        {recebimentos.isLoading && <Spinner />}
        {recebimentos.error && <p className="erro">{(recebimentos.error as Error).message}</p>}
        {recebimentos.data && (
          <>
            <div className="tabela-rolagem">
              <table className="tabela">
                <thead>
                  <tr>
                    <th>Lote</th>
                    <th>Valor recebido</th>
                    <th>Data</th>
                    <th>Status</th>
                    <th>Diferença</th>
                  </tr>
                </thead>
                <tbody>
                  {recebimentos.data.itens.map((r) => (
                    <tr key={r.id}>
                      <td>{String(r.lote_id)}</td>
                      <td>{formatarPreco(r.valor_recebido_centavos)}</td>
                      <td>{formatarData(r.data_recebimento)}</td>
                      <td>{r.status}</td>
                      <td>{r.diferenca_centavos != null ? formatarPreco(r.diferenca_centavos) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {recebimentos.data.itens.length === 0 && <EstadoVazio titulo="Nenhum recebimento registrado." />}
          </>
        )}
      </Secao>
    </section>
  );
}
