import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import Relatorios from "@/features/relatorios/Relatorios";
import { gerarCsvRelatorio, porcentagem } from "@/features/relatorios/csv";
import type { Relatorio } from "@/features/relatorios/tipos";
import { mockFetch, renderizar } from "./apoio";

const UNIDADES = [{ id: 5, nome: "Unidade Centro", endereco: "Rua A, 1" }];
const PROFISSIONAIS = [{ id: 10, nome: "Dr. João Souza" }];

const relatorioExemplo: Relatorio = {
  indicadores: {
    total: 6,
    realizadas: 3,
    agendadas: 1,
    canceladas: 1,
    faltas: 1,
    taxa_comparecimento: 75.0,
    taxa_cancelamento: 16.7,
  },
  por_dia: [
    { data: "2026-10-12", total: 2, realizadas: 1, agendadas: 0, canceladas: 0, faltas: 1 },
    { data: "2026-10-13", total: 4, realizadas: 2, agendadas: 1, canceladas: 1, faltas: 0 },
  ],
  por_profissional: [
    { profissional_id: 10, nome: "Dr. João Souza", total: 6, realizadas: 3, canceladas: 1, faltas: 1 },
  ],
};

function rotasRelatorio(relatorio: Relatorio = relatorioExemplo, erro?: number) {
  return [
    (url: string) => (url.endsWith("/fila/unidades") ? { corpo: UNIDADES } : undefined),
    (url: string) => (url.includes("/relatorios/profissionais") ? { corpo: PROFISSIONAIS } : undefined),
    (url: string) =>
      url.includes("/relatorios/indicadores")
        ? erro
          ? { status: erro, corpo: { detail: "Erro no servidor. Tente novamente em instantes." } }
          : { corpo: relatorio }
        : undefined,
  ];
}

test("mostra indicadores, evolução diária e desempenho por profissional", async () => {
  mockFetch(...rotasRelatorio());
  renderizar(<Relatorios />);
  expect(await screen.findByText("Total de consultas")).toBeInTheDocument();
  expect(screen.getByText("75,0%")).toBeInTheDocument(); // taxa de comparecimento
  expect(screen.getByText("16,7%")).toBeInTheDocument(); // taxa de cancelamento
  expect(screen.getByText("Evolução diária")).toBeInTheDocument();
  expect(screen.getByRole("img", { name: "Evolução diária de consultas no período" })).toBeInTheDocument();
  expect(screen.getByRole("cell", { name: "Dr. João Souza" })).toBeInTheDocument(); // tabela por profissional
  expect(screen.getByRole("button", { name: "Exportar CSV" })).toBeEnabled();
});

test("mostra erro quando a API falha", async () => {
  mockFetch(...rotasRelatorio(relatorioExemplo, 500));
  renderizar(<Relatorios />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Erro no servidor");
});

test("sem consultas no período mostra estado vazio e desabilita a exportação", async () => {
  mockFetch(
    ...rotasRelatorio({
      indicadores: {
        total: 0, realizadas: 0, agendadas: 0, canceladas: 0, faltas: 0,
        taxa_comparecimento: null, taxa_cancelamento: null,
      },
      por_dia: [],
      por_profissional: [],
    }),
  );
  renderizar(<Relatorios />);
  expect(await screen.findByText("Nenhuma consulta no período.")).toBeInTheDocument();
  expect(screen.getAllByText("—")).toHaveLength(2); // taxas sem denominador
  expect(screen.getByRole("button", { name: "Exportar CSV" })).toBeDisabled();
});

test("trocar o profissional refaz a busca com o filtro aplicado", async () => {
  const fetch = mockFetch(...rotasRelatorio());
  renderizar(<Relatorios />);
  await screen.findByRole("option", { name: "Dr. João Souza" }); // opções carregadas
  await userEvent.selectOptions(screen.getByLabelText("Profissional"), "10");
  await waitFor(() =>
    expect(fetch.mock.calls.some(([u]) => String(u).includes("/relatorios/indicadores") && String(u).includes("profissional_id=10"))).toBe(
      true,
    ),
  );
});

test("exportar CSV baixa os dados exibidos, com acentos", async () => {
  mockFetch(...rotasRelatorio());
  const originalCreate = URL.createObjectURL;
  const originalRevoke = URL.revokeObjectURL;
  URL.createObjectURL = vi.fn(() => "blob:relatorio");
  URL.revokeObjectURL = vi.fn();
  const clicar = vi.fn();
  HTMLAnchorElement.prototype.click = clicar;
  try {
    renderizar(<Relatorios />);
    await userEvent.click(await screen.findByRole("button", { name: "Exportar CSV" }));
    await waitFor(() => expect(clicar).toHaveBeenCalled());
    const blob = (URL.createObjectURL as unknown as ReturnType<typeof vi.fn>).mock.calls[0][0] as Blob;
    const texto = await new Promise<string>((resolver, rejeitar) => {
      const leitor = new FileReader();
      leitor.onload = () => resolver(String(leitor.result));
      leitor.onerror = () => rejeitar(leitor.error);
      leitor.readAsText(blob);
    });
    // o BOM é consumido pela decodificação UTF-8 do FileReader; o conteúdo é o que importa
    expect(texto).toContain("Indicadores");
    expect(texto).toContain("Dr. João Souza");
    expect(texto).toContain("75,0%");
  } finally {
    URL.createObjectURL = originalCreate;
    URL.revokeObjectURL = originalRevoke;
    vi.restoreAllMocks();
  }
});

// ---------- CSV puro ----------

test("porcentagem formata com vírgula e trata denominador zero", () => {
  expect(porcentagem(66.7)).toBe("66,7%");
  expect(porcentagem(100.0)).toBe("100,0%");
  expect(porcentagem(null)).toBe("—");
});

test("csv escapa aspas e ponto e vírgula nos nomes", () => {
  const relatorio: Relatorio = {
    indicadores: {
      total: 1, realizadas: 1, agendadas: 0, canceladas: 0, faltas: 0,
      taxa_comparecimento: 100.0, taxa_cancelamento: 0.0,
    },
    por_dia: [{ data: "2026-10-12", total: 1, realizadas: 1, agendadas: 0, canceladas: 0, faltas: 0 }],
    por_profissional: [
      { profissional_id: 7, nome: 'Dr. "Nóbrega"; Jr.', total: 1, realizadas: 1, canceladas: 0, faltas: 0 },
    ],
  };
  const texto = gerarCsvRelatorio(relatorio);
  expect(texto.startsWith("﻿")).toBe(true); // BOM para acentos no Excel
  expect(texto).toContain('"Dr. ""Nóbrega""; Jr."');
});
