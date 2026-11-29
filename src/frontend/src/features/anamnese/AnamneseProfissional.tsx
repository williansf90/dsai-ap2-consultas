import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { api } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";
import { CAMPOS, type Anamnese } from "./tipos";

/** Visualização do profissional: respostas autodeclaradas, sem edição; revisão pelo responsável. */
export default function AnamneseProfissional() {
  const { consultaId } = useParams();
  const queryClient = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["anamnese", Number(consultaId)],
    queryFn: () => api<Anamnese>(`/anamneses/consulta/${consultaId}`),
    enabled: Boolean(consultaId),
  });

  const revisar = useMutation({
    mutationFn: (anamneseId: number) => api(`/anamneses/${anamneseId}/revisar`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["anamnese", Number(consultaId)] }),
  });

  const atual = data?.versoes.find((v) => v.versao === data.versao_atual);
  const emBranco = (valor: string) => (valor.trim() ? valor : "Não informado.");

  return (
    <section>
      <h1>Anamnese pré-consulta</h1>
      {isLoading && <Spinner />}
      {error && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}
      {revisar.error && (
        <p role="alert" className="erro">
          {(revisar.error as Error).message}
        </p>
      )}

      {data && (
        <>
          <p className="cartao anamnese-aviso" role="note">
            <strong>Informações autodeclaradas pelo paciente.</strong> Conteúdo informado por{" "}
            {data.versoes[0].respondido_por.nome} antes do atendimento, sem validação clínica. A avaliação profissional
            continua sendo registrada nas anotações do atendimento.
          </p>
          <p className="suave">
            Versão {data.versao_atual} · preenchimento {data.preenchimento}%
            {data.revisada_em ? (
              <>
                {" "}
                · revisada por {data.revisada_por?.nome} em {formatarDataHora(data.revisada_em)}
              </>
            ) : (
              " · ainda não revisada"
            )}
          </p>

          {CAMPOS.map(({ campo, rotulo, max }) => (
            <div key={campo} className="anamnese-secao cartao">
              <h2>{rotulo}</h2>
              <p className={atual?.respostas[campo].trim() ? "" : "suave"}>{emBranco(atual?.respostas[campo] ?? "")}</p>
              {atual && atual.respostas[campo].trim() && (
                <p className="suave">
                  {atual.respostas[campo].length}/{max}
                </p>
              )}
            </div>
          ))}

          {data.versoes.length > 1 && (
            <details className="cartao">
              <summary>Versões anteriores</summary>
              <ul>
                {data.versoes.slice(0, -1).map((v) => (
                  <li key={v.id} className="suave">
                    Versão {v.versao} — submetida em {formatarDataHora(v.submetida_em ?? v.criado_em)} por{" "}
                    {v.respondido_por.nome}
                  </li>
                ))}
              </ul>
            </details>
          )}

          {data.pode_revisar && (
            <p className="acoes">
              <button disabled={revisar.isPending} onClick={() => revisar.mutate(atual!.id)}>
                Marcar como revisada
              </button>
            </p>
          )}
          {data.revisada_em && (
            <p role="status" className="sucesso">
              Anamnese revisada em {formatarDataHora(data.revisada_em)} por {data.revisada_por?.nome}.
            </p>
          )}
        </>
      )}
      {!isLoading && !error && !data && <EstadoVazio titulo="Anamnese não encontrada." descricao="O paciente ainda não submeteu respostas para esta consulta." />}
    </section>
  );
}
