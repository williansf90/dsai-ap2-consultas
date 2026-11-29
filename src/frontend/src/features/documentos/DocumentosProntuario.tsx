import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ROTULO_STATUS } from "@/features/agendamento/tipos";
import { api, apiDownload, salvarBlob } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import Spinner from "@/shared/ui/Spinner";
import { ROTULOS_CATEGORIA, formatarTamanho, type Documento, type PaginaDocumentos } from "./tipos";

/** Seção de documentos do prontuário (profissional): apenas os autorizados, com download. */
export default function DocumentosProntuario({ pacienteId }: { pacienteId: string | undefined }) {
  const [erroDownload, setErroDownload] = useState<string | null>(null);
  const { data, isLoading, error } = useQuery({
    queryKey: ["documentos", "prontuario", pacienteId],
    queryFn: () => api<PaginaDocumentos>(`/documentos/paciente/${pacienteId}`),
    enabled: Boolean(pacienteId),
  });

  function aoBaixar(documento: Documento) {
    setErroDownload(null);
    apiDownload(`/documentos/${documento.id}/arquivo`)
      .then(({ blob, nomeArquivo }) => salvarBlob(blob, nomeArquivo))
      .catch((e) => setErroDownload((e as Error).message));
  }

  return (
    <div className="cartao prontuario-documentos">
      <h2>Documentos do prontuário</h2>
      {isLoading && <Spinner />}
      {error && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}
      {erroDownload && (
        <p role="alert" className="erro">
          {erroDownload}
        </p>
      )}
      {data && data.total === 0 && <p className="suave">Nenhum documento disponível para você neste prontuário.</p>}
      {data && data.total > 0 && (
        <>
          <ul className="documentos-lista">
            {data.itens.map((documento) => (
              <li key={documento.id}>
                <p className="fila-topo">
                  <strong>{documento.titulo}</strong>
                  <span className="badge">{ROTULOS_CATEGORIA[documento.categoria] ?? documento.categoria}</span>
                </p>
                <p className="suave">
                  {formatarDataHora(documento.criado_em)} · {formatarTamanho(documento.tamanho)} ·{" "}
                  {documento.nome_arquivo}
                  {documento.consulta && (
                    <>
                      {" "}
                      · Consulta de {formatarDataHora(documento.consulta.inicio)} (
                      {ROTULO_STATUS[documento.consulta.status] ?? documento.consulta.status})
                    </>
                  )}
                </p>
                <p className="acoes">
                  <button className="secundario" onClick={() => aoBaixar(documento)}>
                    Baixar
                  </button>
                </p>
              </li>
            ))}
          </ul>
          {data.paginas > 1 && (
            <p className="suave">Exibindo os {data.itens.length} mais recentes de {data.total}.</p>
          )}
        </>
      )}
    </div>
  );
}
