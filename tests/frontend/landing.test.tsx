import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router-dom";
import App from "@/App";
import Landing from "@/features/landing/Landing";
import PublicoLayout from "@/features/landing/PublicoLayout";
import Layout from "@/shared/Layout";
import { mockFetch, renderizar } from "./apoio";

const FILTROS = {
  especialidades: [
    { id: 1, nome: "Cardiologia" },
    { id: 2, nome: "Pediatria" },
  ],
  unidades: [{ id: 5, nome: "Unidade Centro" }],
};

const PROFISSIONAIS = {
  itens: [
    {
      id: 10, nome: "Dr. João Souza", foto_url: null, especialidades: ["Cardiologia"], unidades: ["Unidade Centro"],
      nota_media: 4.5, total_avaliacoes: 12, preco_centavos: 25000, tipo_consulta_id: 3,
      proximo_horario: null, aviso: "sem horários nos próximos 30 dias",
    },
    {
      id: 11, nome: "Dra. Maria Lima", foto_url: null, especialidades: ["Pediatria"], unidades: ["Unidade Centro"],
      nota_media: null, total_avaliacoes: 0, preco_centavos: 20000, tipo_consulta_id: 4,
      proximo_horario: null, aviso: "sem horários nos próximos 30 dias",
    },
  ],
  total: 2, pagina: 1, paginas: 1,
};

function rotasLanding() {
  return [
    (url: string) => (url.endsWith("/publico/filtros") ? { corpo: FILTROS } : undefined),
    (url: string) => (url.includes("/publico/profissionais?") ? { corpo: PROFISSIONAIS } : undefined),
  ];
}

const PERFIL_JOAO = {
  id: 10, nome: "Dr. João Souza", registro: "CRM 123/PA", foto_url: null, biografia: "Cardiologista.",
  especialidades: [
    {
      id: 1, nome: "Cardiologia", tipos: [
        { id: 3, nome: "Consulta", duracao_min: 30, preco_centavos: 25000 },
        { id: 6, nome: "Retorno", duracao_min: 30, preco_centavos: 18000 },
      ],
    },
  ],
  unidades: [
    { id: 5, nome: "Unidade Centro", endereco: "Rua A", telefone: "91" },
    { id: 7, nome: "Unidade Norte", endereco: "Rua B", telefone: "91" },
  ],
  nota_media: 4.5, total_avaliacoes: 12,
};

const PERFIL_MARIA = {
  id: 11, nome: "Dra. Maria Lima", registro: "CRM 456/PA", foto_url: null, biografia: "Pediatra.",
  especialidades: [
    { id: 2, nome: "Pediatria", tipos: [{ id: 4, nome: "Consulta", duracao_min: 30, preco_centavos: 20000 }] },
  ],
  unidades: [{ id: 7, nome: "Unidade Norte", endereco: "Rua B", telefone: "91" }],
  nota_media: null, total_avaliacoes: 0,
};

// 08:00 e 23:30 (SP) do dia 07/10 na unidade 5; 08:00 (SP) do dia 08/10 na unidade 7
const HORARIOS_DOIS_DIAS = [
  { inicio: "2026-10-07T11:00:00Z", fim: "2026-10-07T11:30:00Z", unidade_id: 5 },
  { inicio: "2026-10-08T02:30:00Z", fim: "2026-10-08T03:00:00Z", unidade_id: 5 },
  { inicio: "2026-10-08T11:00:00Z", fim: "2026-10-08T11:30:00Z", unidade_id: 7 },
];

function rotasHorarios(horarios: unknown[]) {
  return [
    ...rotasLanding(),
    (url: string) => (url.endsWith("/publico/profissionais/10") ? { corpo: PERFIL_JOAO } : undefined),
    (url: string) => (url.endsWith("/publico/profissionais/11") ? { corpo: PERFIL_MARIA } : undefined),
    (url: string) => (url.includes("/horarios-livres") ? { corpo: horarios } : undefined),
  ];
}

function rotasExtrasComConfirmar() {
  return [...rotasExtras, <Route key="confirmar" path="/agendar/confirmar" element={<MostraUrl />} />];
}

function renderizarComHorarios(horarios: unknown[]) {
  mockFetch(...rotasHorarios(horarios));
  return renderizar(
    <Routes>
      <Route element={<PublicoLayout />}>
        <Route path="/" element={<Landing />} />
      </Route>
    </Routes>,
    { rota: "/", extras: rotasExtrasComConfirmar() },
  );
}

async function escolherProfissional(id: string) {
  await screen.findByRole("option", { name: /Dr\./ }); // aguarda a lista carregar
  await userEvent.selectOptions(screen.getByLabelText("Profissional"), id);
}

function MostraUrl() {
  const local = useLocation();
  return <p data-testid="url">{local.pathname + local.search}</p>;
}

const rotasExtras = [
  <Route key="login" path="/login" element={<p>Página de login</p>} />,
  <Route key="cadastro" path="/cadastro" element={<p>Página de cadastro</p>} />,
  <Route key="busca" path="/busca" element={<MostraUrl />} />,
];

function renderizarPublica() {
  mockFetch(...rotasLanding());
  return renderizar(
    <Routes>
      <Route element={<PublicoLayout />}>
        <Route path="/" element={<Landing />} />
      </Route>
    </Routes>,
    { rota: "/", extras: rotasExtras },
  );
}

const TITULO_HERO = "Sua saúde merece cuidado e praticidade.";
const SUBTITULO_HERO = "Encontre profissionais, consulte horários disponíveis e agende sua próxima consulta.";

test("landing renderiza sem autenticação com hero, seções, header e rodapé", () => {
  renderizarPublica();
  expect(screen.getByRole("heading", { level: 1, name: TITULO_HERO })).toBeInTheDocument();
  expect(screen.getByText(SUBTITULO_HERO)).toBeInTheDocument();
  for (const titulo of ["Especialidades", "Profissionais", "Horários disponíveis", "Como funciona", "Lista de espera"]) {
    expect(screen.getByRole("heading", { name: titulo })).toBeInTheDocument();
  }
  expect(screen.getByRole("banner")).toBeInTheDocument();
  expect(screen.getByRole("contentinfo")).toBeInTheDocument();
});

test("links do header apontam para as seções e para entrar/criar conta", () => {
  renderizarPublica();
  const banner = within(screen.getByRole("banner"));
  expect(banner.getByRole("link", { name: "Início" })).toHaveAttribute("href", "#inicio");
  expect(banner.getByRole("link", { name: "Especialidades" })).toHaveAttribute("href", "#especialidades");
  expect(banner.getByRole("link", { name: "Profissionais" })).toHaveAttribute("href", "#profissionais");
  expect(banner.getByRole("link", { name: "Como funciona" })).toHaveAttribute("href", "#como-funciona");
  expect(banner.getByRole("link", { name: "Entrar" })).toHaveAttribute("href", "/login");
  expect(banner.getByRole("link", { name: "Criar conta" })).toHaveAttribute("href", "/cadastro");
});

test("link Entrar navega para o login", async () => {
  renderizarPublica();
  await userEvent.click(within(screen.getByRole("banner")).getByRole("link", { name: "Entrar" }));
  expect(await screen.findByText("Página de login")).toBeInTheDocument();
});

test("link Criar conta navega para o cadastro", async () => {
  renderizarPublica();
  await userEvent.click(within(screen.getByRole("banner")).getByRole("link", { name: "Criar conta" }));
  expect(await screen.findByText("Página de cadastro")).toBeInTheDocument();
});

test("menu mobile abre, reflete aria-expanded e fecha ao selecionar", async () => {
  renderizarPublica();
  const botao = screen.getByRole("button", { name: "Abrir menu" });
  expect(botao).toHaveAttribute("aria-expanded", "false");
  await userEvent.click(botao);
  expect(botao).toHaveAttribute("aria-expanded", "true");
  const painel = screen.getByRole("navigation", { name: "Menu móvel" });
  await userEvent.click(within(painel).getByRole("link", { name: "Profissionais" }));
  expect(screen.queryByRole("navigation", { name: "Menu móvel" })).not.toBeInTheDocument();
  expect(botao).toHaveAttribute("aria-expanded", "false");
});

test("rodapé apresenta marca, links de navegação, acesso e nota de privacidade", () => {
  renderizarPublica();
  const rodape = within(screen.getByRole("contentinfo"));
  expect(rodape.getByText("MarcaConsulta")).toBeInTheDocument();
  expect(rodape.getByRole("link", { name: "Início" })).toHaveAttribute("href", "#inicio");
  expect(rodape.getByRole("link", { name: "Especialidades" })).toHaveAttribute("href", "#especialidades");
  expect(rodape.getByRole("link", { name: "Profissionais" })).toHaveAttribute("href", "#profissionais");
  expect(rodape.getByRole("link", { name: "Como funciona" })).toHaveAttribute("href", "#como-funciona");
  expect(rodape.getByRole("link", { name: "Entrar" })).toHaveAttribute("href", "/login");
  expect(rodape.getByRole("link", { name: "Criar conta" })).toHaveAttribute("href", "/cadastro");
  expect(rodape.getByText(/LGPD/)).toBeInTheDocument();
});

test("hero integra a busca real e navega para /busca com os filtros", async () => {
  renderizarPublica();
  await screen.findByRole("option", { name: "Pediatria" });
  await userEvent.selectOptions(screen.getByLabelText("Especialidade"), "2");
  await userEvent.click(screen.getByRole("button", { name: "Buscar" }));
  expect(await screen.findByTestId("url")).toHaveTextContent("/busca?especialidade_id=2");
});

test("especialidades reais aparecem com ícones e aplicam o filtro ao clicar", async () => {
  renderizarPublica();
  const cardiologia = await screen.findByRole("link", { name: "Cardiologia" });
  expect(cardiologia).toHaveAttribute("href", "/busca?especialidade_id=1");
  expect(cardiologia.querySelector("svg")).toBeInTheDocument();
  await userEvent.click(cardiologia);
  expect(await screen.findByTestId("url")).toHaveTextContent("/busca?especialidade_id=1");
});

test("cards de profissionais mostram dados reais e linkam para o perfil", async () => {
  renderizarPublica();
  const joao = await screen.findByRole("heading", { name: "Dr. João Souza" });
  const card = within(joao.closest("article")!);
  expect(card.getByText("Cardiologia")).toBeInTheDocument();
  expect(card.getByText("Unidade Centro")).toBeInTheDocument();
  expect(card.getByText(/Nota 4\.5/)).toBeInTheDocument();
  expect(card.getByText("(12 avaliações)")).toBeInTheDocument();
  expect(card.getByRole("link", { name: "Ver perfil" })).toHaveAttribute("href", "/profissionais/10");
  expect(card.getByText("JS")).toBeInTheDocument(); // fallback de foto com as iniciais
  expect(screen.getByRole("link", { name: "Ver todos os profissionais" })).toHaveAttribute("href", "/busca");
});

test("profissional sem avaliações não exibe estrelas artificiais", async () => {
  renderizarPublica();
  const maria = await screen.findByRole("heading", { name: "Dra. Maria Lima" });
  const card = within(maria.closest("article")!);
  expect(card.getByText("Ainda sem avaliações")).toBeInTheDocument();
  expect(card.queryByRole("img", { name: /Nota/ })).not.toBeInTheDocument();
  expect(screen.getAllByRole("img", { name: /Nota/ })).toHaveLength(1);
});

test("estado vazio e erro dos profissionais aparecem com orientação", async () => {
  mockFetch(
    (url: string) => (url.endsWith("/publico/filtros") ? { corpo: FILTROS } : undefined),
    (url: string) =>
      url.includes("/publico/profissionais?") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined,
  );
  renderizar(
    <Routes>
      <Route element={<PublicoLayout />}>
        <Route path="/" element={<Landing />} />
      </Route>
    </Routes>,
    { rota: "/", extras: rotasExtras },
  );
  expect(await screen.findByText("Nenhum profissional encontrado no momento.")).toBeInTheDocument();

  mockFetch(
    (url: string) => (url.endsWith("/publico/filtros") ? { corpo: FILTROS } : undefined),
    (url: string) =>
      url.includes("/publico/profissionais?")
        ? { status: 500, corpo: { detail: "Erro no servidor. Tente novamente em instantes." } }
        : undefined,
  );
  renderizar(
    <Routes>
      <Route element={<PublicoLayout />}>
        <Route path="/" element={<Landing />} />
      </Route>
    </Routes>,
    { rota: "/", extras: rotasExtras },
  );
  const alerta = await screen.findByRole("alert");
  expect(alerta).toHaveTextContent("Erro no servidor");
  expect(within(alerta).getByRole("button", { name: "Tentar novamente" })).toBeInTheDocument();
});

test("seções usam apenas dados reais da API — sem conteúdo fictício", async () => {
  renderizarPublica();
  await screen.findByRole("heading", { name: "Dr. João Souza" });
  expect(screen.queryByText(/aparecerão aqui/)).not.toBeInTheDocument();
  expect(screen.getByText("Escolha um profissional para ver os horários livres.")).toBeInTheDocument();
  expect(screen.queryByText(/Dr\. Fulano/)).not.toBeInTheDocument();
});

// ---------- seção de horários disponíveis ----------

test("seção de horários lista profissionais reais e carrega tipos e unidades compatíveis", async () => {
  renderizarComHorarios(HORARIOS_DOIS_DIAS);
  await escolherProfissional("10");
  await screen.findByRole("button", { name: /08:00/ });
  expect(screen.getByRole("option", { name: "Dr. João Souza — Cardiologia" })).toBeInTheDocument();
  expect(screen.getByRole("option", { name: "Dra. Maria Lima — Pediatria" })).toBeInTheDocument();
  const tipo = screen.getByLabelText("Tipo de consulta");
  expect(tipo).toHaveValue("3");
  expect(within(tipo).getByRole("option", { name: /Cardiologia — Consulta/ })).toBeInTheDocument();
  expect(within(tipo).getByRole("option", { name: /Cardiologia — Retorno/ })).toBeInTheDocument();
  expect(within(tipo).queryByRole("option", { name: /Pediatria/ })).not.toBeInTheDocument();
  const unidade = screen.getByLabelText("Unidade de atendimento");
  expect(unidade).toHaveValue("5");
  expect(within(unidade).getByRole("option", { name: "Unidade Centro" })).toBeInTheDocument();
  expect(within(unidade).getByRole("option", { name: "Unidade Norte" })).toBeInTheDocument();
});

test("tipos e unidades incompatíveis não aparecem para outro profissional", async () => {
  renderizarComHorarios(HORARIOS_DOIS_DIAS);
  await escolherProfissional("10");
  await screen.findByRole("button", { name: /08:00/ });
  await escolherProfissional("11");
  const tipo = screen.getByLabelText("Tipo de consulta");
  expect(tipo).toHaveValue("4");
  expect(within(tipo).queryByRole("option", { name: /Cardiologia/ })).not.toBeInTheDocument();
  const unidade = screen.getByLabelText("Unidade de atendimento");
  expect(unidade).toHaveValue("7");
  expect(within(unidade).queryByRole("option", { name: "Unidade Centro" })).not.toBeInTheDocument();
});

test("alterar o profissional limpa horário e CTA", async () => {
  renderizarComHorarios(HORARIOS_DOIS_DIAS);
  await escolherProfissional("10");
  await userEvent.click(await screen.findByRole("button", { name: /08:00/ }));
  expect(screen.getByRole("button", { name: "Agendar consulta" })).toBeInTheDocument();
  await escolherProfissional("11");
  expect(screen.queryByRole("button", { name: "Agendar consulta" })).not.toBeInTheDocument();
});

test("horários livres vêm da API e são agrupados por dia em São Paulo", async () => {
  const fetch = mockFetch(...rotasHorarios(HORARIOS_DOIS_DIAS));
  renderizar(
    <Routes>
      <Route element={<PublicoLayout />}>
        <Route path="/" element={<Landing />} />
      </Route>
    </Routes>,
    { rota: "/", extras: rotasExtrasComConfirmar() },
  );
  await escolherProfissional("10");
  const dia = await screen.findByRole("region", { name: /07\/10/ });
  expect(within(dia).getByRole("button", { name: /08:00/ })).toBeInTheDocument();
  expect(within(dia).getByRole("button", { name: /23:30/ })).toBeInTheDocument(); // 02:30Z vira 23:30 do dia 07 em SP
  const chamada = fetch.mock.calls.map((c) => String(c[0])).find((u) => u.includes("/horarios-livres"));
  expect(chamada).toContain("tipo_consulta_id=3");
});

test("horário selecionado ganha estado visual e o CTA navega com os quatro parâmetros", async () => {
  renderizarComHorarios(HORARIOS_DOIS_DIAS);
  await escolherProfissional("10");
  const chip = await screen.findByRole("button", { name: /08:00/ });
  await userEvent.click(chip);
  expect(chip).toHaveAttribute("aria-pressed", "true");
  await userEvent.click(screen.getByRole("button", { name: "Agendar consulta" }));
  expect(await screen.findByTestId("url")).toHaveTextContent(
    "/agendar/confirmar?profissional=10&tipo=3&unidade=5&inicio=2026-10-07T11%3A00%3A00Z",
  );
});

test("URLSearchParams preserva o ISO 8601 completo, inclusive o + de offsets positivos", async () => {
  renderizarComHorarios([{ inicio: "2026-10-07T11:00:00+01:00", fim: "2026-10-07T11:30:00+01:00", unidade_id: 5 }]);
  await escolherProfissional("10");
  await userEvent.click(await screen.findByRole("button", { name: /07:00/ }));
  await userEvent.click(screen.getByRole("button", { name: "Agendar consulta" }));
  expect(await screen.findByTestId("url")).toHaveTextContent(
    "/agendar/confirmar?profissional=10&tipo=3&unidade=5&inicio=2026-10-07T11%3A00%3A00%2B01%3A00",
  );
});

test("alterar o tipo de consulta refaz a consulta de horários", async () => {
  const fetch = mockFetch(...rotasHorarios(HORARIOS_DOIS_DIAS));
  renderizar(
    <Routes>
      <Route element={<PublicoLayout />}>
        <Route path="/" element={<Landing />} />
      </Route>
    </Routes>,
    { rota: "/", extras: rotasExtrasComConfirmar() },
  );
  await escolherProfissional("10");
  await screen.findByRole("button", { name: /08:00/ });
  await userEvent.selectOptions(screen.getByLabelText("Tipo de consulta"), "6");
  await screen.findByRole("button", { name: /08:00/ });
  const chamadas = fetch.mock.calls.map((c) => String(c[0])).filter((u) => u.includes("/horarios-livres"));
  expect(chamadas.at(-1)).toContain("tipo_consulta_id=6");
});

test("selecionar a unidade filtra os horários daquela unidade", async () => {
  renderizarComHorarios(HORARIOS_DOIS_DIAS);
  await escolherProfissional("10");
  await screen.findByRole("button", { name: /08:00/ });
  expect(screen.queryByRole("button", { name: /Unidade Norte/ })).not.toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText("Unidade de atendimento"), "7");
  const chipNorte = await screen.findByRole("button", { name: /Unidade Norte/ });
  expect(chipNorte).toHaveTextContent("08:00");
  expect(screen.queryByRole("button", { name: /23:30/ })).not.toBeInTheDocument();
});

test("erro na disponibilidade mostra tentar novamente", async () => {
  mockFetch(
    ...rotasLanding(),
    (url: string) => (url.endsWith("/publico/profissionais/10") ? { corpo: PERFIL_JOAO } : undefined),
    (url: string) =>
      url.includes("/horarios-livres")
        ? { status: 500, corpo: { detail: "Erro no servidor. Tente novamente em instantes." } }
        : undefined,
  );
  renderizar(
    <Routes>
      <Route element={<PublicoLayout />}>
        <Route path="/" element={<Landing />} />
      </Route>
    </Routes>,
    { rota: "/", extras: rotasExtrasComConfirmar() },
  );
  await escolherProfissional("10");
  const alerta = await screen.findByRole("alert");
  expect(alerta).toHaveTextContent("Erro no servidor");
  expect(within(alerta).getByRole("button", { name: "Tentar novamente" })).toBeInTheDocument();
});

test("ausência de horários mostra estado vazio e não gera CTA", async () => {
  renderizarComHorarios([]);
  await escolherProfissional("10");
  expect(
    await screen.findByText("Sem horários livres para os filtros escolhidos nos próximos 30 dias."),
  ).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Agendar consulta" })).not.toBeInTheDocument();
});

test("selecionar um horário não cria consulta automaticamente", async () => {
  const fetch = mockFetch(...rotasHorarios(HORARIOS_DOIS_DIAS));
  renderizar(
    <Routes>
      <Route element={<PublicoLayout />}>
        <Route path="/" element={<Landing />} />
      </Route>
    </Routes>,
    { rota: "/", extras: rotasExtrasComConfirmar() },
  );
  await escolherProfissional("10");
  await userEvent.click(await screen.findByRole("button", { name: /08:00/ }));
  expect(fetch.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
});

test("layout autenticado preserva menus, identificação e sair", async () => {
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify({ access_token: "a", refresh_token: "r" }));
  mockFetch(
    (url) => (url.endsWith("/auth/eu") ? { corpo: { id: 2, nome: "Maria Silva", email: "maria@ex.com", perfil: "paciente" } } : undefined),
    (url) =>
      url.includes("/notificacoes")
        ? { corpo: { itens: [], nao_lidas: 0, total: 0, pagina: 1, paginas: 1 } }
        : undefined,
  );
  renderizar(<Layout />);
  expect(await screen.findByText("Maria")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Minhas consultas" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Lista de espera" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Minhas oportunidades" })).toBeInTheDocument();
  expect(screen.getByText("paciente")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Sair" })).toBeInTheDocument();
});

test("rota / renderiza a Landing e /busca continua funcionando", async () => {
  mockFetch(...rotasLanding());
  const primeira = renderizar(<App />, { rota: "/" });
  expect(await screen.findByRole("heading", { level: 1, name: TITULO_HERO })).toBeInTheDocument();
  primeira.unmount();
  mockFetch(
    (url) => (url.includes("/publico/filtros") ? { corpo: { especialidades: [], unidades: [] } } : undefined),
    (url) => (url.includes("/publico/profissionais?") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
  );
  renderizar(<App />, { rota: "/busca" });
  expect(await screen.findByRole("heading", { name: "Profissionais" })).toBeInTheDocument();
  expect(await screen.findByText("0 profissional(is) encontrado(s)")).toBeInTheDocument();
});

test("rotas protegidas preservam o comportamento de redirecionar para o login", async () => {
  renderizar(<App />, { rota: "/minhas-consultas" });
  expect(await screen.findByRole("heading", { name: "Entrar" })).toBeInTheDocument();
});

const TOKENS = { access_token: "a", refresh_token: "r" };

const PACIENTE = { id: 1, nome: "Maria Silva", email: "maria@teste.com", perfil: "paciente" as const };
const PROFISSIONAL = {
  id: 2,
  nome: "Dr. João Souza",
  email: "joao@teste.com",
  perfil: "profissional" as const,
};
const RECEPCAO = { id: 3, nome: "Rosa Recepção", email: "rosa@teste.com", perfil: "recepcao" as const };
const ADMIN = { id: 4, nome: "Ana Admin", email: "ana@teste.com", perfil: "admin" as const };

function rotasLoginEu(
  usuario: typeof PACIENTE | typeof PROFISSIONAL | typeof RECEPCAO | typeof ADMIN,
) {
  return [
    (url: string) => (url.endsWith("/auth/login") ? { corpo: TOKENS } : undefined),
    (url: string) => (url.endsWith("/auth/eu") ? { corpo: usuario } : undefined),
  ];
}

async function logarViaLanding(
  usuario: typeof PACIENTE | typeof PROFISSIONAL | typeof RECEPCAO | typeof ADMIN,
) {
  await userEvent.click(within(screen.getByRole("banner")).getByRole("link", { name: "Entrar" }));
  await userEvent.type(await screen.findByLabelText("E-mail"), usuario.email);
  await userEvent.type(screen.getByLabelText("Senha"), "senha1234");
  await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
}

test("login de paciente iniciado na landing reconhece a sessão imediatamente", async () => {
  mockFetch(...rotasLanding(), ...rotasLoginEu(PACIENTE));
  renderizar(<App />, { rota: "/" });
  await logarViaLanding(PACIENTE);
  await within(screen.getByRole("banner")).findByText("Maria");
  await within(screen.getByRole("banner")).findByRole("button", { name: "Sair" });
  expect(screen.queryByRole("link", { name: "Entrar" })).not.toBeInTheDocument();
  expect(within(screen.getByRole("banner")).queryByRole("link", { name: "Criar conta" })).not.toBeInTheDocument();
});

test("login de profissional iniciado na landing reconhece o perfil", async () => {
  mockFetch(...rotasLanding(), ...rotasLoginEu(PROFISSIONAL));
  renderizar(<App />, { rota: "/" });
  await logarViaLanding(PROFISSIONAL);
  await within(screen.getByRole("banner")).findByText("Dr.");
  await within(screen.getByRole("banner")).findByRole("button", { name: "Sair" });
  expect(screen.queryByRole("link", { name: "Entrar" })).not.toBeInTheDocument();
});

test("login de recepção iniciado na landing reconhece o perfil", async () => {
  mockFetch(...rotasLanding(), ...rotasLoginEu(RECEPCAO));
  renderizar(<App />, { rota: "/" });
  await logarViaLanding(RECEPCAO);
  await within(screen.getByRole("banner")).findByText("Rosa");
  await within(screen.getByRole("banner")).findByRole("button", { name: "Sair" });
  expect(screen.queryByRole("link", { name: "Entrar" })).not.toBeInTheDocument();
});

test("login de administrador iniciado na landing reconhece o perfil", async () => {
  mockFetch(...rotasLanding(), ...rotasLoginEu(ADMIN));
  renderizar(<App />, { rota: "/" });
  await logarViaLanding(ADMIN);
  await within(screen.getByRole("banner")).findByText("Ana");
  await within(screen.getByRole("banner")).findByRole("button", { name: "Sair" });
  expect(screen.queryByRole("link", { name: "Entrar" })).not.toBeInTheDocument();
});

test("cabeçalho é atualizado imediatamente após a autenticação, sem recarregar", async () => {
  mockFetch(...rotasLanding(), ...rotasLoginEu(PACIENTE));
  renderizar(<App />, { rota: "/" });
  await logarViaLanding(PACIENTE);
  expect(await within(screen.getByRole("banner")).findByText("Maria")).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Entrar" })).not.toBeInTheDocument();
});

test("recarregamento da página mantém a sessão sem exibir botões de visitante", async () => {
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
  mockFetch(
    ...rotasLanding(),
    (url) => (url.endsWith("/auth/eu") ? { corpo: PACIENTE } : undefined),
  );
  renderizar(<App />, { rota: "/" });
  // enquanto verifica a sessão persistida, não expõe botões de visitante
  expect(screen.queryByRole("link", { name: "Entrar" })).not.toBeInTheDocument();
  await within(screen.getByRole("banner")).findByText("Maria");
  await within(screen.getByRole("banner")).findByRole("button", { name: "Sair" });
  expect(screen.queryByRole("link", { name: "Entrar" })).not.toBeInTheDocument();
  localStorage.removeItem("marcaconsulta.tokens");
});

test("logout limpa a sessão e volta ao estado de visitante", async () => {
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
  mockFetch(
    ...rotasLanding(),
    (url) => (url.endsWith("/auth/eu") ? { corpo: PACIENTE } : undefined),
    (url) => (url.endsWith("/auth/logout") ? { status: 204 } : undefined),
  );
  renderizar(<App />, { rota: "/" });
  await within(screen.getByRole("banner")).findByText("Maria");
  await within(screen.getByRole("banner")).findByRole("button", { name: "Sair" });
  await userEvent.click(within(screen.getByRole("banner")).getByRole("button", { name: "Sair" }));
  await within(screen.getByRole("banner")).findByRole("link", { name: "Entrar" });
  expect(screen.queryByRole("button", { name: "Sair" })).not.toBeInTheDocument();
  localStorage.removeItem("marcaconsulta.tokens");
});

test("login iniciado por rota protegida preserva a rota de origem", async () => {
  mockFetch(
    (url) => (url.endsWith("/auth/login") ? { corpo: TOKENS } : undefined),
    (url) => (url.endsWith("/auth/eu") ? { corpo: PACIENTE } : undefined),
    (url) => (url.endsWith("/consultas/minhas") ? { corpo: { proximas: [], passadas: [] } } : undefined),
  );
  renderizar(<App />, { rota: "/minhas-consultas" });
  await screen.findByRole("heading", { name: "Entrar" });
  await userEvent.type(await screen.findByLabelText("E-mail"), PACIENTE.email);
  await userEvent.type(screen.getByLabelText("Senha"), "senha1234");
  await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
  await screen.findByRole("heading", { name: "Minhas consultas" });
});
