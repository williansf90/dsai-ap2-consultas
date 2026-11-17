import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "@/shared/api";
import { formatarDataHora } from "@/shared/datas";
import { ROTULO_STATUS_OFERTA, type Oferta, type Pagina } from "./tipos";

const POR_PAGINA = 10;

function contarRegressiva(expira_em: string, agora: number): string {
  const restante = new Date(expira_em).getTime() - agora;
  if (restante <= 0) return "prazo encerrado";
  const minutos = Math.floor(restante / 60000);
  const horas = Math.floor(minutos / 60);
  if (horas > 0) return `expira em ${horas}h ${minutos % 60}min`;
  return `expira em ${minutos}min`;
}

/** Oportunidades da lista de espera: pendentes em destaque com contagem regressiva e histórico. */
export default function Oportunidades() {
  const [params] = useSearchParams();
  const ofertaFoco = params.get("oferta");
  const [pagina, setPagina] = useState(1);
  const [agora, setAgora] = useState(() => Date.now());
  const [marcadaId, setMarcadaId] = useState<number | null>(null);
  const queryClient = useQueryClient();

  useEffect(() => {
    const timer = setInterval(() => setAgora(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  const { data, isLoading, error } = useQuery({
    queryKey: ["minhas-ofertas", pagina],
    queryFn: () => api<Pagina<Oferta>>(`/espera/ofertas?pagina=${pagina}&por_pagina=${POR_PAGINA}`),
  });

  // vinda da notificação: destaca e rola até a oferta
  useEffect(() => {
    if (!data || !ofertaFoco) return;
    requestAnimationFrame(() => {
      document.getElementById(`oferta-${ofertaFoco}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
    });
  }, [data, ofertaFoco]);

  const aceitar = useMutation({
    mutationFn: (id: number) => api(`/espera/ofertas/${id}/aceitar`, { method: "POST" }),
    onSuccess: (consulta) => {
      setMarcadaId((consulta as { id: number }).id);
      queryClient.invalidateQueries({ queryKey: ["minhas-ofertas"] });
    },
  });
  const recusar = useMutation({
    mutationFn: (id: number) => api(`/espera/ofertas/${id}/recusar`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["minhas-ofertas"] }),
  });

  const itens = data?.itens ?? [];
  return (
    <section>
      <h1>Minhas oportunidades</h1>
      {marcadaId && (
        <p role="status" className="sucesso">
          Consulta marcada! Veja em <Link to="/minhas-consultas">Minhas consultas</Link>.
        </p>
      )}
      {isLoading && <p className="suave">Carregando…</p>}
      {error && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}
      {(aceitar.error || recusar.error) && (
        <p role="alert" className="erro">
          {((aceitar.error ?? recusar.error) as Error).message}
        </p>
      )}
      {data && itens.length === 0 && (
        <p className="suave">Você não tem oportunidades na lista de espera.</p>
      )}
      {itens.map((o) => {
        const vencidaNaTela = o.status === "pendente" && new Date(o.expira_em).getTime() <= agora;
        const pendente = o.status === "pendente" && !vencidaNaTela;
        return (
          <article key={o.id} id={`oferta-${o.id}`} className={`cartao${ofertaFoco === String(o.id) ? " oferta-foco" : ""}`}>
            <p className="acoes">
              <strong>{o.profissional.nome}</strong>
              <span className={`status status-${pendente ? "marcada" : "realizada"}`}>
                {pendente ? "Oportunidade" : ROTULO_STATUS_OFERTA[o.status] ?? o.status}
              </span>
            </p>
            <p>
              {o.especialidade.nome} — {o.tipo_consulta.nome}
            </p>
            <p className="suave">
              {o.unidade.nome} · {formatarDataHora(o.inicio)}
            </p>
            {pendente ? (
              <>
                <p className="acoes">
                  <span className="suave">{contarRegressiva(o.expira_em, agora)}</span>
                </p>
                <p className="suave">O horário não fica reservado enquanto você decide.</p>
                <p className="acoes">
                  <button disabled={aceitar.isPending} onClick={() => aceitar.mutate(o.id)}>
                    {aceitar.isPending ? "Aceitando…" : "Aceitar oportunidade"}
                  </button>
                  <button className="secundario" disabled={recusar.isPending} onClick={() => recusar.mutate(o.id)}>
                    Recusar
                  </button>
                </p>
              </>
            ) : (
              <p className="suave">
                {o.status === "pendente" && vencidaNaTela
                  ? "Prazo encerrado."
                  : `Respondida em ${o.respondida_em ? formatarDataHora(o.respondida_em) : "—"}`}
              </p>
            )}
          </article>
        );
      })}
      {data && data.paginas > 1 && (
        <p className="acoes">
          <button className="secundario" disabled={pagina <= 1} onClick={() => setPagina(pagina - 1)}>
            Anterior
          </button>
          <span className="suave">
            Página {data.pagina} de {data.paginas}
          </span>
          <button className="secundario" disabled={pagina >= data.paginas} onClick={() => setPagina(pagina + 1)}>
            Próxima
          </button>
        </p>
      )}
    </section>
  );
}
