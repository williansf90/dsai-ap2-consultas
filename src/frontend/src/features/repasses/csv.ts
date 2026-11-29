import type { RepasseItem, ResumoProfissionalRepasse } from "./tipos";

/** Campo de CSV no formato pt-BR: separador ";", aspas quando necessário. */
function celula(valor: string | number): string {
  const texto = String(valor);
  return /[";\r\n]/.test(texto) ? `"${texto.replace(/"/g, '""')}"` : texto;
}

function linha(...valores: (string | number)[]): string {
  return `${valores.map(celula).join(";")}\r\n`;
}

/** Valor em centavos no formato pt-BR, sem símbolo (o cabeçalho indica R$). */
function reais(centavos: number): string {
  return (centavos / 100).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

const ROTULO_SITUACAO: Record<string, string> = {
  pendente: "Pendente",
  liquidado: "Liquidado",
  cancelado: "Cancelado",
};

/** CSV da lista de repasses exibida (respeita os filtros aplicados). */
export function gerarCsvRepasses(itens: RepasseItem[]): string {
  const linhas: string[] = [];
  linhas.push(linha("Consulta", "Data e hora", "Tipo", "Profissional", "Unidade", "Forma",
    "Recebido (R$)", "Repasse (R$)", "Situação"));
  for (const item of itens) {
    linhas.push(linha(
      item.consulta_id,
      new Date(item.consulta_inicio).toLocaleString("pt-BR"),
      item.tipo_consulta,
      item.profissional_nome,
      item.unidade_nome,
      item.forma_pagamento,
      reais(item.valor_recebido_centavos),
      reais(item.valor_repasse_centavos),
      ROTULO_SITUACAO[item.situacao] ?? item.situacao,
    ));
  }
  return `﻿${linhas.join("")}`;
}

/** CSV do resumo por profissional (fechamento mensal do período filtrado). */
export function gerarCsvResumoRepasses(resumo: ResumoProfissionalRepasse[]): string {
  const linhas: string[] = [];
  linhas.push(linha("Profissional", "Pendente (R$)", "Liquidado (R$)", "Cancelado (R$)",
    "Quantidade", "Débitos pendentes (R$)"));
  for (const item of resumo) {
    linhas.push(linha(
      item.nome,
      reais(item.pendente_centavos),
      reais(item.liquidado_centavos),
      reais(item.cancelado_centavos),
      item.quantidade,
      reais(item.debitos_pendentes_centavos),
    ));
  }
  return `﻿${linhas.join("")}`;
}
