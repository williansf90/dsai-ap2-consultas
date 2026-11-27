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
  expect(screen.getByText("A consulta de horários livres chega na próxima etapa.")).toBeInTheDocument();
  expect(screen.queryByText(/Dr\. Fulano/)).not.toBeInTheDocument();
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
