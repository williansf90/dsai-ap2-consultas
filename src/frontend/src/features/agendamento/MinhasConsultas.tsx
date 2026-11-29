import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import AvaliacaoForm from "@/features/avaliacoes/AvaliacaoForm";
import { api, apiDownload, salvarBlob } from "@/shared/api";
import { formatarData, formatarDataHora, formatarPreco } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Modal from "@/shared/ui/Modal";
import Spinner from "@/shared/ui/Spinner";
import { ROTULO_STATUS, type Consulta } from "./tipos";

type Minhas = { proximas: Consulta[]; passadas: Consulta[] };

const ROTULO_SITUACAO_PAGAMENTO: Record<string, string> = {
  pendente: "Pagamento pendente",
  pago: "Pago",
  estornado: "Estornado",
};

/** Presença de eventos no calendário iCalendar (uma linha exata BEGIN:VEVENT por evento). */
function temEventos(texto: string): boolean {
  return texto.split(/\r\n|\n|\r/).some((linha) => linha.trim() === "BEGIN:VEVENT");
}

export function CartaoConsulta({ consulta, acoes }: { consulta: Consulta; acoes?: React.ReactNode }) {
  return (
    <article className="cartao cartao-consulta" id={`consulta-${consulta.id}`}>
      <p className="consulta-cabecalho">
        <strong className="consulta-data">{formatarDataHora(consulta.inicio)}</strong>
        <span className={`status status-${consulta.status}`}>{ROTULO_STATUS[consulta.status] ?? consulta.status}</span>
      </p>
      <div className="consulta-corpo">
        <p>
          <strong>{consulta.profissional.nome}</strong> · {consulta.tipo_consulta.nome}
        </p>
        <p className="suave">
          {consulta.unidade.nome} — {consulta.unidade.endereco}
          {consulta.sala ? ` · Sala ${consulta.sala.nome}` : ""} ·{" "}
          {consulta.forma_pagamento === "convenio" && consulta.carteirinha
            ? `Convênio ${consulta.carteirinha.convenio.nome} (${consulta.carteirinha.plano.nome})`
            : formatarPreco(consulta.preco_centavos)}
        </p>
        {consulta.pagamento && (
          <p className="suave">
            {ROTULO_SITUACAO_PAGAMENTO[consulta.pagamento.status] ?? consulta.pagamento.status} ·{" "}
            {consulta.pagamento.forma === "pix" ? "Pix" : consulta.pagamento.forma === "cartao" ? "Cartão" : "Dinheiro"}
          </p>
        )}
        {consulta.pagamento?.status === "pendente" && consulta.pagamento.codigo_pix && (
          <p>
            Pix para pagamento: <code>{consulta.pagamento.codigo_pix}</code> — confirme com a recepção ao pagar.
          </p>
        )}
        {consulta.carteirinha && (
          <p className="suave">
            Carteirinha nº {consulta.carteirinha.numero} · validade {formatarData(consulta.carteirinha.validade)}
          </p>
        )}
        {consulta.confirmacao_em && (
          <p className="suave">Presença confirmada em {formatarDataHora(consulta.confirmacao_em)}</p>
        )}
      </div>
      {acoes && <div className="consulta-acoes">{acoes}</div>}
    </article>
  );
}

export default function MinhasConsultas() {
  const [aba, setAba] = useState<"proximas" | "passadas">("proximas");
  const [avaliandoId, setAvaliandoId] = useState<number | null>(null);
  const [agradecimentoId, setAgradecimentoId] = useState<number | null>(null);
  const [cancelandoId, setCancelandoId] = useState<number | null>(null);
  const [params] = useSearchParams();
  const consultaFoco = params.get("consulta");
  const queryClient = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["minhas-consultas"],
    queryFn: () => api<Minhas>("/consultas/minhas"),
  });

  // vinda de notificação: abre a aba certa e rola até a consulta
  useEffect(() => {
    if (!data || !consultaFoco) return;
    const alvo = Number(consultaFoco);
    const emProximas = data.proximas.some((c) => c.id === alvo);
    setAba(emProximas ? "proximas" : "passadas");
    requestAnimationFrame(() => {
      document.getElementById(`consulta-${alvo}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
    });
  }, [data, consultaFoco]);

  const cancelar = useMutation({
    mutationFn: (id: number) => api<Consulta>(`/consultas/${id}/cancelar`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["minhas-consultas"] }),
  });
  const confirmar = useMutation({
    mutationFn: (id: number) => api<Consulta>(`/consultas/${id}/confirmar`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["minhas-consultas"] }),
  });
  const [avisoExportacao, setAvisoExportacao] = useState<string | null>(null);
  const exportar = useMutation({
    mutationFn: () => apiDownload("/consultas/minhas/exportar.ics"),
    onSuccess: ({ blob, texto, nomeArquivo }) => {
      if (!temEventos(texto)) {
        setAvisoExportacao("Não há consultas elegíveis para exportar.");
        return;
      }
      setAvisoExportacao(null);
      salvarBlob(blob, nomeArquivo);
    },
  });
  const comprovante = useMutation({
    mutationFn: (id: number) => apiDownload(`/consultas/${id}/comprovante.pdf`),
    onSuccess: ({ blob, nomeArquivo }) => salvarBlob(blob, nomeArquivo),
  });

  const lista = data?.[aba] ?? [];
  return (
    <section>
      <h1>Minhas consultas</h1>
      <div className="abas" role="tablist">
        <button role="tab" aria-selected={aba === "proximas"} className={aba === "proximas" ? "" : "secundario"} onClick={() => setAba("proximas")}>
          Próximas ({data?.proximas.length ?? 0})
        </button>
        <button role="tab" aria-selected={aba === "passadas"} className={aba === "passadas" ? "" : "secundario"} onClick={() => setAba("passadas")}>
          Passadas ({data?.passadas.length ?? 0})
        </button>
      </div>
      {aba === "proximas" && (
        <p className="acoes">
          <button className="secundario" disabled={exportar.isPending} onClick={() => exportar.mutate()}>
            Exportar calendário (.ics)
          </button>
        </p>
      )}
      {aba === "proximas" && avisoExportacao && <p className="suave">{avisoExportacao}</p>}
      {exportar.error && (
        <p role="alert" className="erro">
          {(exportar.error as Error).message}
        </p>
      )}
      {comprovante.error && (
        <p role="alert" className="erro">
          {(comprovante.error as Error).message}
        </p>
      )}
      {isLoading && <Spinner />}
      {error && <p className="erro">{(error as Error).message}</p>}
      {cancelar.error && (
        <p role="alert" className="erro">
          {(cancelar.error as Error).message}
        </p>
      )}
      {confirmar.error && (
        <p role="alert" className="erro">
          {(confirmar.error as Error).message}
        </p>
      )}
      {data &&
        lista.length === 0 &&
        (aba === "proximas" ? (
          <EstadoVazio titulo="Nenhuma consulta marcada." acao={<Link to="/busca">Buscar profissionais</Link>} />
        ) : (
          <EstadoVazio titulo="Nenhuma consulta anterior." />
        ))}
      {lista.map((c) => (
        <CartaoConsulta
          key={c.id}
          consulta={c}
          acoes={
            <>
              <div className="acoes">
                {c.status === "marcada" && !c.confirmacao_em && (
                  <button className="botao" disabled={confirmar.isPending} onClick={() => confirmar.mutate(c.id)}>
                    Confirmar presença
                  </button>
                )}
                {c.status === "marcada" || c.status === "confirmada" ? (
                  c.anamnese ? (
                    <Link className="botao" to={`/minhas-consultas/${c.id}/anamnese`}>
                      {c.anamnese.status === "rascunho" ? "Continuar anamnese" : "Ver anamnese"}
                    </Link>
                  ) : (
                    <Link className="botao" to={`/minhas-consultas/${c.id}/anamnese`}>
                      Preencher anamnese
                    </Link>
                  )
                ) : (
                  c.anamnese && (
                    <Link className="botao-secundario" to={`/minhas-consultas/${c.id}/anamnese`}>
                      Ver anamnese
                    </Link>
                  )
                )}
                {c.anamnese?.revisada && <span className="suave">Anamnese revisada pela equipe</span>}
                {c.status === "realizada" && (
                  <button className="secundario" disabled={comprovante.isPending} onClick={() => comprovante.mutate(c.id)}>
                    Comprovante (PDF)
                  </button>
                )}
                {c.status === "realizada" && !c.avaliada && (
                  <button className="secundario" onClick={() => setAvaliandoId(c.id)}>
                    Avaliar atendimento
                  </button>
                )}
                {c.avaliada && <span className="suave">Avaliada</span>}
                {c.pode_remarcar && (
                  <Link className="botao" to={`/minhas-consultas/${c.id}/remarcar`}>
                    Remarcar
                  </Link>
                )}
                {c.pode_cancelar && (
                  <button className="secundario" onClick={() => setCancelandoId(c.id)}>
                    Cancelar
                  </button>
                )}
              </div>
              {avaliandoId === c.id && (
                <AvaliacaoForm
                  consultaId={c.id}
                  aoConcluir={() => {
                    setAvaliandoId(null);
                    setAgradecimentoId(c.id);
                    queryClient.invalidateQueries({ queryKey: ["minhas-consultas"] });
                  }}
                  aoCancelar={() => setAvaliandoId(null)}
                />
              )}
              {agradecimentoId === c.id && (
                <p role="status" className="sucesso">
                  Agradecemos sua avaliação!
                </p>
              )}
            </>
          }
        />
      ))}
      <Modal
        aberto={cancelandoId !== null}
        titulo="Cancelar consulta"
        aoFechar={() => setCancelandoId(null)}
        acoes={
          <>
            <button className="secundario" onClick={() => setCancelandoId(null)}>
              Voltar
            </button>
            <button
              disabled={cancelar.isPending}
              onClick={() => {
                if (cancelandoId !== null) cancelar.mutate(cancelandoId);
                setCancelandoId(null);
              }}
            >
              Cancelar consulta
            </button>
          </>
        }
      >
        <p>Tem certeza de que deseja cancelar esta consulta? Ela voltará a ficar disponível para outros pacientes.</p>
      </Modal>
    </section>
  );
}
