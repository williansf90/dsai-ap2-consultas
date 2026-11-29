import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ErroApi, api } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import Modal from "@/shared/ui/Modal";
import Spinner from "@/shared/ui/Spinner";
import { CAMPOS, OPCOES_RAPIDAS, RESPOSTAS_VAZIAS, preenchimento, type Anamnese, type Respostas } from "./tipos";

const BORDA_STATUS: Record<string, string> = { rascunho: "Rascunho", submetida: "Submetida" };

function CampoAnamnese({
  campo,
  rotulo,
  ajuda,
  max,
  valor,
  somenteLeitura,
  aoMudar,
}: {
  campo: keyof Respostas;
  rotulo: string;
  ajuda: string;
  max: number;
  valor: string;
  somenteLeitura: boolean;
  aoMudar: (campo: keyof Respostas, valor: string) => void;
}) {
  return (
    <div className="anamnese-secao cartao">
      <label className="campo">
        {rotulo}
        <textarea
          aria-label={rotulo}
          value={valor}
          maxLength={max}
          readOnly={somenteLeitura}
          onChange={(e) => aoMudar(campo, e.target.value)}
        />
      </label>
      <p className="suave">
        {ajuda} {valor.length}/{max}
      </p>
      {!somenteLeitura && OPCOES_RAPIDAS[campo] && (
        <p className="acoes">
          {OPCOES_RAPIDAS[campo]!.map((opcao) => (
            <button key={opcao} className="secundario" onClick={() => aoMudar(campo, opcao)}>
              {opcao}
            </button>
          ))}
        </p>
      )}
    </div>
  );
}

/** Formulário do paciente: rascunho, submissão irreversível e correção por nova versão. */
export default function AnamneseForm() {
  const { id } = useParams();
  const consultaId = Number(id);
  const queryClient = useQueryClient();
  const [respostas, setRespostas] = useState<Respostas>(RESPOSTAS_VAZIAS);
  const [corrigindo, setCorrigindo] = useState(false);
  const [confirmando, setConfirmando] = useState(false);

  const { data, isLoading, error } = useQuery({
    queryKey: ["anamnese", consultaId],
    queryFn: () => api<Anamnese>(`/anamneses/consulta/${consultaId}`),
    enabled: Number.isFinite(consultaId),
  });

  const naoCriada = !data && error instanceof ErroApi && error.status === 404;
  const atual = data?.versoes.find((v) => v.versao === data.versao_atual);
  const somenteLeitura = Boolean(data && data.status === "submetida" && !corrigindo);

  useEffect(() => {
    if (!atual) return;
    setRespostas({ ...atual.respostas });
    setCorrigindo(false);
  }, [atual]);

  const atualizar = useMutation({
    mutationFn: ({ alvo, corpo }: { alvo: string; corpo: unknown }) =>
      api(`/anamneses/${alvo}`, { method: "PUT", body: JSON.stringify(corpo) }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["anamnese", consultaId] }),
  });
  const criar = useMutation({
    mutationFn: (corpo: { respostas: Respostas }) =>
      api("/anamneses", { method: "POST", body: JSON.stringify({ consulta_id: consultaId, ...corpo }) }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["anamnese", consultaId] }),
  });
  const submeter = useMutation({
    mutationFn: (anamneseId: number) => api(`/anamneses/${anamneseId}/submeter`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["anamnese", consultaId] }),
  });
  const novaVersao = useMutation({
    mutationFn: (anamneseId: number) => api(`/anamneses/${anamneseId}/versao`, { method: "POST" }),
    onSuccess: () => {
      setCorrigindo(true);
      queryClient.invalidateQueries({ queryKey: ["anamnese", consultaId] });
    },
  });

  function salvar() {
    const corpo = { respostas };
    if (atual && data?.status === "rascunho") atualizar.mutate({ alvo: String(atual.id), corpo });
    else criar.mutate(corpo);
  }

  const ocupado = atualizar.isPending || criar.isPending || submeter.isPending || novaVersao.isPending;
  const falha = atualizar.error ?? criar.error ?? submeter.error ?? novaVersao.error;
  const percentual = preenchimento(respostas);

  return (
    <section>
      <h1>Anamnese pré-consulta</h1>
      <p className="suave">
        As informações abaixo são <strong>autodeclaradas por você</strong> e serão lidas pelo profissional antes do
        atendimento. <Link to="/minhas-consultas">Voltar às minhas consultas</Link>
      </p>
      {isLoading && <Spinner />}
      {error && !naoCriada && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}
      {falha && (
        <p role="alert" className="erro">
          {(falha as Error).message}
        </p>
      )}

      {!isLoading && (naoCriada || data) && (
        <>
          <p className="anamnese-progresso" role="status">
            Preenchimento: {percentual}%
            {data && (
              <span className="suave">
                {" "}
                · versão {data.versao_atual} · {BORDA_STATUS[data.status] ?? data.status}
              </span>
            )}
          </p>
          <progress value={percentual} max={100} aria-label="Progresso do preenchimento">
            {percentual}%
          </progress>

          {data && data.versoes.length > 1 && (
            <details className="cartao">
              <summary>Histórico de versões</summary>
              <ul>
                {data.versoes.map((v) => (
                  <li key={v.id} className="suave">
                    Versão {v.versao} — {BORDA_STATUS[v.status] ?? v.status}, respondida por {v.respondido_por.nome} em{" "}
                    {formatarDataHora(v.criado_em)}
                    {v.submetida_em ? ` · submetida em ${formatarDataHora(v.submetida_em)}` : ""}
                  </li>
                ))}
              </ul>
            </details>
          )}

          {CAMPOS.map(({ campo, rotulo, ajuda, max }) => (
            <CampoAnamnese
              key={campo}
              campo={campo}
              rotulo={rotulo}
              ajuda={ajuda}
              max={max}
              valor={respostas[campo]}
              somenteLeitura={somenteLeitura}
              aoMudar={(alvo, valor) => setRespostas((r) => ({ ...r, [alvo]: valor }))}
            />
          ))}

          <div className="acoes">
            {(naoCriada || data?.pode_editar) && (
              <button disabled={ocupado} onClick={salvar}>
                Salvar rascunho
              </button>
            )}
            {data?.pode_submeter && (
              <button
                disabled={ocupado || !respostas.queixa_principal.trim()}
                onClick={() => setConfirmando(true)}
              >
                Submeter respostas
              </button>
            )}
            {data?.pode_corrigir && (
              <button className="secundario" disabled={ocupado} onClick={() => novaVersao.mutate(atual!.id)}>
                Corrigir (nova versão)
              </button>
            )}
            {data?.status === "submetida" && (
              <p role="status" className="sucesso">
                Anamnese submetida. Suas respostas foram enviadas e não podem mais ser alteradas nesta versão.
              </p>
            )}
            {data?.revisada_em && (
              <p role="status" className="sucesso">
                Revisada pelo profissional em {formatarDataHora(data.revisada_em)}.
              </p>
            )}
          </div>
        </>
      )}

      <Modal
        aberto={confirmando}
        titulo="Submeter a anamnese?"
        aoFechar={() => setConfirmando(false)}
        acoes={
          <>
            <button className="secundario" onClick={() => setConfirmando(false)}>
              Continuar preenchendo
            </button>
            <button
              disabled={submeter.isPending}
              onClick={() => {
                submeter.mutate(atual!.id);
                setConfirmando(false);
              }}
            >
              Submeter respostas
            </button>
          </>
        }
      >
        <p>
          Depois de submeter, esta versão fica registrada e não pode ser alterada. Se precisar corrigir algo, uma nova
          versão será criada.
        </p>
      </Modal>
    </section>
  );
}
