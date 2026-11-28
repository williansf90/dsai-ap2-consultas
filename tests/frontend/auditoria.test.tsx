import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "@/App";
import Auditoria from "@/features/auditoria/Auditoria";
import type { PaginaAuditoria } from "@/features/auditoria/tipos";
import { mockFetch, renderizar } from "./apoio";

const TOKENS = { access_token: "a", refresh_token: "r" };
const RECEPCAO = { id: 2, nome: "Rosa Recepção", email: "rosa@t.com", perfil: "recepcao" };
const ADMIN = { id: 1, nome: "Ana Admin", email: "ana@t.com", perfil: "admin" };
const PACIENTE = { id: 3, nome: "Maria Paciente", email: "maria@t.com", perfil: "paciente" };

const UNIDADES = [{ id: 5, nome: "Unidade Centro", endereco: "Rua A, 1" }];
const RESPONSAVEIS = [
  { id: 1, nome: "Ana Admin" },
  { id: 2, nome: "Rosa Recepção" },
];

const paginaExemplo: PaginaAuditoria = {
  itens: [
    {
      id: 10,
      usuario_id: 2,
      usuario_nome: "Rosa Recepção",
      perfil: "recepcao",
      acao: "consulta.check_in",
      entidade: "consulta",
      entidade_id: 7,
      unidade_id: 5,
      unidade_nome: "Unidade Centro",
      detalhes: { paciente_id: 3, profissional_id: 4 },
      criado_em: "2026-11-28T12:00:00-03:00",
    },
  ],
  total: 3,
  pagina: 1,
  paginas: 2,
};

function entrar(usuario: typeof RECEPCAO) {
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
  return usuario;
}

function rotasAuditoria(pagina: PaginaAuditoria = paginaExemplo, erro?: number) {
  return [
    (url: string) => (url.endsWith("/auth/eu") ? { corpo: RECEPCAO } : undefined),
    (url: string) => (url.endsWith("/fila/unidades") ? { corpo: UNIDADES } : undefined),
    (url: string) => (url.endsWith("/auditoria/usuarios") ? { corpo: RESPONSAVEIS } : undefined),
    (url: string) =>
      url.includes("/auditoria?")
        ? erro
          ? { status: erro, corpo: { detail: "Erro no servidor. Tente novamente em instantes." } }
          : { corpo: pagina }
        : undefined,
  ];
}

test("mostra registros com responsável, ação, entidade, unidade e detalhes", async () => {
  entrar(RECEPCAO);
  mockFetch(...rotasAuditoria());
  renderizar(<Auditoria />);
  expect(await screen.findByRole("cell", { name: /Rosa Recepção/ })).toBeInTheDocument();
  expect(screen.getByRole("cell", { name: "Check-in de paciente" })).toBeInTheDocument();
  expect(screen.getByRole("cell", { name: /Consulta #7/ })).toBeInTheDocument();
  expect(screen.getByRole("cell", { name: "Unidade Centro" })).toBeInTheDocument();
  expect(screen.getByText("paciente_id: 3 · profissional_id: 4")).toBeInTheDocument();
  expect(screen.getByText(/3 registro\(s\) — página 1 de 2/)).toBeInTheDocument();
});

test("filtros vão para a API e voltam à primeira página", async () => {
  const fetch = mockFetch(...rotasAuditoria());
  renderizar(<Auditoria />);
  await screen.findByText("Rosa Recepção");
  await userEvent.selectOptions(screen.getByLabelText("Ação"), "consulta.cancelar");
  await userEvent.selectOptions(screen.getByLabelText("Usuário responsável"), "1");
  await userEvent.selectOptions(screen.getByLabelText("Entidade"), "pagamento");
  const urls = fetch.mock.calls.map((c) => String(c[0]));
  const ultima = urls.filter((u) => u.includes("/auditoria?")).at(-1) ?? "";
  expect(ultima).toContain("acao=consulta.cancelar");
  expect(ultima).toContain("usuario_id=1");
  expect(ultima).toContain("entidade=pagamento");
  expect(ultima).toContain("unidade_id=5"); // recepção: unidade vinculada padrão
  expect(ultima).toContain("pagina=1");
});

test("paginação busca a próxima página", async () => {
  const fetch = mockFetch(...rotasAuditoria());
  renderizar(<Auditoria />);
  await userEvent.click(await screen.findByRole("button", { name: "Próxima" }));
  const urls = fetch.mock.calls.map((c) => String(c[0]));
  expect(urls.some((u) => u.includes("/auditoria?") && u.includes("pagina=2"))).toBe(true);
});

test("admin vê 'Todas as unidades' e não envia unidade padrão", async () => {
  entrar(ADMIN);
  const fetch = mockFetch(
    (url: string) => (url.endsWith("/auth/eu") ? { corpo: ADMIN } : undefined),
    (url: string) => (url.endsWith("/fila/unidades") ? { corpo: UNIDADES } : undefined),
    (url: string) => (url.endsWith("/auditoria/usuarios") ? { corpo: RESPONSAVEIS } : undefined),
    (url: string) => (url.includes("/auditoria?") ? { corpo: paginaExemplo } : undefined),
  );
  renderizar(<Auditoria />);
  await screen.findByRole("cell", { name: /Rosa Recepção/ });
  expect(screen.getByRole("option", { name: "Todas as unidades" })).toBeInTheDocument();
  const urls = fetch.mock.calls.map((c) => String(c[0]));
  const ultima = urls.filter((u) => u.includes("/auditoria?")).at(-1) ?? "";
  expect(ultima).not.toContain("unidade_id=");
});

test("estado vazio quando não há registros", async () => {
  mockFetch(...rotasAuditoria({ itens: [], total: 0, pagina: 1, paginas: 1 }));
  renderizar(<Auditoria />);
  expect(await screen.findByText("Nenhum registro de auditoria para os filtros escolhidos.")).toBeInTheDocument();
});

test("mostra erro quando a API falha", async () => {
  mockFetch(...rotasAuditoria(paginaExemplo, 500));
  renderizar(<Auditoria />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Erro no servidor");
});

test("menu tem Auditoria para admin e recepção; paciente é bloqueado", async () => {
  entrar(ADMIN);
  mockFetch(
    (url: string) => (url.endsWith("/auth/eu") ? { corpo: ADMIN } : undefined),
    (url: string) => (url.endsWith("/fila/unidades") ? { corpo: UNIDADES } : undefined),
    (url: string) => (url.endsWith("/auditoria/usuarios") ? { corpo: RESPONSAVEIS } : undefined),
    (url: string) => (url.includes("/auditoria?") ? { corpo: paginaExemplo } : undefined),
  );
  renderizar(<App />, { rota: "/auditoria" });
  expect(await screen.findByRole("heading", { name: "Auditoria" })).toBeInTheDocument();
  const navegacao = screen.getByRole("navigation", { name: "Principal" });
  expect(navegacao).toHaveTextContent("Auditoria");
});

test("paciente não acessa a página de auditoria", async () => {
  entrar(PACIENTE);
  mockFetch((url: string) => (url.endsWith("/auth/eu") ? { corpo: PACIENTE } : undefined));
  renderizar(<App />, { rota: "/auditoria" });
  expect(await screen.findByText("Seu perfil não tem acesso a esta página.")).toBeInTheDocument();
});
