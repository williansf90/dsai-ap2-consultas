import type { Financeiro, Relatorio } from "./tipos";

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

/** Valor em centavos no formato pt-BR, sem símbolo (o cabeçalho indica R$). */
function reais(centavos: number): string {
  return (centavos / 100).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

/** CSV do financeiro exibido (respeita os filtros aplicados). BOM para acentos no Excel. */
export function gerarCsvFinanceiro(relatorio: Financeiro): string {
  const i = relatorio.indicadores;
  const linhas: string[] = [];
  linhas.push(linha("Financeiro"));
  linhas.push(linha(""));
  linhas.push(linha("Indicadores"));
  linhas.push(linha("Total recebido (R$)", reais(i.recebido_centavos)));
  linhas.push(linha("Total pendente (R$)", reais(i.pendente_centavos)));
  linhas.push(linha("Total estornado (R$)", reais(i.estornado_centavos)));
  linhas.push(linha("Receita líquida (R$)", reais(i.receita_liquida_centavos)));
  linhas.push(linha("Pagamentos pagos", i.pagos));
  linhas.push(linha("Pagamentos pendentes", i.pendentes));
  linhas.push(linha("Pagamentos estornados", i.estornados));
  linhas.push(linha(""));
  linhas.push(linha("Evolução diária"));
  linhas.push(linha("Data", "Recebido (R$)", "Estornado (R$)"));
  for (const dia of relatorio.por_dia) {
    linhas.push(linha(dia.data, reais(dia.recebido_centavos), reais(dia.estornado_centavos)));
  }
  linhas.push(linha(""));
  linhas.push(linha("Recebido por forma de pagamento"));
  linhas.push(linha("Forma", "Valor (R$)"));
  for (const forma of relatorio.por_forma) {
    linhas.push(linha(forma.forma, reais(forma.valor_centavos)));
  }
  linhas.push(linha(""));
  linhas.push(linha("Recebido por unidade"));
  linhas.push(linha("Unidade", "Valor (R$)"));
  for (const unidade of relatorio.por_unidade) {
    linhas.push(linha(unidade.nome, reais(unidade.valor_centavos)));
  }
  linhas.push(linha(""));
  linhas.push(linha("Recebido por profissional"));
  linhas.push(linha("Profissional", "Valor (R$)"));
  for (const profissional of relatorio.por_profissional) {
    linhas.push(linha(profissional.nome, reais(profissional.valor_centavos)));
  }
  return `﻿${linhas.join("")}`;
}
