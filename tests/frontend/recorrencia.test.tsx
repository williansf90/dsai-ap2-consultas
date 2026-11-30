import { screen, within, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import Recorrencia from "@/features/recorrencia/Recorrencia";
import SerieDetalhe from "@/features/recorrencia/SerieDetalhe";
import { mockFetch, renderizar } from "./apoio";

const unidade = { id: 1, nome: "Unidade Centro" };
const unidade2 = { id: 2, nome: "Unidade Bairro" };

const serie1 = {
  id: 1,
  paciente_id: 5,
  paciente_nome: "Maria Paciente",
  profissional_id: 2,
  profissional_nome: "Dr. João Souza",
  unidade_id: 1,
  unidade_nome: "Unidade Centro",
  tipo_consulta_id: 3,
  tipo_consulta_nome: "Consulta",
  data_inicial: "2026-10-12",
  data_final: null,
  quantidade_sessoes: 3,
  periodicidade: "semanal",
  ativa: true,
  criado_em: "2026-10-05T08:00:00Z",
  total_ocorrencias: 3,
};

const serie2 = {
  id: 2,
  paciente_id: 5,
  paciente_nome: "Maria Paciente",
  profissional_id: 2,
  profissional_nome: "Dr. João Souza",
  unidade_id: 2,
  unidade_nome: "Unidade Bairro",
  tipo_consulta_id: 3,
  tipo_consulta_nome: "Consulta",
  data_inicial: "2026-10-13",
  data_final: "2026-10-27",
  quantidade_sessoes: null,
  periodicidade: "diaria",
  ativa: true,
  criado_em: "2026-10-05T08:00:00Z",
  total_ocorrencias: 2,
};

const pagina = (itens: unknown[]) => ({ itens, total: itens.length, pagina: 1, paginas: 1 });

const serieDetalhe = {
  id: 1,
  paciente_id: 5,
  paciente_nome: "Maria Paciente",
  profissional_id: 2,
  profissional_nome: "Dr. João Souza",
  unidade_id: 1,
  unidade_nome: "Unidade Centro",
  tipo_consulta_id: 3,
  tipo_consulta_nome: "Consulta",
  sala: null,
  data_inicial: "2026-10-12",
  data_final: null,
  quantidade_sessoes: 3,
  periodicidade: "semanal",
  dias_semana: [0],
  horario: "09:00",
  duracao_min: 30,
  observacao: null,
  ativa: true,
  criado_por_id: 7,
  criado_em: "2026-10-05T08:00:00Z",
  atualizado_em: "2026-10-05T08:00:00Z",
  ocorrencias: [
    {
      id: 101,
      inicio: "2026-10-12T12:00:00Z",
      fim: "2026-10-12T12:30:00Z",
      status: "marcada",
      numero_sessao: 1,
      sala: null,
    },
    {
      id: 102,
      inicio: "2026-10-19T12:00:00Z",
      fim: "2026-10-19T12:30:00Z",
      status: "marcada",
      numero_sessao: 2,
      sala: null,
    },
    {
      id: 103,
      inicio: "2026-10-26T12:00:00Z",
      fim: "2026-10-26T12:30:00Z",
      status: "marcada",
      numero_sessao: 3,
      sala: null,
    },
  ],
};

function mockBase() {
  return mockFetch(
    (url) => (url.includes("/fila/unidades") ? { corpo: [unidade, unidade2] } : undefined),
    (url) =>
      url.includes("/api/recorrencia/series") && !url.includes("/cancelar") && !url.includes("/encerrar")
        ? { corpo: pagina([serie1, serie2]) }
        : undefined,
  );
}

test("formulário exibe campos de periodicidade e encerramento", async () => {
  mockBase();
  renderizar(<Recorrencia />);
  await screen.findAllByText("Periodicidade");
  await screen.findByText("Condição de encerramento");
  expect(screen.getAllByText("Quantidade de sessões").length).toBeGreaterThanOrEqual(1);
  expect(screen.getAllByText("Data final").length).toBeGreaterThanOrEqual(1);
  expect(screen.getAllByText("Semanal").length).toBeGreaterThanOrEqual(1);
  expect(screen.getAllByText("Diária").length).toBeGreaterThanOrEqual(1);
  expect(screen.getAllByText("Quinzenal").length).toBeGreaterThanOrEqual(1);
  expect(screen.getAllByText("Mensal").length).toBeGreaterThanOrEqual(1);
});

test("prévia de ocorrências é exibida antes da confirmação", async () => {
  mockBase();
  renderizar(<Recorrencia />);
  await screen.findByLabelText("Data inicial");
  await userEvent.type(screen.getByLabelText("Data inicial"), "2026-10-12");
  await screen.findByText(/Prévia de ocorrências/);
  expect(screen.getByText("Sessão 1: 2026-10-12")).toBeInTheDocument();
});

test("conflitos são exibidos com datas e motivos", async () => {
  const fetch = mockFetch(
    (url) => (url.includes("/fila/unidades") ? { corpo: [unidade] } : undefined),
    (url, init) =>
      url.includes("/api/recorrencia/series") && init?.method === "POST"
        ? {
            status: 409,
            corpo: {
              detail: "Não foi possível criar a série: existem conflitos em algumas ocorrências.",
              ocorrencias_conflitantes: [
                { numero_sessao: 1, data: "2026-10-12", horario: "09:00", motivo: "Profissional já tem consulta neste horário." },
                { numero_sessao: 2, data: "2026-10-19", horario: "09:00", motivo: "Sala já está ocupada neste horário." },
              ],
              total_ocorrencias: 3,
              total_conflitos: 2,
            },
          }
        : undefined,
  );
  renderizar(<Recorrencia />);
  await screen.findByLabelText("Data inicial");
  await userEvent.type(screen.getByLabelText("Data inicial"), "2026-10-12");
  fireEvent.submit(document.querySelector("form")!);
  await screen.findAllByText(/Não foi possível criar a série/);
  expect(screen.getByText("Sessão 1 (2026-10-12 às 09:00): Profissional já tem consulta neste horário.")).toBeInTheDocument();
  expect(screen.getByText("Sessão 2 (2026-10-19 às 09:00): Sala já está ocupada neste horário.")).toBeInTheDocument();
  const chamada = fetch.mock.calls.find((c) => String(c[0]).endsWith("/api/recorrencia/series") && c[1]?.method === "POST");
  expect(chamada).toBeDefined();
  const corpo = JSON.parse(String(chamada?.[1]?.body));
  expect(corpo.data_inicial).toBe("2026-10-12");
  expect(corpo.periodicidade).toBe("semanal");
});

test("criação de série chama o endpoint correto com payload completo", async () => {
  const fetch = mockFetch(
    (url) => (url.includes("/fila/unidades") ? { corpo: [unidade] } : undefined),
    (url, init) =>
      url.includes("/api/recorrencia/series") && init?.method === "POST"
        ? { status: 201, corpo: serieDetalhe }
        : undefined,
  );
  renderizar(<Recorrencia />);
  await screen.findByLabelText("Data inicial");
  await userEvent.type(screen.getByLabelText("Data inicial"), "2026-10-12");
  await userEvent.type(screen.getAllByLabelText("Quantidade de sessões")[1], "3");
  fireEvent.submit(document.querySelector("form")!);
  // mutate é assíncrono: aguarda o microtask para a chamada de fetch ser registrada
  await new Promise((resolve) => setTimeout(resolve, 0));
  const chamada = fetch.mock.calls.find((c) => String(c[0]).endsWith("/api/recorrencia/series") && c[1]?.method === "POST");
  expect(chamada).toBeDefined();
  const corpo = JSON.parse(String(chamada?.[1]?.body));
  expect(corpo.data_inicial).toBe("2026-10-12");
  expect(corpo.periodicidade).toBe("semanal");
  expect(corpo.quantidade_sessoes).toBe(3);
});

test("listagem exibe séries com filtros de unidade e situação", async () => {
  const fetch = mockBase();
  renderizar(<Recorrencia />);
  await screen.findAllByText("Maria Paciente");
  expect(screen.getAllByText("Dr. João Souza").length).toBeGreaterThanOrEqual(1);
  expect(screen.getAllByText("Unidade Centro").length).toBeGreaterThanOrEqual(1);
  expect(screen.getAllByText("Unidade Bairro").length).toBeGreaterThanOrEqual(1);
  expect(screen.getAllByText("Semanal").length).toBeGreaterThanOrEqual(1);
  expect(screen.getAllByText("Diária").length).toBeGreaterThanOrEqual(1);

  await screen.findAllByRole("option", { name: "Unidade Centro" });
  await userEvent.selectOptions(screen.getAllByLabelText("Unidade")[1], "1");
  await new Promise((resolve) => setTimeout(resolve, 0));
  await screen.findAllByText("Maria Paciente");
  const urls = fetch.mock.calls.map((c) => String(c[0]));
  expect(urls.some((u) => u.includes("/api/recorrencia/series?") && u.includes("unidade_id=1"))).toBe(true);
});

test("estados de erro e carregamento são exibidos", async () => {
  const fetch = mockFetch(
    (url) => (url.includes("/fila/unidades") ? { corpo: [unidade] } : undefined),
    (url) =>
      url.includes("/api/recorrencia/series")
        ? { status: 500, corpo: { detail: "Falha no servidor." } }
        : undefined,
  );
  renderizar(<Recorrencia />);
  await screen.findAllByRole("alert");
  expect(screen.getAllByRole("alert").some((a) => a.textContent?.includes("Falha no servidor."))).toBe(true);
});

test("cancelar série chama o endpoint correto", async () => {
  const fetch = mockBase();
  renderizar(<Recorrencia />);
  await screen.findAllByText("Maria Paciente");
  await userEvent.click(screen.getAllByRole("button", { name: "Cancelar série" })[0]);
  const chamada = fetch.mock.calls.find((c) =>
    String(c[0]).endsWith("/api/recorrencia/series/1/cancelar") && c[1]?.method === "POST",
  );
  expect(chamada).toBeDefined();
});

test("encerrar série chama o endpoint correto", async () => {
  const fetch = mockBase();
  renderizar(<Recorrencia />);
  await screen.findAllByText("Maria Paciente");
  await userEvent.click(screen.getAllByRole("button", { name: "Encerrar" })[0]);
  const chamada = fetch.mock.calls.find((c) =>
    String(c[0]).endsWith("/api/recorrencia/series/1/encerrar") && c[1]?.method === "POST",
  );
  expect(chamada).toBeDefined();
});

test("detalhe da série exibe ocorrências e permite editar/cancelar individualmente", async () => {
  const fetch = mockFetch(
    (url) => (url.includes("/api/recorrencia/series/1") ? { corpo: serieDetalhe } : undefined),
    (url, init) =>
      url.includes("/api/recorrencia/ocorrencias/101") && init?.method === "PATCH"
        ? { status: 200, corpo: { id: 101, status: "marcada" } }
        : undefined,
    (url, init) =>
      url.includes("/api/recorrencia/ocorrencias/101/cancelar") && init?.method === "POST"
        ? { status: 200, corpo: { id: 101, status: "cancelada_clinica" } }
        : undefined,
  );
  renderizar(<SerieDetalhe />, { rota: "/recorrencia/series/1", caminho: "/recorrencia/series/:serieId" });
  await screen.findByText(/Maria Paciente/);
  expect(screen.getByText(/Dr\. João Souza/)).toBeInTheDocument();
  const tabela = screen.getByRole("table");
  expect(within(tabela).getByText("1")).toBeInTheDocument();
  expect(within(tabela).getByText("2")).toBeInTheDocument();
  expect(within(tabela).getByText("3")).toBeInTheDocument();

  await userEvent.click(screen.getAllByRole("button", { name: "Editar" })[0]);
  await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
  const chamada = fetch.mock.calls.find((c) =>
    String(c[0]).includes("/api/recorrencia/ocorrencias/101") && c[1]?.method === "PATCH",
  );
  expect(chamada).toBeDefined();

  await userEvent.click(screen.getAllByRole("button", { name: "Cancelar" })[0]);
  const chamadaCancelar = fetch.mock.calls.find((c) =>
    String(c[0]).includes("/api/recorrencia/ocorrencias/101/cancelar") && c[1]?.method === "POST",
  );
  expect(chamadaCancelar).toBeDefined();
});
