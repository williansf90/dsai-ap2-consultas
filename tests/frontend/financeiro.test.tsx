import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import Relatorios from "@/features/relatorios/Relatorios";
import { gerarCsvFinanceiro } from "@/features/relatorios/csv";
import type { Financeiro } from "@/features/relatorios/tipos";
import { mockFetch, renderizar } from "./apoio";

const TOKENS = { access_token: "a", refresh_token: "r" };
const ADMIN = { id: 1, nome: "Ana Admin", email: "ana@t.com", perfil: "admin" };
const UNIDADES = [{ id: 5, nome: "Unidade Centro", endereco: "Rua A, 1" }];
const PROFISSIONAIS = [{ id: 10, nome: "Dr. João Souza" }];

const operacionalExemplo = {
  indicadores: {
    total: 1, realizadas: 1, agendadas: 0, canceladas: 0, faltas: 0,
    taxa_comparecimento: 100.0, taxa_cancelamento: 0.0,
  },
  por_dia: [{ data: "2026-11-20", total: 1, realizadas: 1, agendadas: 0, canceladas: 0, faltas: 0 }],
  por_profissional: [
    { profissional_id: 10, nome: "Dr. João Souza", total: 1, realizadas: 1, canceladas: 0, faltas: 0 },
  ],
};

const financeiroExemplo: Financeiro = {
  indicadores: {
    recebido_centavos: 75000, pendente_centavos: 30000, estornado_centavos: 15000,
    receita_liquida_centavos: 60000, pagos: 2, pendentes: 1, estornados: 1,
  },
  por_forma: [
    { forma: "pix", valor_centavos: 50000 },
    { forma: "dinheiro", valor_centavos: 25000 },
  ],
  por_unidade: [{ unidade_id: 5, nome: "Unidade Centro", valor_centavos: 75000 }],
  por_profissional: [{ profissional_id: 10, nome: "Dr. João Souza", valor_centavos: 75000 }],
  por_dia: [{ data: "2026-11-20", recebido_centavos: 75000, estornado_centavos: 15000 }],
};

function entrar() {
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
}

function rotas(financeiro: Financeiro = financeiroExemplo, erro?: number) {
  return [
    (url: string) => (url.endsWith("/auth/eu") ? { corpo: ADMIN } : undefined),
    (url: string) => (url.endsWith("/fila/unidades") ? { corpo: UNIDADES } : undefined),
    (url: string) => (url.includes("/relatorios/profissionais") ? { corpo: PROFISSIONAIS } : undefined),
    (url: string) => (url.includes("/relatorios/indicadores") ? { corpo: operacionalExemplo } : undefined),
    (url: string) =>
      url.includes("/relatorios/financeiro")
        ? erro
          ? { status: erro, corpo: { detail: "Erro no servidor. Tente novamente em instantes." } }
          : { corpo: financeiro }
        : undefined,
  ];
}

async function abrirFinanceiro() {
  await userEvent.click(screen.getByRole("tab", { name: "Financeiro" }));
}

test("aba Financeiro mostra cards, gráfico e tabelas com valores em reais", async () => {
  entrar();
  mockFetch(...rotas());
  renderizar(<Relatorios />);
  await screen.findByText("Total de consultas"); // aba operacional preservada
  await abrirFinanceiro();
  expect(await screen.findByText("Total recebido")).toBeInTheDocument();
  expect(screen.getAllByText("R$ 750,00")).toHaveLength(3); // card + por unidade + por profissional
  expect(screen.getByText("R$ 300,00")).toBeInTheDocument(); // pendente
  expect(screen.getByText("R$ 150,00")).toBeInTheDocument(); // estornado
  expect(screen.getByText("R$ 600,00")).toBeInTheDocument(); // líquida
  expect(screen.getByText("2 pagos · 1 pendentes · 1 estornados")).toBeInTheDocument();
  expect(screen.getByRole("img", { name: "Evolução financeira diária do período" })).toBeInTheDocument();
  expect(screen.getByText("Distribuição por forma de pagamento")).toBeInTheDocument();
  expect(screen.getByRole("cell", { name: "Pix" })).toBeInTheDocument();
  expect(screen.getByText("Recebido por unidade")).toBeInTheDocument();
  expect(screen.getByText("Recebido por profissional")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Exportar CSV" })).toBeEnabled();
});

test("filtros de unidade e profissional vão para a API financeira", async () => {
  entrar();
  const fetch = mockFetch(...rotas());
  renderizar(<Relatorios />);
  await screen.findByText("Total de consultas");
  await abrirFinanceiro();
  await screen.findByText("Total recebido");
  await userEvent.selectOptions(screen.getByLabelText("Unidade financeiro"), "5");
  await userEvent.selectOptions(screen.getByLabelText("Profissional financeiro"), "10");
  const urls = fetch.mock.calls.map((c) => String(c[0]));
  expect(urls.some((u) => u.includes("/relatorios/financeiro?") && u.includes("unidade_id=5") && u.includes("profissional_id=10"))).toBe(true);
});

test("sem pagamentos mostra estado vazio e desabilita o CSV", async () => {
  entrar();
  mockFetch(...rotas({
    indicadores: {
      recebido_centavos: 0, pendente_centavos: 0, estornado_centavos: 0,
      receita_liquida_centavos: 0, pagos: 0, pendentes: 0, estornados: 0,
    },
    por_forma: [], por_unidade: [], por_profissional: [],
    por_dia: [{ data: "2026-11-20", recebido_centavos: 0, estornado_centavos: 0 }],
  }));
  renderizar(<Relatorios />);
  await screen.findByText("Total de consultas");
  await abrirFinanceiro();
  expect(await screen.findByText("Nenhum pagamento no período.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Exportar CSV" })).toBeDisabled();
});

test("mostra erro quando a API financeira falha", async () => {
  entrar();
  mockFetch(...rotas(financeiroExemplo, 500));
  renderizar(<Relatorios />);
  await screen.findByText("Total de consultas");
  await abrirFinanceiro();
  expect(await screen.findByRole("alert")).toHaveTextContent("Erro no servidor");
});

test("csv financeiro respeita os dados filtrados e usa formato pt-BR", () => {
  const texto = gerarCsvFinanceiro(financeiroExemplo);
  expect(texto.startsWith("﻿")).toBe(true); // BOM
  expect(texto).toContain("Total recebido (R$);750,00");
  expect(texto).toContain("Receita líquida (R$);600,00");
  expect(texto).toContain("Evolução diária");
  expect(texto).toContain("2026-11-20;750,00;150,00");
  expect(texto).toContain("pix;500,00");
  expect(texto).toContain("Unidade Centro;750,00");
  expect(texto).toContain("Dr. João Souza;750,00");
});
