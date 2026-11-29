import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api } from "@/shared/api";
import { diaLocal, formatarHora } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";

type Chamada = {
  senha: string | null;
  sala: { nome: string; codigo: string } | null;
  chamado_em: string;
  status: string;
};
type UnidadeRef = { id: number; nome: string; endereco: string };

function tocarAlerta() {
  try {
    const ctx = new AudioContext();
    const oscilador = ctx.createOscillator();
    const ganho = ctx.createGain();
    oscilador.frequency.value = 880;
    oscilador.connect(ganho);
    ganho.connect(ctx.destination);
    ganho.gain.value = 0.15;
    oscilador.start();
    oscilador.stop(ctx.currentTime + 0.4);
    window.setTimeout(() => ctx.close().catch(() => undefined), 600);
  } catch {
    /* áudio indisponível (ex.: navegador sem suporte): o painel segue funcionando */
  }
}

/** Painel coletivo de chamadas (TV): senha em destaque + últimas chamadas, sem dados pessoais. */
export default function PainelChamadas() {
  const [unidadeId, setUnidadeId] = useState<number | null>(null);
  const [data, setData] = useState(() => diaLocal(new Date().toISOString()));
  const [som, setSom] = useState(false);
  const anterior = useRef<string>("");
  const { data: unidades } = useQuery({
    queryKey: ["painel-chamadas", "unidades"],
    queryFn: () => api<UnidadeRef[]>("/fila/unidades"),
  });
  const unidade = unidadeId ?? unidades?.[0]?.id;
  const { data: chamadas, isLoading, isError, dataUpdatedAt } = useQuery({
    queryKey: ["painel-chamadas", unidade, data],
    queryFn: () => api<Chamada[]>(`/painel-chamadas?unidade_id=${unidade}&data=${data}`),
    enabled: unidade !== undefined,
    refetchInterval: 5000,
  });

  // alerta sonoro quando uma chamada nova entra no topo do painel
  const atual = chamadas?.[0];
  const chaveAtual = atual ? `${atual.chamado_em}:${atual.senha}` : "";
  useEffect(() => {
    if (som && atual && chaveAtual !== anterior.current && anterior.current !== "") {
      tocarAlerta();
    }
    anterior.current = chaveAtual;
  }, [som, atual, chaveAtual]);

  const alternarTelaCheia = () => {
    if (document.fullscreenElement) {
      void document.exitFullscreen?.();
    } else {
      void document.documentElement.requestFullscreen?.();
    }
  };

  const atualizadoEm = dataUpdatedAt ? formatarHora(new Date(dataUpdatedAt).toISOString()) : null;

  return (
    <section className="painel-chamadas">
      <h1 className="visivel-para-leitores">Painel de chamadas</h1>
      <div className="painel-controles">
        <label>
          Unidade
          <select aria-label="Unidade" value={unidade ?? ""} onChange={(e) => setUnidadeId(Number(e.target.value))}>
            {(unidades ?? []).map((u) => (
              <option key={u.id} value={u.id}>
                {u.nome}
              </option>
            ))}
          </select>
        </label>
        <input type="date" aria-label="Data" value={data} onChange={(e) => e.target.value && setData(e.target.value)} />
        <button className="secundario" aria-pressed={som} onClick={() => setSom((s) => !s)}>
          Som: {som ? "ligado" : "desligado"}
        </button>
        <button className="secundario" onClick={alternarTelaCheia}>
          Tela cheia
        </button>
        <span className={`painel-conexao ${isError ? "erro" : ""}`} role="status">
          {isError ? "Sem conexão com o servidor — tentando novamente…" : `Atualizado às ${atualizadoEm ?? "…"}`}
        </span>
      </div>

      {unidades && unidades.length === 0 && <p className="suave">Nenhuma unidade vinculada ao seu acesso.</p>}
      {isLoading && <Spinner />}
      {isError && (
        <p role="alert" className="erro">
          Não foi possível carregar as chamadas. Verifique a conexão e aguarde a próxima atualização.
        </p>
      )}
      {chamadas && chamadas.length === 0 && !isLoading && (
        <EstadoVazio titulo="Nenhuma chamada recente." />
      )}

      {chamadas && chamadas.length > 0 && (
        <>
          <div className="painel-destaque" role="status" aria-live="polite">
            <p className="painel-rotulo">Senha</p>
            <p className="painel-senha">{chamadas[0].senha ?? "—"}</p>
            <p className="painel-sala">
              {chamadas[0].sala ? `${chamadas[0].sala.nome} (${chamadas[0].sala.codigo})` : "Sala a definir"}
            </p>
            <p className="painel-horario">Chamada às {formatarHora(chamadas[0].chamado_em)}</p>
          </div>
          {chamadas.length > 1 && (
            <section className="painel-recentes" aria-label="Últimas chamadas">
              <h2>Últimas chamadas</h2>
              <ul>
                {chamadas.slice(1).map((c, i) => (
                  <li key={`${c.chamado_em}-${i}`} className="painel-item">
                    <strong className="painel-senha-mini">{c.senha ?? "—"}</strong>
                    <span>{c.sala ? c.sala.nome : "Sala a definir"}</span>
                    <span className="suave">{formatarHora(c.chamado_em)}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </section>
  );
}
