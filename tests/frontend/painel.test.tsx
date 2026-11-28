import { screen } from "@testing-library/react";
import MeuPainel from "@/features/painel/MeuPainel";
import type { Painel } from "@/features/painel/tipos";
import { mockFetch, renderizar } from "./apoio";

const painelExemplo: Painel = {
  nome: "Dr. João Souza",
  indicadores: {
    total: 6, realizadas: 2, canceladas: 2, faltas: 1,
    taxa_comparecimento: 66.7, nota_media: 4.5, total_avaliacoes: 2,
  },
  por_dia: [
    { data: "2026-10-22", realizadas: 0 },
    { data: "2026-10-23", realizadas: 1 },
  ],
  avaliacoes_recentes: [
    { id: 1, nota: 4, comentario: "Muito atencioso.", criado_em: "2026-11-07T13:00:00Z" },
  ],
};

function rotasPainel(painel: Painel = painelExemplo, erro?: number) {
  return [
    (url: string) =>
      url.includes("/painel-profissional")
        ? erro
          ? { status: erro, corpo: { detail: "Erro no servidor. Tente novamente em instantes." } }
          : { corpo: painel }
        : undefined,
  ];
}

test("mostra saudação, indicadores, gráfico, avaliações e atalhos", async () => {
  mockFetch(...rotasPainel());
  renderizar(<MeuPainel />);
  expect(await screen.findByText(/Olá, Dr\. João Souza/)).toBeInTheDocument();
  expect(screen.getByText("Total de consultas")).toBeInTheDocument();
  expect(screen.getByText("66,7%")).toBeInTheDocument(); // taxa de comparecimento
  expect(screen.getByText("4.5")).toBeInTheDocument(); // nota média
  expect(screen.getByRole("img", { name: "Evolução diária das consultas realizadas" })).toBeInTheDocument();
  expect(screen.getByText("Muito atencioso.")).toBeInTheDocument(); // avaliação anônima
  expect(screen.getByRole("link", { name: "Minha agenda" })).toHaveAttribute("href", "/profissional/agenda");
  expect(screen.getByRole("link", { name: "Disponibilidade" })).toHaveAttribute("href", "/profissional/disponibilidade");
});

test("sem consultas nem avaliações mostra estado vazio com zeros", async () => {
  mockFetch(
    ...rotasPainel({
      nome: "Dr. Sem Dados",
      indicadores: {
        total: 0, realizadas: 0, canceladas: 0, faltas: 0,
        taxa_comparecimento: null, nota_media: null, total_avaliacoes: 0,
      },
      por_dia: [{ data: "2026-10-22", realizadas: 0 }],
      avaliacoes_recentes: [],
    }),
  );
  renderizar(<MeuPainel />);
  expect(await screen.findByText("Nenhum atendimento nos últimos 30 dias.")).toBeInTheDocument();
  expect(screen.getAllByText("—")).toHaveLength(2); // taxa e nota média sem denominador
});

test("com consultas mas sem avaliações mantém gráfico e aviso de avaliações", async () => {
  mockFetch(
    ...rotasPainel({
      ...painelExemplo,
      indicadores: { ...painelExemplo.indicadores, nota_media: null, total_avaliacoes: 0 },
      avaliacoes_recentes: [],
    }),
  );
  renderizar(<MeuPainel />);
  expect(await screen.findByText("Você ainda não recebeu avaliações.")).toBeInTheDocument();
  expect(screen.getByRole("img", { name: "Evolução diária das consultas realizadas" })).toBeInTheDocument();
});

test("mostra erro quando a API falha", async () => {
  mockFetch(...rotasPainel(painelExemplo, 500));
  renderizar(<MeuPainel />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Erro no servidor");
});
