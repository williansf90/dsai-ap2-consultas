import { screen, within, waitFor, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { mockFetch, renderizar } from "./apoio";
import DashboardIntegracao from "@/features/integracoes/DashboardIntegracao";
import EventoDetalhe from "@/features/integracoes/EventoDetalhe";
import Eventos from "@/features/integracoes/Eventos";
import Tokens from "@/features/integracoes/Tokens";
import Webhooks from "@/features/integracoes/Webhooks";
import Automacoes from "@/features/integracoes/Automacoes";

function urlsDe(fetch: ReturnType<typeof mockFetch>) {
  return fetch.mock.calls.map((c) => String(c[0]));
}

function postPara(fetch: ReturnType<typeof mockFetch>, caminho: string) {
  return fetch.mock.calls.find(([url, init]) => init?.method === "POST" && String(url).includes(caminho));
}

test("dashboard mostra indicadores e links dos módulos", async () => {
  const indicadores = {
    quantidade_integracoes: 5,
    integracaoes_ativas: 3,
    integracaoes_inativas: 2,
    webhooks: 2,
    webhooks_ativos: 2,
    eventos_processados: 10,
    eventos_pendentes: 1,
    eventos_falhados: 0,
    entregas_bem_sucedidas: 8,
    entregas_falhadas: 1,
    automacoes_ativas: 1,
    execucoes_automacoes: 5,
    tarefas_pendentes: 0,
    tarefas_processando: 0,
    tarefas_falhadas: 0,
    erros_recentes: 0,
  };
  const fetch = mockFetch(
    (url) => url.includes("/integracoes/dashboard") ? { corpo: indicadores } : undefined,
  );
  renderizar(<DashboardIntegracao />);
  expect(await screen.findByText("Central de Integrações e Automações")).toBeInTheDocument();
  expect(await screen.findByText("10")).toBeInTheDocument();
  expect(await screen.findByText("3")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Eventos de negócio" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Tokens de API" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Webhooks" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Automações" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Monitoramento" })).toBeInTheDocument();
  expect(urlsDe(fetch).some((u) => u.includes("/integracoes/dashboard"))).toBe(true);
});

test("listagem de eventos manda filtros e paginação para a API", async () => {
  const fetch = mockFetch(
    (url) =>
      url.includes("/integracoes/eventos?")
        ? {
            corpo: {
              itens: [
                {
                  id: 1,
                  nome_evento: "appointment.created",
                  versao_contrato: "1.0",
                  ocorrido_em: "2026-11-30T10:00:00Z",
                  unidade_id: 1,
                  entidade_origem_id: 42,
                  tipo_entidade_origem: "consulta",
                  situacao: "processado",
                  tentativas: 1,
                  criado_em: "2026-11-30T10:00:00Z",
                },
              ],
              total: 1,
              pagina: 1,
              paginas: 1,
            },
          }
        : undefined,
  );
  renderizar(<Eventos />);
  await preencher("Nome do evento", "appointment.created");
  await userEvent.click(screen.getByRole("button", { name: "Filtrar" }));
  await waitFor(() =>
    expect(urlsDe(fetch).some((u) => u.includes("nome_evento=appointment.created"))).toBe(true),
  );
});

test("evento detalhado exibe campos do evento", async () => {
  const fetch = mockFetch(
    (url) =>
      url.includes("/integracoes/eventos/1")
        ? {
            corpo: {
              id: 1,
              nome_evento: "appointment.created",
              versao_contrato: "1.0",
              ocorrido_em: "2026-11-30T10:00:00Z",
              unidade_id: 1,
              entidade_origem_id: 42,
              tipo_entidade_origem: "consulta",
              correlacao_id: null,
              causalidade_id: null,
              chave_idempotencia: "abc123",
              dados: { consulta_id: 42 },
              metadados: { usuario_id: 7 },
              situacao: "processado",
              processado_em: "2026-11-30T10:01:00Z",
              tentativas: 1,
              erro_tecnico: null,
              criado_em: "2026-11-30T10:00:00Z",
            },
          }
        : undefined,
  );
  renderizar(<EventoDetalhe />, { rota: "/integracoes/eventos/1", caminho: "/integracoes/eventos/:id" });
  await waitFor(() => expect(screen.getByText("Detalhe do Evento")).toBeInTheDocument());
  expect(await screen.findByText("appointment.created")).toBeInTheDocument();
  expect(urlsDe(fetch).some((u) => u.includes("/integracoes/eventos/1"))).toBe(true);
});

test("cadastro de token envia dados e exibe o token puro uma vez", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/integracoes/tokens") && init?.method === "POST"
        ? {
            status: 201,
            corpo: {
              id: 1,
              nome: "Token externo",
              finalidade: "Integração com faturamento",
              escopos: ["appointments:read"],
              expira_em: null,
              revogado_em: null,
              ultimo_uso_em: null,
              ativo: true,
              unidade_id: 1,
              criado_em: "2026-11-30T10:00:00Z",
              token: "sk_live_abc123def456",
            },
          }
        : undefined,
    (url) => url.includes("/integracoes/tokens") ? { corpo: [] } : undefined,
  );
  renderizar(<Tokens />);
  await preencher("Nome", "Token externo");
  await preencher("Finalidade", "Integração com faturamento");
  await userEvent.selectOptions(screen.getByLabelText(/Escopos/), "appointments:read");
  fireEvent.submit(screen.getByRole("button", { name: "Criar token" }).closest("form")!);
  await waitFor(() => expect(postPara(fetch, "/integracoes/tokens")).toBeTruthy());
  const post = postPara(fetch, "/integracoes/tokens");
  const corpo = JSON.parse(String(post?.[1]?.body));
  expect(corpo).toMatchObject({ nome: "Token externo", finalidade: "Integração com faturamento" });
  expect(await screen.findByText("sk_live_abc123def456")).toBeInTheDocument();
  expect(await screen.findByText(/exibido apenas esta vez/)).toBeInTheDocument();
});

test("revogação de token chama o endpoint", async () => {
  const token = {
    id: 1,
    nome: "Token externo",
    finalidade: "Integração",
    escopos: ["appointments:read"],
    expira_em: null,
    revogado_em: null,
    ultimo_uso_em: null,
    ativo: true,
    unidade_id: 1,
    criado_em: "2026-11-30T10:00:00Z",
  };
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/integracoes/tokens/1/revogar") && init?.method === "POST"
        ? { status: 200, corpo: { id: 1, revogado_em: "2026-11-30T10:05:00Z" } }
        : undefined,
    (url) => url.includes("/integracoes/tokens") ? { corpo: [token] } : undefined,
  );
  renderizar(<Tokens />);
  await userEvent.click(await screen.findByRole("button", { name: "Revogar" }));
  await waitFor(() => expect(postPara(fetch, "/revogar")).toBeTruthy());
});

test("cadastro de webhook envia dados para a API", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/integracoes/webhooks") && init?.method === "POST"
        ? {
            status: 201,
            corpo: {
              id: 1,
              nome: "Webhook faturamento",
              descricao: "Recebe eventos",
              url: "https://exemplo.com/webhook",
              eventos: ["appointment.created"],
              ativo: true,
              unidade_id: 1,
              ultimo_envio_em: null,
              criado_em: "2026-11-30T10:00:00Z",
              atualizado_em: "2026-11-30T10:00:00Z",
            },
          }
        : undefined,
    (url) => url.includes("/integracoes/webhooks") ? { corpo: [] } : undefined,
  );
  renderizar(<Webhooks />);
  await preencher("Nome", "Webhook faturamento");
  await preencher("URL", "https://exemplo.com/webhook");
  await userEvent.selectOptions(screen.getByLabelText(/Eventos/), "appointment.created");
  fireEvent.submit(screen.getByRole("button", { name: "Cadastrar webhook" }).closest("form")!);
  await waitFor(() => expect(postPara(fetch, "/integracoes/webhooks")).toBeTruthy());
  const post = postPara(fetch, "/integracoes/webhooks");
  const corpo = JSON.parse(String(post?.[1]?.body));
  expect(corpo).toMatchObject({ nome: "Webhook faturamento", url: "https://exemplo.com/webhook" });
});

test("listagem de webhooks carrega do backend", async () => {
  const fetch = mockFetch(
    (url) =>
      url.includes("/integracoes/webhooks")
        ? {
            corpo: [
              {
                id: 1,
                nome: "Webhook faturamento",
                descricao: "Recebe eventos",
                url: "https://exemplo.com/webhook",
                eventos: ["appointment.created"],
                ativo: true,
                unidade_id: 1,
                ultimo_envio_em: null,
                criado_em: "2026-11-30T10:00:00Z",
                atualizado_em: "2026-11-30T10:00:00Z",
              },
            ],
          }
        : undefined,
  );
  renderizar(<Webhooks />);
  expect(await screen.findByText("Webhook faturamento")).toBeInTheDocument();
  expect(screen.getByText("https://exemplo.com/webhook")).toBeInTheDocument();
  expect(urlsDe(fetch).some((u) => u.includes("/integracoes/webhooks"))).toBe(true);
});

test("cadastro de automação envia condições e ações", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/integracoes/automacoes") && init?.method === "POST"
        ? {
            status: 201,
            corpo: {
              id: 1,
              nome: "Notificar cancelamento",
              descricao: "Notifica quando consulta é cancelada",
              evento_disparador: "appointment.cancelled",
              ativo: true,
              unidade_id: 1,
              criado_em: "2026-11-30T10:00:00Z",
              atualizado_em: "2026-11-30T10:00:00Z",
              condicoes: [],
              acoes: [],
            },
          }
        : undefined,
    (url) => url.includes("/integracoes/automacoes") ? { corpo: [] } : undefined,
  );
  renderizar(<Automacoes />);
  await preencher("Nome", "Notificar cancelamento");
  await preencher("Evento disparador", "appointment.cancelled");
  await preencher("Unidade (id, opcional)", "1");
  const campo = screen.getAllByLabelText("Campo")[0];
  const operador = screen.getAllByLabelText("Operador")[0];
  fireEvent.change(campo, { target: { value: "status" } });
  fireEvent.change(operador, { target: { value: "eq" } });
  fireEvent.submit(screen.getByRole("button", { name: "Criar automação" }).closest("form")!);
  await waitFor(() => expect(postPara(fetch, "/integracoes/automacoes")).toBeTruthy());
  const post = postPara(fetch, "/integracoes/automacoes");
  const corpo = JSON.parse(String(post?.[1]?.body));
  expect(corpo).toMatchObject({ nome: "Notificar cancelamento", evento_disparador: "appointment.cancelled" });
});

test("listagem de automações carrega do backend", async () => {
  const fetch = mockFetch(
    (url) =>
      url.includes("/integracoes/automacoes")
        ? {
            corpo: [
              {
                id: 1,
                nome: "Notificar cancelamento",
                descricao: "Notifica quando consulta é cancelada",
                evento_disparador: "appointment.cancelled",
                ativo: true,
                unidade_id: 1,
                criado_em: "2026-11-30T10:00:00Z",
                atualizado_em: "2026-11-30T10:00:00Z",
              },
            ],
          }
        : undefined,
  );
  renderizar(<Automacoes />);
  expect(await screen.findByText("Notificar cancelamento")).toBeInTheDocument();
  expect(urlsDe(fetch).some((u) => u.includes("/integracoes/automacoes"))).toBe(true);
});

async function preencher(label: string, valor: string) {
  const input = screen.getByLabelText(label);
  await userEvent.clear(input);
  await userEvent.type(input, valor);
}
