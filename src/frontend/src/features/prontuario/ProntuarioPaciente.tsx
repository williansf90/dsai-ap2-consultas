import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ROTULO_STATUS } from "@/features/agendamento/tipos";
import DocumentosProntuario from "@/features/documentos/DocumentosProntuario";
import TermosProntuario from "@/features/termos_consentimento/TermosProntuario";
import { api } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import { useAuth } from "@/shared/auth";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Paginacao from "@/shared/ui/Paginacao";
import Spinner from "@/shared/ui/Spinner";
import type { AtendimentoDetalhe, AtendimentoItem, ProntuarioPagina } from "./tipos";

/** Detalhe do atendimento: busca a anotação quando autorizada; sem acesso, mostra a negação. */
function DetalheAtendimento({
  pacienteId,
  item,
  aberto,
}: {
  pacienteId: string | undefined;
  item: AtendimentoItem;
  aberto: boolean;
}) {
  const { data: detalhe, isLoading, error } = useQuery({
    queryKey: ["prontuario", pacienteId, "detalhe", item.consulta_id],
    queryFn: () =>
      api<AtendimentoDetalhe>(`/prontuario/pacientes/${pacienteId}/consultas/${item.consulta_id}`),
    enabled: aberto && item.anotacao_autorizada,
  });

  if (!aberto) return null;
  return (
    <>
      {!item.anotacao_autorizada && (
        <p role="alert" className="erro">
          Você não tem acesso à anotação deste atendimento.
        </p>
      )}
      {item.anotacao_autorizada && isLoading && <p className="suave">Carregando anotação…</p>}
      {item.anotacao_autorizada && error && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}
      {item.anotacao_autorizada && detalhe && (
        <p className="prontuario-anotacao">
          <strong>Anotação do atendimento:</strong> {detalhe.anotacao ?? "Sem anotação."}
        </p>
      )}
    </>
  );
}

/** Prontuário eletrônico do paciente: linha do tempo do histórico, somente leitura. */
export default function ProntuarioPaciente() {
  const { pacienteId } = useParams();
  const { usuario } = useAuth();
  const [inicio, setInicio] = useState("");
  const [fim, setFim] = useState("");
  const [pagina, setPagina] = useState(1);
  const [abertaId, setAbertaId] = useState<number | null>(null);

  /** Acesso apenas ao próprio prontuário (paciente) ou a qualquer prontuário (profissional). */
  const ePróprio = usuario?.perfil === "paciente" && String(usuario.id) === pacienteId;
  const eProfissional = usuario?.perfil === "profissional";
  const podeVer = Boolean(pacienteId) && (ePróprio || eProfissional);

  // useQuery deve ser chamado antes de qualquer retorno antecipado (Regras de Hooks).
  // O parâmetro enabled controla se a busca realmente ocorre.
  const { data, isLoading, error } = useQuery({
    queryKey: ["prontuario", pacienteId, inicio, fim, pagina],
    queryFn: () => {
      const params = new URLSearchParams({ pagina: String(pagina) });
      if (inicio) params.set("data_inicio", inicio);
      if (fim) params.set("data_fim", fim);
      return api<ProntuarioPagina>(`/prontuario/pacientes/${pacienteId}?${params}`);
    },
    enabled: podeVer,
  });

  if (!podeVer) {
    return (
      <section>
        <h1>Prontuário do paciente</h1>
        <p className="erro" role="alert">
          Você não tem acesso a este prontuário. Pacientes só podem consultar o próprio prontuário.
        </p>
      </section>
    );
  }

  /** Aplica um filtro e volta à primeira página. */
  function aoFiltrar(definir: (valor: string) => void) {
    return (valor: string) => {
      definir(valor);
      setPagina(1);
    };
  }

  const itemAberta = data?.itens.find((i) => i.consulta_id === abertaId);

  return (
    <section>
      <h1>Prontuário do paciente</h1>
      {data && (
        <p className="cartao prontuario-paciente">
          <strong>{data.paciente.nome}</strong>
          {data.paciente.cpf && <span className="suave"> · CPF {data.paciente.cpf}</span>}
        </p>
      )}

      <DocumentosProntuario pacienteId={pacienteId} />
      <TermosProntuario pacienteId={pacienteId} />

      <div className="relatorio-filtros">
        <label className="campo">
          Data inicial
          <input
            type="date"
            aria-label="Data inicial"
            value={inicio}
            onChange={(e) => aoFiltrar(setInicio)(e.target.value)}
          />
        </label>
        <label className="campo">
          Data final
          <input
            type="date"
            aria-label="Data final"
            value={fim}
            onChange={(e) => aoFiltrar(setFim)(e.target.value)}
          />
        </label>
      </div>

      {isLoading && <Spinner />}
      {error && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}

      {data && data.total === 0 && (
        <EstadoVazio titulo="Nenhum atendimento neste histórico." descricao="Ajuste o período para ver outros atendimentos." />
      )}

      {data && data.total > 0 && (
        <>
          <ul className="prontuario-linha">
            {data.itens.map((item) => {
              const aberta = abertaId === item.consulta_id;
              const realizada = item.status === "realizada";
              return (
                <li key={item.consulta_id} className="cartao">
                  <p className="fila-topo">
                    <strong className="fila-horario">{formatarDataHora(item.inicio)}</strong>
                    <span className="fila-paciente">{item.profissional.nome}</span>
                    <span className={`status status-${item.status}`}>{ROTULO_STATUS[item.status] ?? item.status}</span>
                  </p>
                  <p className="suave">
                    {item.profissional.registro} · {item.especialidade.nome} · {item.unidade.nome} ·{" "}
                    {item.tipo_consulta.nome}
                  </p>
                  {item.anamnese && (
                    <p className="suave">
                      <Link to={`/profissional/consultas/${item.consulta_id}/anamnese`}>
                        Ver anamnese
                      </Link>
                      {item.anamnese.revisada ? " · revisada" : " · não revisada"}
                    </p>
                  )}
                  {realizada && (
                    <p className="acoes">
                      <button className="secundario" onClick={() => setAbertaId(aberta ? null : item.consulta_id)}>
                        {aberta ? "Ocultar detalhes" : "Ver detalhes"}
                      </button>
                    </p>
                  )}
                  {realizada && aberta && itemAberta && (
                    <DetalheAtendimento pacienteId={pacienteId} item={itemAberta} aberto={aberta} />
                  )}
                </li>
              );
            })}
          </ul>
          <Paginacao
            pagina={data.pagina}
            paginas={data.paginas}
            aoMudar={setPagina}
            resumo={`${data.total} atendimento(s) — página ${data.pagina} de ${data.paginas}`}
          />
        </>
      )}
    </section>
  );
}
