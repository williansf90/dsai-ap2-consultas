import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import FilaDoDia from "@/features/atendimento/FilaDoDia";
import { CartaoConsulta } from "@/features/agendamento/MinhasConsultas";
import type { Consulta } from "@/features/agendamento/tipos";
import Salas from "@/features/salas/Salas";
import { mockFetch, renderizar } from "./apoio";

const unidade = {
  id: 1, nome: "Unidade Centro", endereco: "Rua A", cep: "66000000", telefone: "91",
  abertura: "07:00:00", fechamento: "19:00:00", dias_funcionamento: [0, 1, 2, 3, 4, 5], ativa: true,
};
const sala1 = {
  id: 1, unidade_id: 1, unidade: { id: 1, nome: "Unidade Centro" }, nome: "Consultório 1",
  codigo: "C1", tipo: "consultorio", ativa: true,
};
const sala2 = {
  id: 2, unidade_id: 1, unidade: { id: 1, nome: "Unidade Centro" }, nome: "Procedimento A",
  codigo: "PA", tipo: "procedimento", ativa: true,
};
const pagina = (itens: unknown[]) => ({ itens, total: itens.length, pagina: 1, paginas: 1 });

function mockGestao(lista: unknown[] = [sala1, sala2]) {
  return mockFetch(
    (url) => (url.includes("/publico/filtros") ? { corpo: { unidades: [unidade] } } : undefined),
    (url) => (url.includes("/salas?") ? { corpo: pagina(lista) } : undefined),
  );
}

const ocupacaoItem = {
  consulta_id: 9,
  inicio: "2026-11-28T12:00:00Z",
  fim: "2026-11-28T12:30:00Z",
  status: "marcada",
  paciente: { id: 5, nome: "Maria Paciente" },
  profissional: { id: 2, nome: "Dr. João Souza" },
  tipo_consulta: { id: 3, nome: "Consulta" },
  sala: { id: 1, nome: "Consultório 1", codigo: "C1", tipo: "consultorio" },
};

test("cadastro de sala envia unidade, nome, código e tipo", async () => {
  const fetch = mockFetch(
    (url) => (url.includes("/publico/filtros") ? { corpo: { unidades: [unidade] } } : undefined),
    (url) => (url.includes("/salas?") ? { corpo: pagina([]) } : undefined),
    (url, init) =>
      url.endsWith("/salas") && init?.method === "POST"
        ? { status: 201, corpo: { ...sala1, nome: "Sala Nova" } }
        : undefined,
  );
  renderizar(<Salas gerencia />);
  await screen.findByRole("button", { name: "Cadastrar sala" });
  await screen.findAllByRole("option", { name: "Unidade Centro" });
  const form = document.querySelector("form") as HTMLFormElement;
  await userEvent.selectOptions(within(form).getByLabelText("Unidade"), "1");
  await userEvent.type(within(form).getByLabelText("Nome"), "Sala Nova");
  await userEvent.type(within(form).getByLabelText("Código"), "SN");
  await userEvent.selectOptions(within(form).getByLabelText("Tipo"), "procedimento");
  await userEvent.click(within(form).getByRole("button", { name: "Cadastrar sala" }));
  const chamada = fetch.mock.calls.find((c) => String(c[0]).endsWith("/salas") && c[1]?.method === "POST");
  expect(chamada).toBeDefined();
  expect(JSON.parse(String(chamada?.[1]?.body))).toEqual({
    unidade_id: 1, nome: "Sala Nova", codigo: "SN", tipo: "procedimento",
  });
});

test("edição de sala envia PATCH sem unidade_id", async () => {
  const fetch = mockFetch(
    (url) => (url.includes("/publico/filtros") ? { corpo: { unidades: [unidade] } } : undefined),
    (url) => (url.includes("/salas?") ? { corpo: pagina([sala1]) } : undefined),
    (url, init) =>
      url.endsWith("/salas/1") && init?.method === "PATCH" ? { status: 200, corpo: { ...sala1 } } : undefined,
  );
  renderizar(<Salas gerencia />);
  await userEvent.click(await screen.findByRole("button", { name: "Editar" }));
  expect(screen.getByRole("heading", { name: "Editar Consultório 1" })).toBeInTheDocument();
  const nome = screen.getAllByLabelText("Nome")[0];
  await userEvent.clear(nome);
  await userEvent.type(nome, "Consultório 5");
  await userEvent.click(screen.getByRole("button", { name: "Salvar alterações" }));
  const chamada = fetch.mock.calls.find((c) => String(c[0]).endsWith("/salas/1") && c[1]?.method === "PATCH");
  const corpo = JSON.parse(String(chamada?.[1]?.body));
  expect(corpo).toEqual({ nome: "Consultório 5", codigo: "C1", tipo: "consultorio" });
  expect("unidade_id" in corpo).toBe(false);
});

test("filtros de unidade, tipo e busca vão para a API", async () => {
  const fetch = mockGestao();
  renderizar(<Salas gerencia />);
  expect(await screen.findByText("Consultório 1")).toBeInTheDocument();
  await screen.findAllByRole("option", { name: "Unidade Centro" });
  await userEvent.selectOptions(screen.getAllByLabelText("Unidade")[2], "1");
  await userEvent.selectOptions(screen.getAllByLabelText("Tipo")[1], "procedimento");
  await userEvent.type(screen.getByPlaceholderText("Nome ou código"), "PA");
  const urls = fetch.mock.calls.map((c) => String(c[0]));
  expect(urls.some((u) => u.includes("/salas?") && u.includes("unidade_id=1")
    && u.includes("tipo=procedimento") && u.includes("q=PA"))).toBe(true);
});

test("ocupação diária mostra consultas agrupadas por sala", async () => {
  mockFetch(
    (url) => (url.includes("/publico/filtros") ? { corpo: { unidades: [unidade] } } : undefined),
    (url) => (url.includes("/salas?") ? { corpo: pagina([sala1]) } : undefined),
    (url) =>
      url.includes("/salas/ocupacao?unidade_id=1&data=") ? { corpo: [ocupacaoItem] } : undefined,
  );
  renderizar(<Salas gerencia />);
  await screen.findAllByRole("option", { name: "Unidade Centro" });
  await userEvent.selectOptions(screen.getAllByLabelText("Unidade")[1], "1");
  expect(await screen.findByText("Consultório 1 (C1)")).toBeInTheDocument();
  expect(screen.getByText("Maria Paciente")).toBeInTheDocument();
  expect(screen.getByText(/Dr. João Souza · Consulta/)).toBeInTheDocument();
});

test("estados vazio e de erro", async () => {
  mockFetch(
    (url) => (url.includes("/publico/filtros") ? { corpo: { unidades: [unidade] } } : undefined),
    (url) => (url.includes("/salas?") ? { corpo: pagina([]) } : undefined),
    (url) => (url.includes("/salas/ocupacao?") ? { corpo: [] } : undefined),
  );
  renderizar(<Salas gerencia />);
  expect(await screen.findByText("Nenhuma sala encontrada.")).toBeInTheDocument();
  await screen.findAllByRole("option", { name: "Unidade Centro" });
  await userEvent.selectOptions(screen.getAllByLabelText("Unidade")[1], "1");
  expect(await screen.findByText("Nenhuma consulta com sala neste dia.")).toBeInTheDocument();
});

test("erro da listagem mostra alerta", async () => {
  mockFetch(
    (url) => (url.includes("/publico/filtros") ? { corpo: { unidades: [unidade] } } : undefined),
    (url) => (url.includes("/salas?") ? { status: 500, corpo: { detail: "Falha no servidor." } } : undefined),
  );
  renderizar(<Salas gerencia />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Falha no servidor.");
});

test("recepção não vê controles de gestão e usa unidades vinculadas", async () => {
  const fetch = mockFetch(
    (url) => (url.includes("/fila/unidades") ? { corpo: [unidade] } : undefined),
    (url) => (url.includes("/salas?") ? { corpo: pagina([sala1]) } : undefined),
  );
  renderizar(<Salas gerencia={false} />);
  expect(await screen.findByText("Consultório 1")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Cadastrar sala" })).not.toBeInTheDocument();
  expect(screen.queryByText("Nova sala")).not.toBeInTheDocument();
  expect(fetch.mock.calls.some((c) => String(c[0]).includes("/fila/unidades"))).toBe(true);
});

const consultaBase: Consulta = {
  id: 7,
  inicio: "2026-11-28T12:00:00Z",
  fim: "2026-11-28T12:30:00Z",
  status: "marcada",
  forma_pagamento: "particular",
  preco_centavos: 25000,
  remarcacoes: 0,
  paciente: { id: 5, nome: "Maria Paciente" },
  profissional: { id: 2, nome: "Dr. João Souza" },
  unidade: { id: 1, nome: "Unidade Centro", endereco: "Rua A" },
  tipo_consulta: { id: 3, nome: "Consulta", duracao_min: 30 },
  sala: null,
  pagamento: null,
  carteirinha: null,
  confirmacao_em: null,
  pode_cancelar: false,
  pode_remarcar: false,
  avaliada: false,
};

test("detalhe da consulta mostra a sala e oculta quando não há", () => {
  renderizar(
    <CartaoConsulta consulta={{ ...consultaBase, sala: { id: 1, nome: "Consultório 1", codigo: "C1", tipo: "consultorio" } }} />,
  );
  expect(screen.getByText(/Sala Consultório 1/)).toBeInTheDocument();
});

test("detalhe da consulta sem sala não menciona sala", () => {
  renderizar(<CartaoConsulta consulta={consultaBase} />);
  expect(screen.queryByText(/Sala/)).not.toBeInTheDocument();
});

test("fila da recepção mostra a sala da consulta", async () => {
  mockFetch(
    (url) => (url.includes("/fila/unidades") ? { corpo: [unidade] } : undefined),
    (url) =>
      url.includes("/fila?")
        ? {
            corpo: [{
              ...consultaBase,
              sala: { id: 1, nome: "Consultório 1", codigo: "C1", tipo: "consultorio" },
              chegada_em: null,
              pode_check_in: true,
              pode_faltou: false,
            }],
          }
        : undefined,
  );
  renderizar(<FilaDoDia />);
  expect(await screen.findByText(/Sala Consultório 1/)).toBeInTheDocument();
});
