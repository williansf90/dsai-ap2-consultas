import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { UnidadeRef } from "@/features/atendimento/tipos";
import { api } from "@/shared/api";
import { useAuth } from "@/shared/auth";
import { diaLocal, formatarDataHora, somarDias } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Paginacao from "@/shared/ui/Paginacao";
import Spinner from "@/shared/ui/Spinner";
import type { PaginaAuditoria, UsuarioResponsavel } from "./tipos";

const ROTULOS_ACAO: Record<string, string> = {
  "convenio.criar": "Cadastro de convênio",
  "convenio.editar": "Edição de convênio",
  "convenio.desativar": "Desativação de convênio",
  "plano.criar": "Cadastro de plano",
  "plano.editar": "Edição de plano",
  "convenio.associar_unidade": "Associação de convênio a unidade",
  "convenio.desassociar_unidade": "Desassociação de convênio de unidade",
  "convenio.associar_profissional": "Associação de convênio a profissional",
  "convenio.desassociar_profissional": "Desassociação de convênio de profissional",
  "pagamento.confirmar": "Confirmação de pagamento",
  "pagamento.estornar": "Estorno de pagamento",
  "consulta.cancelar": "Cancelamento de consulta",
  "consulta.remarcar": "Remarcação de consulta",
  "consulta.check_in": "Check-in de paciente",
  "consulta.finalizar": "Finalização de atendimento",
  "consulta.faltou": "Registro de falta",
  "prontuario.consultar": "Consulta ao prontuário",
  "anamnese.criar": "Criação de anamnese",
  "anamnese.submeter": "Submissão de anamnese",
  "anamnese.corrigir": "Correção de anamnese (nova versão)",
  "anamnese.revisar": "Revisão de anamnese",
  "anamnese.consultar": "Acesso profissional à anamnese",
  "documento.enviar": "Envio de documento pelo paciente",
  "documento.consultar": "Consulta aos documentos do paciente",
  "documento.baixar": "Download de documento",
};

const ROTULOS_ENTIDADE: Record<string, string> = {
  convenio: "Convênio",
  plano: "Plano",
  pagamento: "Pagamento",
  consulta: "Consulta",
  paciente: "Paciente",
  anamnese: "Anamnese",
  documento: "Documento",
};

/** Detalhes objetivos do registro, como "chave: valor". */
function detalhesComoTexto(detalhes: Record<string, unknown>): string {
  return Object.entries(detalhes)
    .map(([chave, valor]) => `${chave}: ${String(valor)}`)
    .join(" · ");
}

/** Trilha de auditoria (admin e recepção). Admin vê todas as unidades; recepção, só as vinculadas. */
export default function Auditoria() {
  const { usuario } = useAuth();
  const ehAdmin = usuario?.perfil === "admin";
  const [inicio, setInicio] = useState(() => somarDias(diaLocal(new Date().toISOString()), -6));
  const [fim, setFim] = useState(() => diaLocal(new Date().toISOString()));
  const [responsavel, setResponsavel] = useState("");
  const [acao, setAcao] = useState("");
  const [unidade, setUnidade] = useState("");
  const [entidade, setEntidade] = useState("");
  const [pagina, setPagina] = useState(1);

  const { data: unidades } = useQuery({
    queryKey: ["auditoria", "unidades"],
    queryFn: () => api<UnidadeRef[]>("/fila/unidades"),
  });
  const unidadeAtiva = unidade || (!ehAdmin && unidades?.[0] ? String(unidades[0].id) : "");

  const { data: responsaveis } = useQuery({
    queryKey: ["auditoria", "usuarios"],
    queryFn: () => api<UsuarioResponsavel[]>("/auditoria/usuarios"),
  });

  const { data, isLoading, error } = useQuery({
    queryKey: ["auditoria", inicio, fim, responsavel, acao, unidadeAtiva, entidade, pagina],
    queryFn: () => {
      const params = new URLSearchParams({ data_inicio: inicio, data_fim: fim, pagina: String(pagina) });
      if (responsavel) params.set("usuario_id", responsavel);
      if (acao) params.set("acao", acao);
      if (unidadeAtiva) params.set("unidade_id", unidadeAtiva);
      if (entidade) params.set("entidade", entidade);
      return api<PaginaAuditoria>(`/auditoria?${params}`);
    },
    enabled: Boolean(inicio && fim && (ehAdmin || unidadeAtiva)),
  });

  /** Aplica um filtro e volta à primeira página. */
  function aoFiltrar(definir: (valor: string) => void) {
    return (valor: string) => {
      definir(valor);
      setPagina(1);
    };
  }

  return (
    <section>
      <h1>Auditoria</h1>
      <p className="suave">
        Registro de ações sensíveis, do mais recente para o mais antigo. O admin consulta todas as
        unidades; a recepção, somente as unidades vinculadas.
      </p>

      <div className="relatorio-filtros">
        <label className="campo">
          Data inicial
          <input
            type="date"
            aria-label="Data inicial"
            value={inicio}
            onChange={(e) => e.target.value && aoFiltrar(setInicio)(e.target.value)}
          />
        </label>
        <label className="campo">
          Data final
          <input
            type="date"
            aria-label="Data final"
            value={fim}
            onChange={(e) => e.target.value && aoFiltrar(setFim)(e.target.value)}
          />
        </label>
        <label className="campo">
          Usuário responsável
          <select aria-label="Usuário responsável" value={responsavel} onChange={(e) => aoFiltrar(setResponsavel)(e.target.value)}>
            <option value="">Todos</option>
            {(responsaveis ?? []).map((u) => (
              <option key={u.id} value={u.id}>
                {u.nome}
              </option>
            ))}
          </select>
        </label>
        <label className="campo">
          Ação
          <select aria-label="Ação" value={acao} onChange={(e) => aoFiltrar(setAcao)(e.target.value)}>
            <option value="">Todas</option>
            {Object.entries(ROTULOS_ACAO).map(([valor, rotulo]) => (
              <option key={valor} value={valor}>
                {rotulo}
              </option>
            ))}
          </select>
        </label>
        <label className="campo">
          Unidade
          <select aria-label="Unidade" value={unidadeAtiva} onChange={(e) => aoFiltrar(setUnidade)(e.target.value)}>
            {ehAdmin && <option value="">Todas as unidades</option>}
            {(unidades ?? []).map((u) => (
              <option key={u.id} value={u.id}>
                {u.nome}
              </option>
            ))}
          </select>
        </label>
        <label className="campo">
          Entidade
          <select aria-label="Entidade" value={entidade} onChange={(e) => aoFiltrar(setEntidade)(e.target.value)}>
            <option value="">Todas</option>
            {Object.entries(ROTULOS_ENTIDADE).map(([valor, rotulo]) => (
              <option key={valor} value={valor}>
                {rotulo}
              </option>
            ))}
          </select>
        </label>
      </div>

      {isLoading && <Spinner />}
      {error && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}

      {data && data.total === 0 && (
        <EstadoVazio titulo="Nenhum registro de auditoria para os filtros escolhidos." />
      )}

      {data && data.total > 0 && (
        <>
          <div className="tabela-rolagem">
            <table>
              <caption className="sr-only">Registros da trilha de auditoria</caption>
              <thead>
                <tr>
                  <th scope="col">Data e hora</th>
                  <th scope="col">Responsável</th>
                  <th scope="col">Ação</th>
                  <th scope="col">Entidade</th>
                  <th scope="col">Unidade</th>
                  <th scope="col">Detalhes</th>
                </tr>
              </thead>
              <tbody>
                {data.itens.map((item) => (
                  <tr key={item.id}>
                    <td>{formatarDataHora(item.criado_em)}</td>
                    <td>
                      {item.usuario_nome ?? "Sistema"}
                      <span className="badge">{item.perfil}</span>
                    </td>
                    <td>{ROTULOS_ACAO[item.acao] ?? item.acao}</td>
                    <td>
                      {ROTULOS_ENTIDADE[item.entidade] ?? item.entidade}
                      {item.entidade_id !== null && <span className="suave"> #{item.entidade_id}</span>}
                    </td>
                    <td>{item.unidade_nome ?? "—"}</td>
                    <td className="suave">{detalhesComoTexto(item.detalhes)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Paginacao
            pagina={data.pagina}
            paginas={data.paginas}
            aoMudar={setPagina}
            resumo={`${data.total} registro(s) — página ${data.pagina} de ${data.paginas}`}
          />
        </>
      )}
    </section>
  );
}
