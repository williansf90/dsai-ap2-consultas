import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import App from "@/App";
import Landing from "@/features/landing/Landing";
import PublicoLayout from "@/features/landing/PublicoLayout";
import Layout from "@/shared/Layout";
import { mockFetch, renderizar } from "./apoio";

const rotasExtras = [
  <Route key="login" path="/login" element={<p>Página de login</p>} />,
  <Route key="cadastro" path="/cadastro" element={<p>Página de cadastro</p>} />,
];

function renderizarPublica() {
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

test("nenhum dado fictício é exibido — apenas estados temporários neutros", () => {
  renderizarPublica();
  expect(screen.getByText(/busca por especialidade, unidade, profissional e data/i)).toBeInTheDocument();
  expect(screen.getByText(/especialidades da clínica aparecerão aqui/i)).toBeInTheDocument();
  expect(screen.getByText(/profissionais e suas avaliações reais aparecerão aqui/i)).toBeInTheDocument();
  expect(screen.getByText(/consulta de horários livres chega na próxima etapa/i)).toBeInTheDocument();
  expect(screen.queryByText(/Dr\./)).not.toBeInTheDocument();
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
  const { unmount } = renderizar(<App />, { rota: "/" });
  expect(await screen.findByRole("heading", { level: 1, name: TITULO_HERO })).toBeInTheDocument();
  unmount();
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
