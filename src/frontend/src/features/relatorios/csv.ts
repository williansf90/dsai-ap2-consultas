import type { Relatorio } from "./tipos";

/** Campo de CSV no formato pt-BR: separador ";", aspas quando necessário. */
function celula(valor: string | number): string {
  const texto = String(valor);
  return /[";\r\n]/.test(texto) ? `"${texto.replace(/"/g, '""')}"` : texto;
}

/** Percentual com vírgula decimal; "—" quando o indicador não tem denominador. */
export function porcentagem(valor: number | null): string {
  if (valor === null) return "—";
  return `${valor.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;
}

function linha(...valores: (string | number)[]): string {
  return `${valores.map(celula).join(";")}\r\n`;
}

/** CSV do relatório exibido (respeita os filtros aplicados). BOM para acentos no Excel. */
export function gerarCsvRelatorio(relatorio: Relatorio): string {
  const i = relatorio.indicadores;
  const linhas: string[] = [];
  linhas.push(linha("Indicadores"));
  linhas.push(linha("Total de consultas", i.total));
  linhas.push(linha("Realizadas", i.realizadas));
  linhas.push(linha("Agendadas", i.agendadas));
  linhas.push(linha("Canceladas", i.canceladas));
  linhas.push(linha("Faltas", i.faltas));
  linhas.push(linha("Taxa de comparecimento", porcentagem(i.taxa_comparecimento)));
  linhas.push(linha("Taxa de cancelamento", porcentagem(i.taxa_cancelamento)));
  linhas.push(linha(""));
  linhas.push(linha("Evolução diária"));
  linhas.push(linha("Data", "Total", "Realizadas", "Agendadas", "Canceladas", "Faltas"));
  for (const dia of relatorio.por_dia) {
    linhas.push(linha(dia.data, dia.total, dia.realizadas, dia.agendadas, dia.canceladas, dia.faltas));
  }
  linhas.push(linha(""));
  linhas.push(linha("Desempenho por profissional"));
  linhas.push(linha("Profissional", "Total", "Realizadas", "Canceladas", "Faltas"));
  for (const p of relatorio.por_profissional) {
    linhas.push(linha(p.nome, p.total, p.realizadas, p.canceladas, p.faltas));
  }
  return `﻿${linhas.join("")}`;
}
