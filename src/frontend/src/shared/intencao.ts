export type IntencaoAgendamento = {
  profissionalId: number;
  tipoConsultaId: number;
  unidadeId: number;
  /** ISO 8601 com fuso, exatamente como recebido da API — nunca convertido. */
  inicio: string;
};

export type ResultadoIntencao =
  | { valida: true; intencao: IntencaoAgendamento }
  | { valida: false; mensagem: string };

const PARAMETROS = ["profissional", "tipo", "unidade", "inicio"] as const;

const ISO_COM_FUSO = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?(\.\d+)?(Z|[+-]\d{2}:\d{2})$/;

function inteiroPositivo(valor: string | null): number | null {
  if (!valor || !/^\d+$/.test(valor)) return null;
  const numero = Number(valor);
  return Number.isSafeInteger(numero) && numero > 0 ? numero : null;
}

/** Constrói a query string da intenção exclusivamente com URLSearchParams:
 * o `+` de offsets positivos vira `%2B` e o ISO não é alterado. */
export function montarIntencao(intencao: IntencaoAgendamento): string {
  const params = new URLSearchParams();
  params.set("profissional", String(intencao.profissionalId));
  params.set("tipo", String(intencao.tipoConsultaId));
  params.set("unidade", String(intencao.unidadeId));
  params.set("inicio", intencao.inicio);
  return params.toString();
}

/** Lê e valida a intenção a partir da query string, sem converter o instante. */
export function lerIntencao(search: string): ResultadoIntencao {
  const params = new URLSearchParams(search);
  for (const campo of PARAMETROS) {
    if (!params.has(campo)) {
      return {
        valida: false,
        mensagem: `Faltam dados do horário (${campo}). Escolha um horário na página do profissional.`,
      };
    }
  }
  const profissional = inteiroPositivo(params.get("profissional"));
  const tipo = inteiroPositivo(params.get("tipo"));
  const unidade = inteiroPositivo(params.get("unidade"));
  if (profissional === null || tipo === null || unidade === null) {
    return {
      valida: false,
      mensagem: "Dados inválidos na seleção. Escolha um horário na página do profissional.",
    };
  }
  const inicio = params.get("inicio") ?? "";
  if (!ISO_COM_FUSO.test(inicio) || Number.isNaN(new Date(inicio).getTime())) {
    return { valida: false, mensagem: "O horário selecionado é inválido. Escolha outro horário." };
  }
  return {
    valida: true,
    intencao: { profissionalId: profissional, tipoConsultaId: tipo, unidadeId: unidade, inicio },
  };
}
