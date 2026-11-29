import { act, fireEvent, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import PainelChamadas from "@/features/painel/PainelChamadas";
import { mockFetch, renderizar } from "./apoio";

const unidades = [
  { id: 1, nome: "Unidade Centro", endereco: "Rua A" },
  { id: 2, nome: "Unidade Leste", endereco: "Rua B" },
];

const chamadas = [
  {
    senha: "007",
    sala: { nome: "Consultório 2", codigo: "C2" },
    chamado_em: "2026-11-28T13:05:00Z",
    status: "em_atendimento",
  },
  {
    senha: "006",
    sala: { nome: "Consultório 1", codigo: "C1" },
    chamado_em: "2026-11-28T13:00:00Z",
    status: "em_atendimento",
  },
];

function mockPainel(corpo: unknown = chamadas, unidadesMock: unknown[] = unidades) {
  return mockFetch(
    (url) => (url.includes("/fila/unidades") ? { corpo: unidadesMock } : undefined),
    (url) => (url.includes("/painel-chamadas?") ? { corpo } : undefined),
  );
}

test("renderiza a senha em destaque, a sala e as últimas chamadas", async () => {
  mockPainel();
  renderizar(<PainelChamadas />);
  expect(await screen.findByText("007")).toBeInTheDocument();
  expect(screen.getByText("Consultório 2 (C2)")).toBeInTheDocument();
  expect(screen.getByText("Últimas chamadas")).toBeInTheDocument();
  expect(screen.getByText("006")).toBeInTheDocument();
  expect(screen.getByText("Consultório 1")).toBeInTheDocument();
  expect(screen.getByText(/Atualizado às/)).toBeInTheDocument();
});

test("atualiza automaticamente a cada 5 segundos", async () => {
  vi.useFakeTimers();
  try {
    const fetch = mockPainel([]);
    renderizar(<PainelChamadas />);
    const contar = () => fetch.mock.calls.filter((c) => String(c[0]).includes("/painel-chamadas?")).length;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1_000); // deixa a primeira consulta resolver
    });
    expect(contar()).toBe(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5_000);
    });
    expect(contar()).toBe(2);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5_000);
    });
    expect(contar()).toBe(3);
  } finally {
    vi.useRealTimers();
  }
});

test("mostra estado vazio quando não há chamadas", async () => {
  mockPainel([]);
  renderizar(<PainelChamadas />);
  expect(await screen.findByText("Nenhuma chamada recente.")).toBeInTheDocument();
  expect(screen.queryByText("Últimas chamadas")).not.toBeInTheDocument();
});

test("erro da API mostra alerta e estado de conexão", async () => {
  mockFetch(
    (url) => (url.includes("/fila/unidades") ? { corpo: unidades } : undefined),
    (url) =>
      url.includes("/painel-chamadas?") ? { status: 500, corpo: { detail: "Falha no servidor." } } : undefined,
  );
  renderizar(<PainelChamadas />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Não foi possível carregar as chamadas");
  expect(screen.getByRole("status")).toHaveTextContent("Sem conexão");
});

test("alterna o alerta sonoro", async () => {
  mockPainel([]);
  renderizar(<PainelChamadas />);
  const botao = await screen.findByRole("button", { name: "Som: desligado" });
  await userEvent.click(botao);
  expect(screen.getByRole("button", { name: "Som: ligado" })).toHaveAttribute("aria-pressed", "true");
  await userEvent.click(screen.getByRole("button", { name: "Som: ligado" }));
  expect(screen.getByRole("button", { name: "Som: desligado" })).toHaveAttribute("aria-pressed", "false");
});

test("trocar a unidade refaz a consulta do painel com o filtro", async () => {
  const fetch = mockPainel([]);
  renderizar(<PainelChamadas />);
  await screen.findByText("Nenhuma chamada recente.");
  fireEvent.change(screen.getByLabelText("Unidade"), { target: { value: "2" } });
  expect(
    fetch.mock.calls.some((c) => String(c[0]).includes("/painel-chamadas?unidade_id=2")),
  ).toBe(true);
});

test("filtra por data na consulta do painel", async () => {
  const fetch = mockPainel([]);
  renderizar(<PainelChamadas />);
  await screen.findByText("Nenhuma chamada recente.");
  fireEvent.change(screen.getByLabelText("Data"), { target: { value: "2026-11-27" } });
  expect(
    fetch.mock.calls.some((c) => String(c[0]).includes("/painel-chamadas?unidade_id=1&data=2026-11-27")),
  ).toBe(true);
});

test("senha nula e sala indefinida são apresentadas sem quebrar", async () => {
  mockPainel([
    { senha: null, sala: null, chamado_em: "2026-11-28T13:05:00Z", status: "em_atendimento" },
  ]);
  renderizar(<PainelChamadas />);
  expect(await screen.findByText("—")).toBeInTheDocument();
  expect(screen.getByText("Sala a definir")).toBeInTheDocument();
});
