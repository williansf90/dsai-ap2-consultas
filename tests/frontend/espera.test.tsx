import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, useLocation } from "react-router-dom";
import MinhasInscricoes from "@/features/espera/MinhasInscricoes";
import Oportunidades from "@/features/espera/Oportunidades";
import PainelEspera from "@/features/espera/PainelEspera";
import CentralNotificacoes from "@/features/notificacoes/CentralNotificacoes";
import Layout from "@/shared/Layout";
import { mockFetch, renderizar } from "./apoio";

const OPCOES = {
  especialidades: [
    { id: 1, nome: "Cardiologia", tipos: [{ id: 3, nome: "Consulta" }] },
    { id: 2, nome: "Pediatria", tipos: [{ id: 4, nome: "Consulta" }] },
  ],
  unidades: [{ id: 5, nome: "Unidade Centro" }],
};

const inscricao = (extra = {}) => ({
  id: 1,
  especialidade: { id: 1, nome: "Cardiologia" },
  tipo_consulta: null,
  profissional: null,
  unidade: null,
  data_inicio: "2026-10-12",
  data_fim: "2026-10-18",
  periodo: "manha",
  status: "ativa",
  criado_em: "2026-10-12T12:00:00Z",
  ...extra,
});

const oferta = (extra = {}) => ({
  id: 7,
  status: "pendente",
  inicio: "2026-10-14T12:00:00Z",
  fim: "2026-10-14T12:30:00Z",
  expira_em: new Date(Date.now() + 2 * 3600 * 1000 + 60 * 1000).toISOString(),
  respondida_em: null,
  criado_em: "2026-10-13T12:00:00Z",
  profissional: { id: 10, nome: "Dr. João Souza" },
  unidade: { id: 5, nome: "Unidade Centro" },
  tipo_consulta: { id: 3, nome: "Consulta" },
  especialidade: { id: 1, nome: "Cardiologia" },
  inscricao_id: 1,
  ...extra,
});

const pagina = (itens: unknown[], extra = {}) => ({ itens, total: itens.length, pagina: 1, paginas: 1, ...extra });

function MostraUrl() {
  const local = useLocation();
  return <p data-testid="url">{local.pathname + local.search}</p>;
}

const TOKENS = { access_token: "access-1", refresh_token: "refresh-1" };
function entrar(usuario = { id: 2, nome: "Maria", email: "maria@teste.com", perfil: "paciente" }) {
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
  mockFetch((url: string) => (url.endsWith("/auth/eu") ? { corpo: usuario } : undefined));
}

// ---------- formulário e inscrições ----------

function rotasMinhasInscricoes(lista: unknown[] = []) {
  return [
    (url: string) => (url.endsWith("/espera/opcoes") ? { corpo: OPCOES } : undefined),
    (url: string, init?: RequestInit) =>
      url.endsWith("/espera/inscricoes") && init?.method !== "POST" ? { corpo: lista } : undefined,
  ];
}

test("formulário valida especialidade e datas antes de enviar", async () => {
  const fetch = mockFetch(...rotasMinhasInscricoes());
  renderizar(<MinhasInscricoes />);
  await userEvent.click(await screen.findByRole("button", { name: "Entrar na lista de espera" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Escolha uma especialidade.");
  await userEvent.selectOptions(screen.getByLabelText("Especialidade"), "1");
  await userEvent.click(screen.getByRole("button", { name: "Entrar na lista de espera" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Informe a data inicial e a data final.");
  await userEvent.type(screen.getByLabelText("Data inicial"), "2026-10-18");
  await userEvent.type(screen.getByLabelText("Data final"), "2026-10-12");
  await userEvent.click(screen.getByRole("button", { name: "Entrar na lista de espera" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("data inicial deve ser igual ou anterior");
  expect(fetch.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
});

test("inscrição válida é enviada com os critérios escolhidos", async () => {
  const fetch = mockFetch(
    ...rotasMinhasInscricoes(),
    (url: string, init?: RequestInit) =>
      url.endsWith("/espera/inscricoes") && init?.method === "POST"
        ? { status: 201, corpo: inscricao() }
        : undefined,
  );
  renderizar(<MinhasInscricoes />);
  await screen.findByRole("option", { name: "Pediatria" });
  await userEvent.selectOptions(screen.getByLabelText("Especialidade"), "2");
  await userEvent.selectOptions(screen.getByLabelText("Tipo de consulta"), "4");
  await userEvent.selectOptions(screen.getByLabelText("Unidade"), "5");
  await userEvent.type(screen.getByLabelText("Data inicial"), "2026-10-12");
  await userEvent.type(screen.getByLabelText("Data final"), "2026-10-18");
  await userEvent.selectOptions(screen.getByLabelText("Período"), "tarde");
  await userEvent.click(screen.getByRole("button", { name: "Entrar na lista de espera" }));
  await waitFor(() =>
    expect(fetch.mock.calls.some(([, init]) => init?.method === "POST")).toBe(true),
  );
  const post = fetch.mock.calls.find(([, init]) => init?.method === "POST");
  expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({
    especialidade_id: 2,
    tipo_consulta_id: 4,
    unidade_id: 5,
    periodo: "tarde",
  });
  expect(screen.getByText(/Limite de 5 inscrições ativas/)).toBeInTheDocument();
});

test("limite de inscrições mostra o erro do backend", async () => {
  mockFetch(
    ...rotasMinhasInscricoes(),
    (url: string, init?: RequestInit) =>
      url.endsWith("/espera/inscricoes") && init?.method === "POST"
        ? { status: 422, corpo: { detail: "Limite de 5 inscrições ativas atingido." } }
        : undefined,
  );
  renderizar(<MinhasInscricoes />);
  await screen.findByRole("option", { name: "Pediatria" });
  await userEvent.selectOptions(screen.getByLabelText("Especialidade"), "1");
  await userEvent.type(screen.getByLabelText("Data inicial"), "2026-10-12");
  await userEvent.type(screen.getByLabelText("Data final"), "2026-10-18");
  await userEvent.click(screen.getByRole("button", { name: "Entrar na lista de espera" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Limite de 5 inscrições ativas atingido.");
});

test("lista de inscrições mostra critérios, estado e permite cancelar", async () => {
  const fetch = mockFetch(
    ...rotasMinhasInscricoes([
      inscricao({ tipo_consulta: { id: 3, nome: "Consulta" }, profissional: { id: 10, nome: "Dr. João Souza" } }),
      inscricao({ id: 2, status: "cancelada" }),
    ]),
    (url: string, init?: RequestInit) =>
      url.endsWith("/espera/inscricoes/1/cancelar") && init?.method === "POST" ? { status: 204 } : undefined,
  );
  renderizar(<MinhasInscricoes />);
  expect(await screen.findByText(/Dr\. João Souza/)).toBeInTheDocument();
  expect(screen.getByText("Ativa")).toBeInTheDocument();
  expect(screen.getByText("Cancelada")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Cancelar inscrição" }));
  const dialogo = await screen.findByRole("dialog", { name: "Cancelar inscrição" });
  await userEvent.click(within(dialogo).getByRole("button", { name: "Confirmar cancelamento" }));
  expect(fetch.mock.calls.some(([u, init]) => String(u).endsWith("/1/cancelar") && init?.method === "POST")).toBe(true);
});

test("lista de inscrições vazia e erro são tratados", async () => {
  mockFetch(
    (url: string) => (url.endsWith("/espera/opcoes") ? { corpo: OPCOES } : undefined),
    (url: string) =>
      url.endsWith("/espera/inscricoes")
        ? { status: 500, corpo: { detail: "Erro no servidor. Tente novamente em instantes." } }
        : undefined,
  );
  renderizar(<MinhasInscricoes />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Erro no servidor");
  mockFetch(...rotasMinhasInscricoes());
  renderizar(<MinhasInscricoes />);
  expect(await screen.findByText("Você ainda não tem inscrições na lista de espera.")).toBeInTheDocument();
});

// ---------- oportunidades ----------

function rotasOfertas(itens: unknown[], extra = {}) {
  return (url: string) =>
    url.includes("/espera/ofertas?") ? { corpo: pagina(itens, extra) } : undefined;
}

test("oportunidade pendente mostra contagem regressiva e aceita", async () => {
  const fetch = mockFetch(
    rotasOfertas([oferta()]),
    (url: string, init?: RequestInit) =>
      url.includes("/espera/ofertas/7/aceitar") && init?.method === "POST"
        ? { status: 201, corpo: { id: 99 } }
        : undefined,
  );
  renderizar(<Oportunidades />);
  expect(await screen.findByText("Dr. João Souza")).toBeInTheDocument();
  expect(screen.getByText(/expira em 2h/)).toBeInTheDocument();
  expect(screen.getByText("O horário não fica reservado enquanto você decide.")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Aceitar oportunidade" }));
  expect(await screen.findByRole("status")).toHaveTextContent("Consulta marcada!");
  expect(screen.getByRole("link", { name: "Minhas consultas" })).toHaveAttribute("href", "/minhas-consultas");
  expect(fetch.mock.calls.some(([u, init]) => String(u).includes("/7/aceitar") && init?.method === "POST")).toBe(true);
});

test("recusar oportunidade chama o endpoint", async () => {
  const fetch = mockFetch(
    rotasOfertas([oferta()]),
    (url: string, init?: RequestInit) =>
      url.includes("/espera/ofertas/7/recusar") && init?.method === "POST" ? { status: 204 } : undefined,
  );
  renderizar(<Oportunidades />);
  await userEvent.click(await screen.findByRole("button", { name: "Recusar" }));
  await waitFor(() =>
    expect(fetch.mock.calls.some(([u, init]) => String(u).includes("/7/recusar") && init?.method === "POST")).toBe(true),
  );
});

test("oferta com prazo vencido mostra aviso sem botões de ação", async () => {
  mockFetch(
    rotasOfertas([
      oferta({ expira_em: "2026-10-01T12:00:00Z" }),
      oferta({ id: 8, status: "expirada", respondida_em: "2026-10-13T13:00:00Z" }),
    ]),
  );
  renderizar(<Oportunidades />);
  expect(await screen.findByText("Prazo encerrado.")).toBeInTheDocument();
  expect(screen.getByText("Expirada")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Aceitar oportunidade" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Recusar" })).not.toBeInTheDocument();
});

test("notificação de oportunidade navega para a oferta correspondente", async () => {
  mockFetch((url: string) =>
    url.includes("/notificacoes?")
      ? {
          corpo: {
            itens: [
              { id: 9, tipo: "oportunidade_vaga", titulo: "Oportunidade na lista de espera", texto: "Aceite até...",
                consulta_id: 1, oferta_id: 7, lida_em: null, criado_em: "2026-10-13T12:00:00Z" },
            ],
            total: 1, pagina: 1, paginas: 1, nao_lidas: 1,
          },
        }
      : undefined,
  );
  renderizar(<CentralNotificacoes />, {
    rota: "/notificacoes",
    caminho: "/notificacoes",
    extras: [<Route key="m" path="/espera/ofertas" element={<MostraUrl />} />],
  });
  await userEvent.click(await screen.findByRole("button", { name: /Oportunidade na lista de espera/ }));
  expect(await screen.findByTestId("url")).toHaveTextContent("/espera/ofertas?oferta=7");
});

test("oportunidades vazias mostram mensagem", async () => {
  mockFetch(rotasOfertas([]));
  renderizar(<Oportunidades />);
  expect(await screen.findByText("Você não tem oportunidades na lista de espera.")).toBeInTheDocument();
});

// ---------- painel da recepção ----------

const INSCRICAO_PAINEL = { ...inscricao(), paciente: { id: 2, nome: "Maria Paciente" } };

function rotasPainel(listaInscricoes = [INSCRICAO_PAINEL], listaOfertas = [oferta()]) {
  return [
    (url: string) => (url.endsWith("/fila/unidades") ? { corpo: [{ id: 5, nome: "Unidade Centro" }] } : undefined),
    (url: string) => (url.endsWith("/clinicas/especialidades") ? { corpo: { itens: [{ id: 1, nome: "Cardiologia" }] } } : undefined),
    (url: string) => (url.endsWith("/clinicas/profissionais") ? { corpo: { itens: [{ id: 10, nome: "Dr. João Souza" }] } } : undefined),
    (url: string) =>
      url.includes("status_inscricao=ativa")
        ? { corpo: pagina([], { total: 2 }) }
        : url.includes("status_oferta=pendente")
          ? { corpo: pagina([], { total: 1 }) }
          : undefined,
    (url: string) => (url.includes("/inscricoes?") ? { corpo: pagina(listaInscricoes) } : undefined),
    (url: string) => (url.includes("/ofertas?") ? { corpo: pagina(listaOfertas) } : undefined),
  ];
}

test("painel mostra contagens, inscrições da unidade e alterna para ofertas", async () => {
  mockFetch(...rotasPainel());
  renderizar(<PainelEspera />);
  expect(await screen.findByRole("tab", { name: "Inscrições (2 ativas)" })).toBeInTheDocument();
  expect(screen.getByRole("tab", { name: "Ofertas (1 pendentes)" })).toBeInTheDocument();
  expect(screen.getByText("Maria Paciente")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("tab", { name: "Ofertas (1 pendentes)" }));
  expect(await screen.findByText(/expira em/)).toBeInTheDocument();
  expect(screen.getByText("Pendente", { selector: "span" })).toBeInTheDocument();
});

test("painel pagina as listas", async () => {
  const fetch = mockFetch(
    (url: string) => (url.endsWith("/fila/unidades") ? { corpo: [{ id: 5, nome: "Unidade Centro" }] } : undefined),
    (url: string) => (url.endsWith("/clinicas/especialidades") ? { corpo: { itens: [{ id: 1, nome: "Cardiologia" }] } } : undefined),
    (url: string) => (url.endsWith("/clinicas/profissionais") ? { corpo: { itens: [{ id: 10, nome: "Dr. João Souza" }] } } : undefined),
    (url: string) =>
      url.includes("status_inscricao=ativa") || url.includes("status_oferta=pendente")
        ? { corpo: pagina([], { total: 1 }) }
        : undefined,
    (url: string) => (url.includes("/inscricoes?") ? { corpo: pagina([]) } : undefined),
    (url: string) => {
      if (!url.includes("/ofertas?")) return undefined;
      return url.includes("pagina=2")
        ? { corpo: pagina([{ ...oferta(), id: 99 }], { pagina: 2, paginas: 2, total: 11 }) }
        : { corpo: pagina([oferta()], { paginas: 2, total: 11 }) };
    },
  );
  renderizar(<PainelEspera />);
  await userEvent.click(await screen.findByRole("tab", { name: /Ofertas/ }));
  await userEvent.click(await screen.findByRole("button", { name: "Próxima" }));
  await waitFor(() =>
    expect(fetch.mock.calls.some(([u]) => String(u).includes("pagina=2"))).toBe(true),
  );
});

// ---------- menus por perfil ----------

test("menu do paciente tem lista de espera e oportunidades", async () => {
  entrar();
  mockFetch(
    (url: string) => (url.endsWith("/auth/eu") ? { corpo: { id: 2, nome: "Maria", email: "m@t.com", perfil: "paciente" } } : undefined),
    (url: string) =>
      url.includes("/notificacoes") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1, nao_lidas: 0 } } : undefined,
  );
  renderizar(<Layout />);
  expect(await screen.findByRole("link", { name: "Lista de espera" })).toHaveAttribute("href", "/espera/inscricoes");
  expect(screen.getByRole("link", { name: "Minhas oportunidades" })).toHaveAttribute("href", "/espera/ofertas");
});

test("menu da recepção tem o painel da lista de espera", async () => {
  entrar({ id: 3, nome: "Rita", email: "r@t.com", perfil: "recepcao" });
  mockFetch((url: string) =>
    url.endsWith("/auth/eu") ? { corpo: { id: 3, nome: "Rita", email: "r@t.com", perfil: "recepcao" } } : undefined,
  );
  renderizar(<Layout />);
  expect(await screen.findByRole("link", { name: "Lista de espera" })).toHaveAttribute("href", "/recepcao/espera");
});
