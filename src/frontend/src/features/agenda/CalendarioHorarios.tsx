import { useState } from "react";
import { formatarData } from "@/shared/datas";
import Icone from "@/shared/ui/Icone";

/** Cabeçalhos do calendário, de segunda a domingo (consistente com `DIAS`). */
const CABECALHOS = ["S", "T", "Q", "Q", "S", "S", "D"];

/** "AAAA-MM-DD" -> "AAAA-MM". */
export function mesDe(dia: string): string {
  return dia.slice(0, 7);
}

/** Soma meses a um "AAAA-MM". */
export function somarMeses(mes: string, delta: number): string {
  const [ano, num] = mes.split("-").map(Number);
  const data = new Date(Date.UTC(ano, num - 1 + delta, 1));
  return `${data.getUTCFullYear()}-${String(data.getUTCMonth() + 1).padStart(2, "0")}`;
}

/** Nome do mês em português, ex.: "novembro de 2026" (sempre em UTC: o dia 1 à meia-noite). */
export function nomeDoMes(mes: string): string {
  const [ano, num] = mes.split("-").map(Number);
  return new Intl.DateTimeFormat("pt-BR", { month: "long", year: "numeric", timeZone: "UTC" }).format(
    new Date(Date.UTC(ano, num - 1, 1)),
  );
}

/** Células do mês ("AAAA-MM-DD"), com `null` nos espaços vazios antes do primeiro dia (semana começando na segunda). */
export function gradeDoMes(mes: string): (string | null)[] {
  const [ano, num] = mes.split("-").map(Number);
  const deslocamento = (new Date(Date.UTC(ano, num - 1, 1)).getUTCDay() + 6) % 7; // segunda = 0
  const total = new Date(Date.UTC(ano, num, 0)).getUTCDate();
  return [
    ...Array.from({ length: deslocamento }, () => null),
    ...Array.from({ length: total }, (_, i) => `${mes}-${String(i + 1).padStart(2, "0")}`),
  ];
}

/** ISO fixo do meio-dia local (SP) de um dia "AAAA-MM-DD". */
const isoDoDia = (dia: string) => `${dia}T12:00:00-03:00`;

type Props = {
  /** Contagem de horários livres por dia ("AAAA-MM-DD" -> quantidade). */
  diasComHorarios: Map<string, number>;
  selecionado: string;
  /** Limites da janela consultável carregada ("AAAA-MM-DD"). */
  de: string;
  ate: string;
  aoEscolher: (dia: string) => void;
};

/** Calendário mensal leve (sem dependências): dias com disponibilidade habilitados
 * e marcados, dias passados/fora da janela/sem horários desabilitados. */
export default function CalendarioHorarios({ diasComHorarios, selecionado, de, ate, aoEscolher }: Props) {
  const [mes, setMes] = useState(() => mesDe(selecionado));
  const primeiroMes = mesDe(de);
  const ultimoMes = mesDe(ate);

  return (
    <div className="calendario-mensal">
      <div className="calendario-cabecalho">
        <button
          type="button"
          className="botao-terciario"
          aria-label="Mês anterior"
          disabled={mes <= primeiroMes}
          onClick={() => setMes(somarMeses(mes, -1))}
        >
          <Icone nome="seta-esquerda" tamanho={18} />
        </button>
        <span className="calendario-mes" aria-live="polite">
          {nomeDoMes(mes)}
        </span>
        <button
          type="button"
          className="botao-terciario"
          aria-label="Próximo mês"
          disabled={mes >= ultimoMes}
          onClick={() => setMes(somarMeses(mes, 1))}
        >
          <Icone nome="seta-direita" tamanho={18} />
        </button>
      </div>
      <div className="calendario-grade">
        {CABECALHOS.map((c, i) => (
          <span key={i} className="calendario-semana" aria-hidden="true">
            {c}
          </span>
        ))}
        {gradeDoMes(mes).map((dia, i) => {
          if (dia === null) return <span key={i} aria-hidden="true" />;
          const quantidade = diasComHorarios.get(dia) ?? 0;
          const foraDaJanela = dia < de || dia > ate;
          const rotulo = foraDaJanela
            ? "fora do período consultável"
            : quantidade > 0
              ? `${quantidade} ${quantidade === 1 ? "horário" : "horários"}`
              : "sem horários";
          return (
            <button
              key={dia}
              type="button"
              className="calendario-dia"
              aria-current={dia === selecionado ? "date" : undefined}
              aria-label={`${formatarData(isoDoDia(dia))}, ${rotulo}`}
              disabled={foraDaJanela || quantidade === 0}
              onClick={() => aoEscolher(dia)}
            >
              {Number(dia.slice(8, 10))}
              {quantidade > 0 && !foraDaJanela && <span className="calendario-dia-ponto" aria-hidden="true" />}
            </button>
          );
        })}
      </div>
    </div>
  );
}
