import { fireEvent, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import RepassesAdmin from "@/features/repasses/RepassesAdmin";
import MeusRepasses from "@/features/repasses/MeusRepasses";
import { gerarCsvRepasses, gerarCsvResumoRepasses } from "@/features/repasses/csv";
import type { AjusteRepasse, RegraRepasse, RepasseItem, ResumoProfissionalRepasse } from "@/features/repasses/tipos";
import { mockFetch, renderizar } from "./apoio";

const TOKENS = { access_token: "a", refresh_token: "r" };
const ADMIN = { id: 1, nome: "Ana Admin", email: "ana@t.com", perfil: "admin" };
const PROFISSIONAL = { id: 9, nome: "Dr. João Souza", email: "joao@t.com", perfil: "profissional" };
const UNIDADES = [{ id: 5, nome: "Unidade Centro", endereco: "Rua A, 1" }];
const PROFISSIONAIS = [{ id: 10, nome: "Dr. João Souza" }];

const REPASSE_PENDENTE: RepasseItem = {
  id: 1, consulta_id: 11, consulta_inicio: "2026-11-20T12:00:00-03:00", tipo_consulta: "Consulta",
  forma_pagamento: "pix", profissional_id: 10, profissional_nome: "Dr. João Souza",
  unidade_id: 5, unidade_nome: "Unidade Centro", valor_recebido_centavos: 25000,
  valor_repasse_centavos: 7500, tipo_aplicado: "percentual", situacao: "pendente",
  criado_em: "2026-11-20T13:00:00-03:00", liquidado_em: null,
};
const REPASSE_LIQUIDADO: RepasseItem = {
  ...REPASSE_PENDENTE, id: 2, situacao: "liquidado", liquidado_em: "2026-11-21T10:00:00-03:00",
};
const DETALHE = {
  ...REPASSE_PENDENTE, regra_id: 3, percentual_aplicado: 30, valor_fixo_aplicado_centavos: null,
  liquidado_valor_centavos: null, liquidado_por_nome: null, cancelado_em: null,
};
const RESUMO: ResumoProfissionalRepasse[] = [{
  profissional_id: 10, nome: "Dr. João Souza", pendente_centavos: 7500, liquidado_centavos: 7500,
  cancelado_centavos: 0, quantidade: 2, debitos_pendentes_centavos: 0,
}];
const AJUSTE: AjusteRepasse = {
  id: 7, repasse_id: 2, consulta_id: 11, tipo: "debito_estorno", valor_centavos: 7500,
  situacao: "pendente", motivo: "Estorno do pagamento", profissional_id: 10,
  profissional_nome: "Dr. João Souza", criado_em: "2026-11-22T09:00:00-03:00",
  compensado_em: null, compensado_por_nome: null,
};
const REGRA: RegraRepasse = {
  id: 3, profissional_id: 10, profissional_nome: "Dr. João Souza", unidade_id: 5,
  unidade_nome: "Unidade Centro", tipo: "percentual", percentual: 30, valor_fixo_centavos: null,
  vigencia_inicio: "2026-11-01", vigencia_fim: null, criado_em: "2026-11-01T08:00:00-03:00",
  atualizado_em: null,
};

function entrar() {
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
}

function rotasAdmin(opcoes: { lista?: object; resumo?: ResumoProfissionalRepasse[]; ajustes?: AjusteRepasse[];
  regras?: RegraRepasse[]; erroLista?: number } = {}) {
  const pagina = opcoes.lista ?? { itens: [REPASSE_PENDENTE, REPASSE_LIQUIDADO], total: 2, pagina: 1, paginas: 1 };
  return [
    (url: string) => (url.endsWith("/auth/eu") ? { corpo: ADMIN } : undefined),
    (url: string) => (url.endsWith("/fila/unidades") ? { corpo: UNIDADES } : undefined),
    (url: string) => (url.endsWith("/relatorios/profissionais") ? { corpo: PROFISSIONAIS } : undefined),
    (url: string, init?: RequestInit) => {
      if (url.endsWith("/repasses/regras") && (!init?.method || init.method === "GET")) {
        return { corpo: opcoes.regras ?? [REGRA] };
      }
      if (url.endsWith("/repasses/regras") || /\/repasses\/regras\/\d+$/.test(url)) {
        return { corpo: REGRA };
      }
      if (url.includes("/repasses/ajustes/") && url.includes("/compensar")) {
        return { corpo: { ...AJUSTE, situacao: "compensado" } };
      }
      if (url.includes("/repasses/ajustes") && !init?.method) {
        return { corpo: opcoes.ajustes ?? [AJUSTE] };
      }
      if (url.includes("/repasses/resumo")) {
        return { corpo: opcoes.resumo ?? RESUMO };
      }
      if (url.includes("/repasses/") && url.includes("/liquidar")) {
        return { corpo: { ...DETALHE, situacao: "liquidado" } };
      }
      if (/\/repasses\/\d+$/.test(url) && !init?.method) {
        return { corpo: DETALHE };
      }
      if (url.includes("/repasses?")) {
        return opcoes.erroLista
          ? { status: opcoes.erroLista, corpo: { detail: "Erro no servidor. Tente novamente em instantes." } }
          : { corpo: pagina };
      }
      return undefined;
    },
  ];
}

test("visão geral mostra filtros, cards, lista e fechamento por profissional", async () => {
  entrar();
  mockFetch(...rotasAdmin());
  renderizar(<RepassesAdmin />);
  expect(await screen.findByText("Pendente", { selector: ".indicador-rotulo" })).toBeInTheDocument();
  expect(screen.getAllByText("R$ 75,00").length).toBeGreaterThanOrEqual(4); // cards + linhas + resumo
  expect(screen.getAllByText("Dr. João Souza").length).toBeGreaterThanOrEqual(3); // linhas + resumo (+ opção do filtro)
  expect(screen.getByText("Fechamento do período por profissional")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Exportar CSV" })).toBeEnabled();
  expect(screen.getByRole("button", { name: "Exportar CSV do resumo" })).toBeEnabled();
  expect(screen.getAllByRole("cell", { name: "Unidade Centro" }).length).toBeGreaterThanOrEqual(2);
});

test("filtros de profissional, unidade e situação vão para a API", async () => {
  entrar();
  const fetch = mockFetch(...rotasAdmin());
  renderizar(<RepassesAdmin />);
  await screen.findByText("Fechamento do período por profissional");
  await screen.findByText("Dr. João Souza", { selector: "option" }); // filtros carregados
  await userEvent.selectOptions(screen.getByLabelText("Profissional repasses"), "10");
  await userEvent.selectOptions(screen.getByLabelText("Unidade repasses"), "5");
  await userEvent.selectOptions(screen.getByLabelText("Situação repasses"), "pendente");
  const urls = fetch.mock.calls.map((c) => String(c[0]));
  expect(urls.some((u) => u.includes("/repasses?") && u.includes("profissional_id=10")
    && u.includes("unidade_id=5") && u.includes("situacao=pendente"))).toBe(true);
});

test("liquidar pendente confirma em dois passos e chama a API", async () => {
  entrar();
  const fetch = mockFetch(...rotasAdmin({ lista: { itens: [REPASSE_PENDENTE], total: 1, pagina: 1, paginas: 1 } }));
  renderizar(<RepassesAdmin />);
  await screen.findByText("Fechamento do período por profissional");
  await userEvent.click(await screen.findByRole("button", { name: "Liquidar" }));
  await userEvent.click(screen.getByRole("button", { name: "Confirmar" }));
  const chamadas = fetch.mock.calls.filter((c) => String(c[1]?.method) === "POST"
    && String(c[0]).includes("/liquidar"));
  expect(chamadas).toHaveLength(1);
});

test("detalhe mostra o cálculo e a consulta", async () => {
  entrar();
  mockFetch(...rotasAdmin({ lista: { itens: [REPASSE_PENDENTE], total: 1, pagina: 1, paginas: 1 } }));
  renderizar(<RepassesAdmin />);
  await screen.findByText("Fechamento do período por profissional");
  await userEvent.click(await screen.findByRole("button", { name: "Detalhe" }));
  expect(await screen.findByText("Detalhe do repasse #1")).toBeInTheDocument();
  expect(screen.getByText("Valor recebido:").parentElement).toHaveTextContent("R$ 250,00");
  expect(screen.getByText("Regra aplicada:").parentElement).toHaveTextContent("30%");
});

test("sem repasses mostra estado vazio e desabilita o CSV", async () => {
  entrar();
  mockFetch(...rotasAdmin({ lista: { itens: [], total: 0, pagina: 1, paginas: 1 }, resumo: [] }));
  renderizar(<RepassesAdmin />);
  expect((await screen.findAllByText("Nenhum repasse no período.")).length).toBeGreaterThanOrEqual(1);
  expect(screen.getByRole("button", { name: "Exportar CSV" })).toBeDisabled();
});

test("erro da API aparece com alerta", async () => {
  entrar();
  mockFetch(...rotasAdmin({ erroLista: 500, resumo: [] }));
  renderizar(<RepassesAdmin />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Erro no servidor");
});

test("aba de ajustes lista débitos e compensa pendente", async () => {
  entrar();
  const fetch = mockFetch(...rotasAdmin());
  renderizar(<RepassesAdmin />);
  await screen.findByText("Fechamento do período por profissional");
  await userEvent.click(screen.getByRole("tab", { name: "Ajustes" }));
  expect(await screen.findByText("Estorno do pagamento")).toBeInTheDocument();
  expect(screen.getByText("R$ 75,00")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Compensar" }));
  await userEvent.click(screen.getByRole("button", { name: "Confirmar" }));
  const chamadas = fetch.mock.calls.filter((c) => String(c[1]?.method) === "POST"
    && String(c[0]).includes("/repasses/ajustes/7/compensar"));
  expect(chamadas).toHaveLength(1);
});

test("aba de regras cria regra percentual pela API", async () => {
  entrar();
  const fetch = mockFetch(...rotasAdmin({ regras: [] }));
  renderizar(<RepassesAdmin />);
  await screen.findByText("Fechamento do período por profissional");
  await userEvent.click(screen.getByRole("tab", { name: "Regras" }));
  await screen.findByText("Nova regra");
  await userEvent.selectOptions(screen.getByLabelText("Profissional da regra"), "10");
  await userEvent.selectOptions(screen.getByLabelText("Unidade da regra"), "5");
  fireEvent.change(screen.getByLabelText("Vigência inicial da regra"), { target: { value: "2026-11-01" } });
  await userEvent.click(screen.getByRole("button", { name: "Criar regra" }));
  const chamada = fetch.mock.calls.find((c) => String(c[1]?.method) === "POST"
    && String(c[0]).endsWith("/repasses/regras"));
  expect(chamada).toBeTruthy();
  const corpo = JSON.parse(String(chamada![1]!.body));
  expect(corpo).toMatchObject({ profissional_id: 10, unidade_id: 5, tipo: "percentual",
                                percentual: 30, vigencia_inicio: "2026-11-01", valor_fixo_centavos: null });
});

test("aba de regras lista cadastradas e permite editar", async () => {
  entrar();
  const fetch = mockFetch(...rotasAdmin());
  renderizar(<RepassesAdmin />);
  await screen.findByText("Fechamento do período por profissional");
  await userEvent.click(screen.getByRole("tab", { name: "Regras" }));
  await screen.findByText("Regras cadastradas");
  expect(screen.getByText("30% do valor recebido")).toBeInTheDocument();
  expect(screen.getByText("2026-11-01 até sem fim")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Editar" }));
  await userEvent.click(screen.getByRole("button", { name: "Salvar alterações" }));
  const chamada = fetch.mock.calls.find((c) => String(c[1]?.method) === "PATCH"
    && String(c[0]).endsWith("/repasses/regras/3"));
  expect(chamada).toBeTruthy();
});

test("extrato do profissional mostra totais, histórico e detalhe", async () => {
  entrar();
  mockFetch(
    (url: string) => (url.endsWith("/auth/eu") ? { corpo: PROFISSIONAL } : undefined),
    (url: string) => (url.endsWith("/repasses/minhas/resumo")
      ? { corpo: { pendente_centavos: 7500, liquidado_centavos: 7500, debitos_pendentes_centavos: 0, quantidade: 2 } }
      : undefined),
    (url: string, init?: RequestInit) => {
      if (/\/repasses\/minhas\/\d+$/.test(url) && !init?.method) return { corpo: DETALHE };
      if (url.includes("/repasses/minhas?")) return { corpo: [REPASSE_PENDENTE, REPASSE_LIQUIDADO] };
      return undefined;
    },
  );
  renderizar(<MeusRepasses />);
  expect(await screen.findByText("A receber (pendente)")).toBeInTheDocument();
  expect(screen.getByText("Liquidado (pago)")).toBeInTheDocument();
  expect(screen.getAllByText("R$ 75,00").length).toBeGreaterThanOrEqual(4);
  expect(screen.getByRole("button", { name: "Exportar CSV" })).toBeEnabled();
  await userEvent.click(screen.getAllByRole("button", { name: "Detalhe" })[0]);
  expect(await screen.findByText("Detalhe do repasse #1")).toBeInTheDocument();
  expect(screen.getByText("Regra aplicada:").parentElement).toHaveTextContent("30%");
});

test("extrato sem repasses mostra estado vazio", async () => {
  entrar();
  mockFetch(
    (url: string) => (url.endsWith("/auth/eu") ? { corpo: PROFISSIONAL } : undefined),
    (url: string) => (url.endsWith("/repasses/minhas/resumo")
      ? { corpo: { pendente_centavos: 0, liquidado_centavos: 0, debitos_pendentes_centavos: 0, quantidade: 0 } }
      : undefined),
    (url: string) => (url.includes("/repasses/minhas?") ? { corpo: [] } : undefined),
  );
  renderizar(<MeusRepasses />);
  expect(await screen.findByText("Nenhum repasse no período.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Exportar CSV" })).toBeDisabled();
});

test("csv de repasses e do resumo usa formato pt-BR", () => {
  const lista = gerarCsvRepasses([REPASSE_PENDENTE]);
  expect(lista.startsWith("﻿")).toBe(true);
  expect(lista).toContain("Recebido (R$);Repasse (R$);Situação");
  expect(lista).toContain("Dr. João Souza;Unidade Centro;pix;250,00;75,00;Pendente");
  const resumo = gerarCsvResumoRepasses(RESUMO);
  expect(resumo.startsWith("﻿")).toBe(true);
  expect(resumo).toContain("Dr. João Souza;75,00;75,00;0,00;2;0,00");
});
