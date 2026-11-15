import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, useLocation } from "react-router-dom";
import MinhasConsultas from "@/features/agendamento/MinhasConsultas";
import MinhasAvaliacoes from "@/features/avaliacoes/MinhasAvaliacoes";
import PaginaProfissional from "@/features/clinicas/PaginaProfissional";
import CentralNotificacoes from "@/features/notificacoes/CentralNotificacoes";
import { mockFetch, renderizar } from "./apoio";

const consulta = (extra = {}) => ({
  id: 1, inicio: "2026-10-12T12:00:00Z", fim: "2026-10-12T12:30:00Z", status: "marcada", forma_pagamento: "particular",
  preco_centavos: 25000, remarcacoes: 0, paciente: { id: 2, nome: "Maria" }, profissional: { id: 10, nome: "Dr. João Souza" },
  unidade: { id: 5, nome: "Unidade Centro", endereco: "Rua A, 1" }, tipo_consulta: { id: 3, nome: "Consulta", duracao_min: 30 },
  pode_cancelar: true, pode_remarcar: true, avaliada: false, ...extra,
});

const realizada = (extra = {}) =>
  consulta({ id: 3, status: "realizada", pode_cancelar: false, pode_remarcar: false, ...extra });

function rotaMinhas(passadas: unknown[], proximas: unknown[] = [consulta()]) {
  return (url: string) =>
    url.endsWith("/consultas/minhas") ? { corpo: { proximas, passadas } } : undefined;
}

function MostraUrl() {
  const local = useLocation();
  return <p data-testid="url">{local.pathname + local.search}</p>;
}

// ---------- Minhas consultas ----------

test("consulta realizada mostra o botão de avaliação; agendada não", async () => {
  mockFetch(rotaMinhas([realizada()]));
  renderizar(<MinhasConsultas />);
  expect(await screen.findByRole("tab", { name: "Passadas (1)" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Avaliar atendimento" })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("tab", { name: "Passadas (1)" }));
  expect(screen.getByRole("button", { name: "Avaliar atendimento" })).toBeInTheDocument();
});

test("consulta já avaliada mostra o aviso e não oferece o botão", async () => {
  mockFetch(rotaMinhas([realizada({ avaliada: true })]));
  renderizar(<MinhasConsultas />);
  await userEvent.click(await screen.findByRole("tab", { name: "Passadas (1)" }));
  expect(screen.getByText("Avaliada")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Avaliar atendimento" })).not.toBeInTheDocument();
});

test("formulário exige nota antes de enviar", async () => {
  const fetch = mockFetch(
    rotaMinhas([realizada()]),
    (url: string, init?: RequestInit) =>
      url.endsWith("/consultas/3/avaliacao") && init?.method === "POST"
        ? { status: 201, corpo: { id: 1, nota: 4, comentario: null, criado_em: "2026-10-12T13:00:00Z" } }
        : undefined,
  );
  renderizar(<MinhasConsultas />);
  await userEvent.click(await screen.findByRole("tab", { name: "Passadas (1)" }));
  await userEvent.click(screen.getByRole("button", { name: "Avaliar atendimento" }));
  expect(screen.getByRole("radiogroup", { name: "Nota de 1 a 5 estrelas" })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Enviar avaliação" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Escolha uma nota de 1 a 5 estrelas.");
  expect(fetch.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
});

test("envio com estrelas e comentário confirma e oculta a opção", async () => {
  let avaliada = false;
  const fetch = mockFetch(
    (url: string) =>
      url.endsWith("/consultas/minhas")
        ? { corpo: { proximas: [], passadas: [realizada({ avaliada })] } }
        : undefined,
    (url: string, init?: RequestInit) => {
      if (!(url.endsWith("/consultas/3/avaliacao") && init?.method === "POST")) return undefined;
      avaliada = true;
      return { status: 201, corpo: { id: 1, nota: 4, comentario: "Ótimo.", criado_em: "2026-10-12T13:00:00Z" } };
    },
  );
  renderizar(<MinhasConsultas />);
  await userEvent.click(await screen.findByRole("tab", { name: "Passadas (1)" }));
  await userEvent.click(screen.getByRole("button", { name: "Avaliar atendimento" }));
  await userEvent.click(screen.getByRole("radio", { name: "4 estrelas" }));
  const comentario = screen.getByPlaceholderText("Conte como foi o atendimento…");
  expect(comentario).toHaveAttribute("maxlength", "1000");
  await userEvent.type(comentario, "Ótimo.");
  expect(screen.getByText("6/1000")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Enviar avaliação" }));
  expect(await screen.findByRole("status")).toHaveTextContent("Agradecemos sua avaliação!");
  const post = fetch.mock.calls.find(([, init]) => init?.method === "POST");
  expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({ nota: 4, comentario: "Ótimo." });
  await waitFor(() =>
    expect(screen.queryByRole("button", { name: "Avaliar atendimento" })).not.toBeInTheDocument(),
  );
  expect(screen.getByText("Avaliada")).toBeInTheDocument();
});

test("cancelar fecha o formulário sem enviar", async () => {
  const fetch = mockFetch(rotaMinhas([realizada()]));
  renderizar(<MinhasConsultas />);
  await userEvent.click(await screen.findByRole("tab", { name: "Passadas (1)" }));
  await userEvent.click(screen.getByRole("button", { name: "Avaliar atendimento" }));
  await userEvent.click(screen.getByRole("button", { name: "Cancelar" }));
  expect(screen.queryByRole("button", { name: "Enviar avaliação" })).not.toBeInTheDocument();
  expect(fetch.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
});

// ---------- perfil público ----------

const perfil = (extra = {}) => ({
  id: 10, nome: "Dr. João Souza", registro: "CRM 123/PA", foto_url: null, biografia: "Cardiologista.",
  especialidades: [{ id: 1, nome: "Cardiologia", tipos: [{ id: 3, nome: "Consulta", duracao_min: 30, preco_centavos: 25000 }] }],
  unidades: [{ id: 5, nome: "Unidade Centro", endereco: "Rua A", telefone: "91" }],
  nota_media: null, total_avaliacoes: 0, ...extra,
});

const paginaAvaliacoes = (extra = {}) => ({
  itens: [
    { id: 2, nota: 5, comentario: "Excelente atendimento.", criado_em: "2026-10-13T12:00:00Z", autor: "Paciente verificado" },
    { id: 1, nota: 4, comentario: null, criado_em: "2026-10-12T12:00:00Z", autor: "Paciente verificado" },
  ],
  total: 2, pagina: 1, paginas: 1, ...extra,
});

test("perfil público mostra nota média, total e comentários com autor genérico", async () => {
  mockFetch(
    (url) => (url.endsWith("/publico/profissionais/10") ? { corpo: perfil({ nota_media: 4.5, total_avaliacoes: 12 }) } : undefined),
    (url) => (url.includes("/avaliacoes?") ? { corpo: paginaAvaliacoes() } : undefined),
    (url) => (url.includes("/horarios-livres") ? { corpo: [] } : undefined),
  );
  renderizar(<PaginaProfissional />, { rota: "/profissionais/10", caminho: "/profissionais/:id" });
  expect(await screen.findByText("Nota média 4.5")).toBeInTheDocument();
  expect(screen.getByText("12 avaliações")).toBeInTheDocument();
  expect(screen.getByLabelText("Nota 4.5 de 5")).toBeInTheDocument();
  expect(screen.getByText("Excelente atendimento.")).toBeInTheDocument();
  expect(screen.getAllByText(/Paciente verificado/).length).toBeGreaterThanOrEqual(2);
  const cartao = screen.getByRole("heading", { name: "Avaliações" }).closest("article")!;
  expect(within(cartao).queryByText(/Maria|@|telefone/i)).not.toBeInTheDocument();
});

test("perfil público sem avaliações mostra a mensagem adequada", async () => {
  mockFetch(
    (url) => (url.endsWith("/publico/profissionais/10") ? { corpo: perfil() } : undefined),
    (url) => (url.includes("/avaliacoes?") ? { corpo: paginaAvaliacoes({ itens: [], total: 0, paginas: 1 }) } : undefined),
    (url) => (url.includes("/horarios-livres") ? { corpo: [] } : undefined),
  );
  renderizar(<PaginaProfissional />, { rota: "/profissionais/10", caminho: "/profissionais/:id" });
  expect(await screen.findByText("Este profissional ainda não possui avaliações.")).toBeInTheDocument();
  expect(screen.queryByLabelText(/Nota .* de 5/)).not.toBeInTheDocument();
});

// ---------- painel do profissional ----------

test("profissional vê nota média, total e as avaliações recebidas", async () => {
  mockFetch((url) =>
    url.includes("/avaliacoes/minhas")
      ? {
          corpo: {
            nota_media: 4.0,
            total_avaliacoes: 1,
            itens: [
              { id: 1, nota: 4, comentario: "Muito atencioso.", criado_em: "2026-10-12T13:00:00Z", consulta_inicio: "2026-10-12T12:00:00Z" },
            ],
            total: 1, pagina: 1, paginas: 1,
          },
        }
      : undefined,
  );
  renderizar(<MinhasAvaliacoes />);
  expect(await screen.findByText("Nota média 4.0")).toBeInTheDocument();
  expect(screen.getByText("1 avaliação")).toBeInTheDocument();
  expect(screen.getByText("Muito atencioso.")).toBeInTheDocument();
  expect(screen.getByLabelText("Nota 4.0 de 5")).toBeInTheDocument();
});

test("profissional sem avaliações vê o estado vazio", async () => {
  mockFetch((url) =>
    url.includes("/avaliacoes/minhas")
      ? { corpo: { nota_media: null, total_avaliacoes: 0, itens: [], total: 0, pagina: 1, paginas: 1 } }
      : undefined,
  );
  renderizar(<MinhasAvaliacoes />);
  expect(await screen.findByText("Você ainda não recebeu avaliações.")).toBeInTheDocument();
});

// ---------- notificação direciona para a consulta ----------

test("notificação de consulta leva à consulta correspondente", async () => {
  mockFetch((url: string) =>
    url.includes("/notificacoes?")
      ? {
          corpo: {
            itens: [
              { id: 9, tipo: "consulta_realizada", titulo: "Atendimento concluído", texto: "Avalie o atendimento.",
                consulta_id: 7, lida_em: null, criado_em: "2026-10-12T13:00:00Z" },
            ],
            total: 1, pagina: 1, paginas: 1, nao_lidas: 1,
          },
        }
      : undefined,
  );
  renderizar(<CentralNotificacoes />, {
    rota: "/notificacoes",
    caminho: "/notificacoes",
    extras: [<Route key="m" path="/minhas-consultas" element={<MostraUrl />} />],
  });
  await userEvent.click(await screen.findByRole("button", { name: /Atendimento concluído/ }));
  expect(await screen.findByTestId("url")).toHaveTextContent("/minhas-consultas?consulta=7");
});
