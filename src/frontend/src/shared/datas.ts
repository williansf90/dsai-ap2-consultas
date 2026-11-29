const FUSO = (import.meta.env.VITE_APP_TIMEZONE ?? import.meta.env.VITE_FUSO_LOCAL ?? "America/Sao_Paulo") as string;

/** Índice 0 = segunda ... 6 = domingo (igual ao backend). */
export const DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"];

export function formatarDataHora(iso: string): string {
  return new Intl.DateTimeFormat("pt-BR", { timeZone: FUSO, dateStyle: "short", timeStyle: "short" }).format(new Date(iso));
}

export function formatarData(iso: string): string {
  return new Intl.DateTimeFormat("pt-BR", { timeZone: FUSO, weekday: "short", day: "2-digit", month: "2-digit" }).format(
    new Date(iso),
  );
}

export function formatarHora(iso: string): string {
  return new Intl.DateTimeFormat("pt-BR", { timeZone: FUSO, hour: "2-digit", minute: "2-digit" }).format(new Date(iso));
}

/** Dia AAAA-MM-DD no fuso de São Paulo (para agrupar horários). */
export function diaLocal(iso: string): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: FUSO }).format(new Date(iso));
}

/** Soma dias a uma data AAAA-MM-DD. */
export function somarDias(dia: string, dias: number): string {
  const d = new Date(`${dia}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + dias);
  return d.toISOString().slice(0, 10);
}

/** Segunda-feira da semana de uma data AAAA-MM-DD. */
export function inicioDaSemana(dia: string): string {
  const semana = new Date(`${dia}T12:00:00Z`).getUTCDay(); // 0 = domingo
  return somarDias(dia, -((semana + 6) % 7));
}

/** Calcula o deslocamento do fuso horário (ex.: "-03:00" ou "+09:00") para um instante local específico.
 *
 * Respeita regras de horário de verão do fuso IANA informado. Sem dependências externas.
 */
export function deslocamentoFuso(fuso: string, ano: number, mes: number, dia: number, hora: number, minuto: number): string {
  // Trata o instante local informado como se fosse UTC, para usar como referência.
  const refUtc = Date.UTC(ano, mes - 1, dia, hora, minuto, 0);

  // Formata esse instante UTC no fuso alvo para ver que horário local ele mostra lá.
  const formatter = new Intl.DateTimeFormat("en-CA", {
    timeZone: fuso,
    hour12: false,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });

  const partes = formatter.formatToParts(new Date(refUtc));
  const pegar = (tipo: string) => Number(partes.find((p) => p.type === tipo)?.value ?? 0);

  const tAno = pegar("year");
  const tMes = pegar("month");
  const tDia = pegar("day");
  const tHora = pegar("hour");
  const tMin = pegar("minute");

  // O mesmo instante UTC expresso como se fosse o horário local do fuso alvo.
  const comoSeFosseLocalUtc = Date.UTC(tAno, tMes - 1, tDia, tHora, tMin, 0);

  // offsetMin > 0: o UTC está à frente do horário local => o fuso fica atrás do UTC => offset negativo (ex.: -03:00).
  const offsetMin = Math.round((refUtc - comoSeFosseLocalUtc) / 60000);
  const sinal = offsetMin <= 0 ? "+" : "-";
  const absMin = Math.abs(offsetMin);
  const h = Math.floor(absMin / 60);
  const m = absMin % 60;
  return `${sinal}${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
}

/** Valor de <input type="datetime-local"> no fuso configurado (VITE_APP_TIMEZONE) -> ISO com offset. */
export function localParaIso(valor: string): string {
  const fuso = import.meta.env.VITE_APP_TIMEZONE ?? import.meta.env.VITE_FUSO_LOCAL ?? "America/Sao_Paulo";
  const [datePart, timePart] = valor.split("T");
  const [ano, mes, dia] = datePart.split("-").map(Number);
  const [hora, minuto] = timePart.split(":").map(Number);
  const offset = deslocamentoFuso(fuso, ano, mes, dia, hora, minuto);
  const segundos = valor.length === 16 ? `${valor}:00` : valor;
  return `${segundos}${offset}`;
}

export function formatarPreco(centavos: number): string {
  return (centavos / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}
