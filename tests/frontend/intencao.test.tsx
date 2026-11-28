import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "@/App";
import ConfirmarAgendamento from "@/features/agendamento/ConfirmarAgendamento";
import { mockFetch, renderizar } from "./apoio";

const PERFIL = {
  id: 10, nome: "Dr. João Souza", registro: "CRM 123/PA", foto_url: null, biografia: "Cardiologista.",
  especialidades: [
    { id: 1, nome: "Cardiologia", tipos: [{ id: 3, nome: "Consulta", duracao_min: 30, preco_centavos: 25000 }] },
  ],
  unidades: [{ id: 5, nome: "Unidade Centro", endereco: "Rua A", telefone: "91" }],
  nota_media: 4.5, total_avaliacoes: 12,
};

const TOKENS = { access_token: "a", refresh_token: "r" };
const USUARIO = { id: 2, nome: "Maria Silva", email: "maria@ex.com", perfil: "paciente" };

const CONSULTA_CRIADA = {
  id: 1, inicio: "2026-10-12T12:00:00Z", fim: "2026-10-12T12:30:00Z", status: "marcada", forma_pagamento: "particular",
  preco_centavos: 25000, remarcacoes: 0, paciente: { id: 2, nome: "Maria" }, profissional: { id: 10, nome: "Dr. João Souza" },
  unidade: { id: 5, nome: "Unidade Centro", endereco: "Rua A" }, tipo_consulta: { id: 3, nome: "Consulta", duracao_min: 30 },
  pode_cancelar: true, pode_remarcar: true, avaliada: false,
};

const ROTA_Z = "/agendar/confirmar?profissional=10&tipo=3&unidade=5&inicio=2026-10-12T12%3A00%3A00Z";
const ROTA_PLUS = "/agendar/confirmar?profissional=10&tipo=3&unidade=5&inicio=2026-10-12T12%3A00%3A00%2B01%3A00";

function rotasBase() {
  return [
    (url: string) => (url.endsWith("/publico/profissionais/10") ? { corpo: PERFIL } : undefined),
    (url: string) => (url.includes("/horarios-livres") ? { corpo: [] } : undefined),
    (url: string) => (url.endsWith("/auth/eu") ? { corpo: USUARIO } : undefined),
    (url, init) => (url.endsWith("/auth/login") && init?.method === "POST" ? { corpo: TOKENS } : undefined),
    (url, init) => (url.endsWith("/auth/cadastro") && init?.method === "POST" ? { corpo: USUARIO } : undefined),
    (url: string) =>
      url.includes("/notificacoes") ? { corpo: { itens: [], nao_lidas: 0, total: 0, pagina: 1, paginas: 1 } } : undefined,
    (url: string) => (url.endsWith("/publico/filtros") ? { corpo: { especialidades: [], unidades: [] } } : undefined),
    (url: string) =>
      url.includes("/publico/profissionais?") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined,
    (url, init) =>
      url.endsWith("/consultas") && init?.method === "POST" ? { status: 201, corpo: CONSULTA_CRIADA } : undefined,
  ];
}

function comSessao() {
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
}

async function preencherCadastro() {
  await screen.findByRole("heading", { name: "Criar conta de paciente" });
  await userEvent.type(screen.getByLabelText("Nome completo"), "Maria Silva");
  await userEvent.type(screen.getByLabelText("E-mail"), "maria@ex.com");
  await userEvent.type(screen.getByLabelText("CPF"), "529.982.247-25");
  await userEvent.type(screen.getByLabelText("Data de nascimento"), "1990-01-01");
  await userEvent.type(screen.getByLabelText("Telefone"), "91999990000");
  await userEvent.type(screen.getByLabelText("Senha"), "senha1234");
}

test("sem sessão, a confirmação direciona para o cadastro", async () => {
  mockFetch(...rotasBase());
  renderizar(<App />, { rota: ROTA_Z });
  expect(await screen.findByRole("heading", { name: "Criar conta de paciente" })).toBeInTheDocument();
});

test("cadastro concluído retorna à confirmação com a intenção intacta", async () => {
  mockFetch(...rotasBase());
  renderizar(<App />, { rota: ROTA_Z });
  await preencherCadastro();
  await userEvent.click(screen.getByRole("button", { name: "Criar conta" }));
  expect(await screen.findByRole("heading", { name: "Confirmar consulta" })).toBeInTheDocument();
  expect(await screen.findByText("Dr. João Souza")).toBeInTheDocument();
  expect(screen.getByText("12/10/2026, 09:00")).toBeInTheDocument();
});

test("link 'Já tenho conta' preserva a intenção e o login retorna à confirmação", async () => {
  mockFetch(...rotasBase());
  renderizar(<App />, { rota: ROTA_Z });
  await screen.findByRole("heading", { name: "Criar conta de paciente" });
  const paragrafo = screen.getByText("Já tenho conta?").closest("p")!;
  await userEvent.click(within(paragrafo).getByRole("link", { name: "Entrar" }));
  await userEvent.type(await screen.findByLabelText("E-mail"), "maria@ex.com");
  await userEvent.type(screen.getByLabelText("Senha"), "senha1234");
  await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
  expect(await screen.findByRole("heading", { name: "Confirmar consulta" })).toBeInTheDocument();
  expect(await screen.findByText("12/10/2026, 09:00")).toBeInTheDocument();
});

test("atualização da página mantém a intenção quando já há sessão", async () => {
  comSessao();
  mockFetch(...rotasBase());
  renderizar(<App />, { rota: ROTA_Z });
  expect(await screen.findByRole("heading", { name: "Confirmar consulta" })).toBeInTheDocument();
  expect(await screen.findByText("12/10/2026, 09:00")).toBeInTheDocument();
});

test("nenhum POST ao abrir; o POST só ocorre após o clique, com o ISO em Z preservado", async () => {
  comSessao();
  const fetch = mockFetch(...rotasBase());
  renderizar(<App />, { rota: ROTA_Z });
  await screen.findByRole("heading", { name: "Confirmar consulta" });
  expect(fetch.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
  await userEvent.click(screen.getByRole("button", { name: "Confirmar consulta" }));
  expect(await screen.findByRole("heading", { name: "Consulta marcada!" })).toBeInTheDocument();
  const post = fetch.mock.calls.find(([, init]) => init?.method === "POST" && String(init?.body).includes("profissional_id"));
  expect(JSON.parse(String(post?.[1]?.body))).toEqual({
    profissional_id: 10, tipo_consulta_id: 3, unidade_id: 5, inicio: "2026-10-12T12:00:00Z", forma_pagamento: "particular",
    detalhe_pagamento: "cartao", cartao_final: "",
  });
});

test("offset positivo é preservado corretamente no POST", async () => {
  comSessao();
  const fetch = mockFetch(...rotasBase());
  renderizar(<App />, { rota: ROTA_PLUS });
  await screen.findByRole("heading", { name: "Confirmar consulta" });
  await userEvent.click(screen.getByRole("button", { name: "Confirmar consulta" }));
  expect(await screen.findByRole("heading", { name: "Consulta marcada!" })).toBeInTheDocument();
  const post = fetch.mock.calls.find(([, init]) => init?.method === "POST" && String(init?.body).includes("profissional_id"));
  expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({ inicio: "2026-10-12T12:00:00+01:00" });
});

test("ids inválidos são rejeitados com mensagem clara e sem POST", async () => {
  const fetch = mockFetch(...rotasBase());
  renderizar(<ConfirmarAgendamento />, {
    rota: "/agendar/confirmar?profissional=abc&tipo=3&unidade=5&inicio=2026-10-12T12%3A00%3A00Z",
  });
  expect(await screen.findByRole("heading", { name: "Não foi possível continuar o agendamento" })).toBeInTheDocument();
  expect(screen.getByRole("alert")).toHaveTextContent("Dados inválidos na seleção");
  expect(screen.getByRole("link", { name: "Voltar à busca" })).toHaveAttribute("href", "/busca");
  expect(fetch.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
});

test("falta de parâmetro obrigatório é tratada", async () => {
  mockFetch(...rotasBase());
  renderizar(<ConfirmarAgendamento />, { rota: "/agendar/confirmar?profissional=10&tipo=3&unidade=5" });
  expect(await screen.findByRole("alert")).toHaveTextContent("Faltam dados do horário (inicio)");
});

test("profissional inexistente é rejeitado", async () => {
  mockFetch((url) =>
    url.endsWith("/publico/profissionais/10") ? { status: 404, corpo: { detail: "Profissional não encontrado." } } : undefined,
  );
  renderizar(<ConfirmarAgendamento />, { rota: ROTA_Z });
  expect(await screen.findByRole("heading", { name: "Não foi possível carregar o profissional" })).toBeInTheDocument();
  expect(screen.getByRole("alert")).toHaveTextContent("Profissional não encontrado.");
  expect(screen.getByRole("link", { name: "Voltar à busca" })).toHaveAttribute("href", "/busca");
});

test("tipo incompatível é rejeitado", async () => {
  mockFetch((url) => (url.endsWith("/publico/profissionais/10") ? { corpo: PERFIL } : undefined));
  renderizar(<ConfirmarAgendamento />, {
    rota: "/agendar/confirmar?profissional=10&tipo=99&unidade=5&inicio=2026-10-12T12%3A00%3A00Z",
  });
  expect(await screen.findByRole("heading", { name: "Seleção indisponível" })).toBeInTheDocument();
  expect(screen.getByRole("alert")).toHaveTextContent("Este tipo de consulta não é atendido por este profissional.");
});

test("unidade incompatível é rejeitada", async () => {
  mockFetch((url) => (url.endsWith("/publico/profissionais/10") ? { corpo: PERFIL } : undefined));
  renderizar(<ConfirmarAgendamento />, {
    rota: "/agendar/confirmar?profissional=10&tipo=3&unidade=99&inicio=2026-10-12T12%3A00%3A00Z",
  });
  expect(await screen.findByRole("heading", { name: "Seleção indisponível" })).toBeInTheDocument();
  expect(screen.getByRole("alert")).toHaveTextContent("Este profissional não atende nesta unidade.");
});

test("409 apresenta mensagem própria e permite escolher e confirmar outro horário", async () => {
  let tentativas = 0;
  const fetch = mockFetch(
    (url) => (url.endsWith("/publico/profissionais/10") ? { corpo: PERFIL } : undefined),
    (url) =>
      url.includes("/horarios-livres")
        ? {
            corpo: [
              { inicio: "2026-10-12T12:00:00Z", fim: "2026-10-12T12:30:00Z", unidade_id: 5 },
              { inicio: "2026-10-12T12:30:00Z", fim: "2026-10-12T13:00:00Z", unidade_id: 5 },
            ],
          }
        : undefined,
    (url, init) => {
      if (!(url.endsWith("/consultas") && init?.method === "POST")) return undefined;
      tentativas += 1;
      return tentativas === 1
        ? { status: 409, corpo: { detail: "Horário não está mais disponível." } }
        : { status: 201, corpo: CONSULTA_CRIADA };
    },
  );
  renderizar(<ConfirmarAgendamento />, { rota: ROTA_Z });
  await userEvent.click(await screen.findByRole("button", { name: "Confirmar consulta" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Este horário acabou de ser ocupado. Escolha outro horário disponível.",
  );
  await userEvent.click(await screen.findByRole("button", { name: /09:30/ }));
  expect(await screen.findByText(/Novo horário: 12\/10\/2026, 09:30/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Confirmar consulta" }));
  expect(await screen.findByRole("heading", { name: "Consulta marcada!" })).toBeInTheDocument();
  const posts = fetch.mock.calls.filter(([, init]) => init?.method === "POST" && String(init?.body).includes("profissional_id"));
  expect(JSON.parse(String(posts[1]?.[1]?.body))).toMatchObject({ unidade_id: 5, inicio: "2026-10-12T12:30:00Z" });
});

test("login normal sem intenção continua funcionando", async () => {
  mockFetch(...rotasBase());
  renderizar(<App />, { rota: "/login" });
  await userEvent.type(await screen.findByLabelText("E-mail"), "maria@ex.com");
  await userEvent.type(screen.getByLabelText("Senha"), "senha1234");
  await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
  expect(
    await screen.findByRole("heading", { level: 1, name: "Sua saúde merece cuidado e praticidade." }),
  ).toBeInTheDocument();
});

test("cadastro normal sem intenção continua funcionando", async () => {
  mockFetch(...rotasBase());
  renderizar(<App />, { rota: "/cadastro" });
  await preencherCadastro();
  await userEvent.click(screen.getByRole("button", { name: "Criar conta" }));
  expect(
    await screen.findByRole("heading", { level: 1, name: "Sua saúde merece cuidado e praticidade." }),
  ).toBeInTheDocument();
});

test("demais rotas protegidas continuam redirecionando para o login", async () => {
  mockFetch(...rotasBase());
  for (const rota of ["/minhas-consultas", "/profissional/agenda", "/recepcao/fila"]) {
    const { unmount } = renderizar(<App />, { rota });
    expect(await screen.findByRole("heading", { name: "Entrar" })).toBeInTheDocument();
    unmount();
  }
});
