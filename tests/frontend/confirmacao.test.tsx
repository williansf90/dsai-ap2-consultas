import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import MinhasConsultas from "@/features/agendamento/MinhasConsultas";
import { mockFetch, renderizar } from "./apoio";

const TOKENS = { access_token: "a", refresh_token: "r" };
const USUARIO = { id: 2, nome: "Maria", email: "maria@teste.com", perfil: "paciente" };

const consulta = (extra = {}) => ({
  id: 1, inicio: "2026-10-12T12:00:00Z", fim: "2026-10-12T12:30:00Z", status: "marcada",
  forma_pagamento: "particular", preco_centavos: 25000, remarcacoes: 0,
  paciente: { id: 2, nome: "Maria" }, profissional: { id: 10, nome: "Dr. João Souza" },
  unidade: { id: 5, nome: "Unidade Centro", endereco: "Rua A, 1" },
  tipo_consulta: { id: 3, nome: "Consulta", duracao_min: 30 },
  confirmacao_em: null, pode_cancelar: true, pode_remarcar: true, ...extra,
});

function entrar() {
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
}

test("marcada sem confirmação mostra o botão e confirma com feedback", async () => {
  entrar();
  let confirmada = false;
  mockFetch(
    (url) => (url.endsWith("/auth/eu") ? { corpo: USUARIO } : undefined),
    (url) =>
      url.endsWith("/consultas/minhas")
        ? { corpo: { proximas: [consulta(confirmada ? { confirmacao_em: "2026-10-05T12:00:00Z" } : {})], passadas: [] } }
        : undefined,
    (url, init) =>
      url.endsWith("/consultas/1/confirmar") && init?.method === "POST"
        ? (confirmada = true) || { corpo: consulta({ confirmacao_em: "2026-10-05T12:00:00Z" }) }
        : undefined,
  );
  renderizar(<MinhasConsultas />);
  await userEvent.click(await screen.findByRole("button", { name: "Confirmar presença" }));
  expect(await screen.findByText(/Presença confirmada em/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Confirmar presença" })).not.toBeInTheDocument();
});

test("consulta já confirmada mostra a situação sem botão", async () => {
  entrar();
  mockFetch(
    (url) => (url.endsWith("/auth/eu") ? { corpo: USUARIO } : undefined),
    (url) =>
      url.endsWith("/consultas/minhas")
        ? { corpo: { proximas: [consulta({ confirmacao_em: "2026-10-05T12:00:00Z" })], passadas: [] } }
        : undefined,
  );
  renderizar(<MinhasConsultas />);
  expect(await screen.findByText(/Presença confirmada em/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Confirmar presença" })).not.toBeInTheDocument();
});

test("cancelada e realizada não mostram o botão de confirmação", async () => {
  entrar();
  mockFetch(
    (url) => (url.endsWith("/auth/eu") ? { corpo: USUARIO } : undefined),
    (url) =>
      url.endsWith("/consultas/minhas")
        ? {
            corpo: {
              proximas: [consulta({ id: 2, status: "cancelada_paciente", pode_cancelar: false, pode_remarcar: false })],
              passadas: [consulta({ id: 3, status: "realizada", pode_cancelar: false, pode_remarcar: false })],
            },
          }
        : undefined,
  );
  renderizar(<MinhasConsultas />);
  await screen.findByRole("tab", { name: "Próximas (1)" });
  expect(screen.queryByRole("button", { name: "Confirmar presença" })).not.toBeInTheDocument();
});

test("erro da API de confirmação aparece em alerta", async () => {
  entrar();
  mockFetch(
    (url) => (url.endsWith("/auth/eu") ? { corpo: USUARIO } : undefined),
    (url) => (url.endsWith("/consultas/minhas") ? { corpo: { proximas: [consulta()], passadas: [] } } : undefined),
    (url, init) =>
      url.endsWith("/consultas/1/confirmar") && init?.method === "POST"
        ? { status: 422, corpo: { detail: "Esta consulta foi cancelada." } }
        : undefined,
  );
  renderizar(<MinhasConsultas />);
  await userEvent.click(await screen.findByRole("button", { name: "Confirmar presença" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Esta consulta foi cancelada.");
});
