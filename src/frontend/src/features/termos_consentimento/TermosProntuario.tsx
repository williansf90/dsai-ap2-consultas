/** Seção de termos de consentimento no prontuário do paciente (PEP).
 *
 * Exibe solicitações com situação (pendente, aceito, recusado, expirado), categoria, título,
 * versão e data. Para termos aceitos, oferece download do PDF.
 * Permissão: paciente (próprio) ou profissional (política de visibilidade do PEP).
 */
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/shared/auth";
import { api } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import { ROTULOS_STATUS, CLASSE_STATUS, type SolicitacaoAceiteList } from "./tipos";
import { apiDownload, salvarBlob } from "@/shared/api";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";

export default function TermosProntuario({ pacienteId }: { pacienteId: string | undefined }) {
  const { usuario } = useAuth();
  const ePróprio =
    usuario?.perfil === "paciente" && String(usuario.id) === pacienteId;
  const eProfissional = usuario?.perfil === "profissional";
  const podeVer = Boolean(pacienteId) && (ePróprio || eProfissional);

  const { data, isLoading, error } = useQuery<{
    itens: SolicitacaoAceiteList[];
    total: number;
    pagina: number;
    paginas: number;
  }>({
    queryKey: ["termos-prontuario", pacienteId],
    queryFn: () =>
      api<{
        itens: SolicitacaoAceiteList[];
        total: number;
        pagina: number;
        paginas: number;
      }>(`/prontuario/pacientes/${pacienteId}/termos`),
    enabled: podeVer,
  });

  async function aoBaixarPdf(solicitacaoId: number) {
    try {
      const { blob, nomeArquivo } = await apiDownload(
        `/termos-consentimento/solicitacoes/${solicitacaoId}/pdf`
      );
      salvarBlob(blob, nomeArquivo);
    } catch (e) {
      alert((e as Error).message || "Não foi possível baixar o PDF.");
    }
  }

  if (!podeVer) return null;
  if (isLoading) return <Spinner rotulo="Carregando termos…" />;
  if (error) {
    return (
      <div className="cartao prontuario-termos">
        <h2>Termos de consentimento</h2>
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      </div>
    );
  }

  return (
    <div className="cartao prontuario-termos">
      <h2>Termos de consentimento</h2>
      {data && data.total === 0 && (
        <p className="suave">Nenhum termo de consentimento disponível neste prontuário.</p>
      )}
      {data && data.total > 0 && (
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
                Criado em {formatarDataHora(solicitacao.criado_em)}
              </p>
              {solicitacao.status === "aceito" && (
                <p className="acoes">
                  <button
                    className="secundario"
                    onClick={() => aoBaixarPdf(solicitacao.id)}
                  >
                    Baixar PDF
                  </button>
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
      {data && data.paginas > 1 && (
        <p className="suave">
          Exibindo os {data.itens.length} mais recentes de {data.total}.
        </p>
      )}
    </div>
  );
}
