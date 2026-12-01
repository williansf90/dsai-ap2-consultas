import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { api } from "@/shared/api";
import { diaLocal, formatarData, formatarHora, inicioDaSemana, somarDias } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Icone from "@/shared/ui/Icone";
import Modal from "@/shared/ui/Modal";
import Spinner from "@/shared/ui/Spinner";
import CalendarioHorarios from "./CalendarioHorarios";

export type HorarioLivre = { inicio: string; fim: string; unidade_id: number };

type Props = {
  profissionalId: number;
  tipoConsultaId: number;
  unidades: { id: number; nome: string }[];
  selecionado: HorarioLivre | null;
  aoSelecionar: (horario: HorarioLivre) => void;
  /** Opcional: filtra os horários reais da API para uma unidade (client-side). */
  unidadeId?: number | null;
};

const SEMANA_CURTA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"];

/** ISO fixo do meio-dia local (SP) de um dia "AAAA-MM-DD". */
const isoDoDia = (dia: string) => `${dia}T12:00:00-03:00`;

function intervalo(): { de: string; ate: string } {
  const hoje = new Date();
  const ate = new Date(hoje.getTime() + 30 * 24 * 3600 * 1000);
  return { de: diaLocal(hoje.toISOString()), ate: diaLocal(ate.toISOString()) };
}

export function agruparPorDia(horarios: HorarioLivre[]): [string, HorarioLivre[]][] {
  const grupos = new Map<string, HorarioLivre[]>();
  for (const h of horarios) {
    const dia = diaLocal(h.inicio);
    grupos.set(dia, [...(grupos.get(dia) ?? []), h]);
  }
  return [...grupos.entries()].sort(([a], [b]) => a.localeCompare(b));
}

/** Navegação por dias: faixa semanal com contagem de horários, calendário mensal
 * para escolher outra data e grade com apenas os horários do dia selecionado. */
export default function SeletorHorarios({
  profissionalId,
  tipoConsultaId,
  unidades,
  selecionado,
  aoSelecionar,
  unidadeId,
}: Props) {
  const { de, ate } = intervalo();
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["horarios", profissionalId, tipoConsultaId, de],
    queryFn: () =>
      api<HorarioLivre[]>(
        `/publico/profissionais/${profissionalId}/horarios-livres?tipo_consulta_id=${tipoConsultaId}&de=${de}&ate=${ate}`,
      ),
  });
  const [dia, setDia] = useState<string | null>(null);
  const [calendarioAberto, setCalendarioAberto] = useState(false);

  const nomeUnidade = (id: number) => unidades.find((u) => u.id === id)?.nome ?? "";
  const dias = useMemo(() => {
    const horarios = unidadeId == null ? (data ?? []) : (data ?? []).filter((h) => h.unidade_id === unidadeId);
    return agruparPorDia(horarios);
  }, [data, unidadeId]);
  const porDia = useMemo(() => new Map(dias), [dias]);
  // Dias que podem ser selecionados na faixa: dentro da janela consultável quando
  // possível (a API nunca devolve horários fora dela; dados fora da janela ficam
  // apenas como fallback para não esvaziar a faixa).
  const diasValidos = useMemo(() => {
    const dentro = dias.filter(([d]) => d >= de && d <= ate);
    return dentro.length > 0 ? dentro : dias;
  }, [dias, de, ate]);

  if (isLoading) return <Spinner rotulo="Carregando horários…" />;
  if (error) {
    return (
      <div className="alerta alerta-erro" role="alert">
        <p>{(error as Error).message}</p>
        <button className="botao-terciario" onClick={() => refetch()}>
          Tentar novamente
        </button>
      </div>
    );
  }
  if (dias.length === 0) {
    return <EstadoVazio titulo="Sem horários livres para os filtros escolhidos nos próximos 30 dias." />;
  }

  // Dia selecionado: o escolhido, ou o primeiro dia com horários (derivação, sem efeitos).
  const diaSelecionado = dia !== null && porDia.has(dia) ? dia : (diasValidos[0]?.[0] ?? null);
  const segunda = diaSelecionado ? inicioDaSemana(diaSelecionado) : null;
  const semana = segunda ? Array.from({ length: 7 }, (_, i) => somarDias(segunda, i)) : [];
  const diasNavegacao = diasValidos.map(([d]) => d);
  const diaAnterior = segunda
    ? diasNavegacao.filter((d) => d < segunda).at(-1) ?? null
    : null;
  const proximoDia = segunda
    ? diasNavegacao.find((d) => d >= somarDias(segunda, 7)) ?? null
    : null;
  const horariosDoDia = diaSelecionado ? (porDia.get(diaSelecionado) ?? []) : [];

  return (
    <div className="horarios-lista">
      {diaSelecionado && (
        <>
          <div className="seletor-dias">
            <div className="faixa-dias" role="group" aria-label="Dias com horários">
              <button
                type="button"
                className="botao-terciario faixa-seta"
                aria-label="Semana anterior"
                disabled={!diaAnterior}
                onClick={() => diaAnterior && setDia(diaAnterior)}
              >
                <Icone nome="seta-esquerda" tamanho={18} />
              </button>
              <div className="faixa-semana">
                {semana.map((d) => {
                  const quantidade = porDia.get(d)?.length ?? 0;
                  const ativo = d === diaSelecionado;
                  return (
                    <button
                      key={d}
                      type="button"
                      className={`faixa-dia${ativo ? " ativo" : ""}`}
                      disabled={quantidade === 0}
                      aria-pressed={ativo}
                      aria-label={`${formatarData(isoDoDia(d))}${
                        quantidade > 0
                          ? `, ${quantidade} ${quantidade === 1 ? "horário" : "horários"}`
                          : ", sem horários"
                      }`}
                      onClick={() => setDia(d)}
                    >
                      <span className="faixa-dia-semana">{SEMANA_CURTA[(new Date(isoDoDia(d)).getUTCDay() + 6) % 7]}</span>
                      <span className="faixa-dia-numero">{Number(d.slice(8, 10))}</span>
                      {quantidade > 0 && (
                        <span className="faixa-dia-contagem" aria-hidden="true">
                          {quantidade}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
              <button
                type="button"
                className="botao-terciario faixa-seta"
                aria-label="Próxima semana"
                disabled={!proximoDia}
                onClick={() => proximoDia && setDia(proximoDia)}
              >
                <Icone nome="seta-direita" tamanho={18} />
              </button>
            </div>
            <button type="button" className="botao-terciario seletor-dias-calendario" onClick={() => setCalendarioAberto(true)}>
              <Icone nome="calendario" tamanho={18} /> Escolher outra data
            </button>
          </div>
          <section className="horarios-dia" role="region" aria-label={formatarData(horariosDoDia[0].inicio)}>
            <h3>{formatarData(horariosDoDia[0].inicio)}</h3>
            <div className="horarios horarios-grade">
              {horariosDoDia.map((h) => (
                <button
                  key={h.inicio}
                  type="button"
                  className="horario-card"
                  aria-pressed={selecionado?.inicio === h.inicio}
                  onClick={() => aoSelecionar(h)}
                >
                  <span className="horario-hora">{formatarHora(h.inicio)}</span>
                  {unidades.length > 1 && <span className="horario-unidade">{nomeUnidade(h.unidade_id)}</span>}
                </button>
              ))}
            </div>
          </section>
        </>
      )}
      {calendarioAberto && diaSelecionado && (
        <Modal aberto titulo="Escolher outra data" aoFechar={() => setCalendarioAberto(false)}>
          <CalendarioHorarios
            diasComHorarios={new Map(dias.map(([d, hs]) => [d, hs.length]))}
            selecionado={diaSelecionado}
            de={de}
            ate={ate}
            aoEscolher={(d) => {
              setDia(d);
              setCalendarioAberto(false);
            }}
          />
        </Modal>
      )}
    </div>
  );
}
