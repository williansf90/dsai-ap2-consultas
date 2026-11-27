import { useQuery } from "@tanstack/react-query";
import { api } from "@/shared/api";
import { diaLocal, formatarData, formatarHora } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";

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
  return [...grupos.entries()];
}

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
  const nomeUnidade = (id: number) => unidades.find((u) => u.id === id)?.nome ?? "";
  const horarios = unidadeId == null ? data : (data ?? []).filter((h) => h.unidade_id === unidadeId);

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
  if (!horarios?.length) {
    return <EstadoVazio titulo="Sem horários livres para os filtros escolhidos nos próximos 30 dias." />;
  }

  return (
    <div className="horarios-lista">
      {agruparPorDia(horarios).map(([dia, horariosDoDia]) => (
        <section key={dia} className="horarios-dia" aria-label={formatarData(horariosDoDia[0].inicio)}>
          <h3>{formatarData(horariosDoDia[0].inicio)}</h3>
          <div className="horarios">
            {horariosDoDia.map((h) => (
              <button
                key={h.inicio}
                type="button"
                aria-pressed={selecionado?.inicio === h.inicio}
                title={nomeUnidade(h.unidade_id)}
                onClick={() => aoSelecionar(h)}
              >
                {formatarHora(h.inicio)}
                {unidades.length > 1 && <small> · {nomeUnidade(h.unidade_id)}</small>}
              </button>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
