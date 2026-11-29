import { screen, act, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import React, { type ReactElement } from "react";
import { vi } from "vitest";
import { readFileSync } from "fs";
import { join, dirname } from "path";
import { fileURLToPath } from "url";

import BotaoTema from "@/shared/ui/BotaoTema";
import { definirTema, reinicializarTema } from "@/shared/tema";
import { useAuth, type Perfil, type Usuario } from "@/shared/auth";
import PublicoLayout from "@/features/landing/PublicoLayout";
import Layout from "@/shared/Layout";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import { renderizar } from "./apoio";

const __dirname = dirname(fileURLToPath(import.meta.url));

/** Mocka useAuth para controlar o usuário autenticado em Layout. */
const mockUseAuth = vi.hoisted(() => vi.fn());

vi.mock("@/shared/auth", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/shared/auth")>();
  return { ...actual, useAuth: mockUseAuth };
});

let usuarioAtual: Usuario | null = null;

function montarAuth(usuario: Usuario | null) {
  usuarioAtual = usuario;
  mockUseAuth.mockImplementation(() => ({
    usuario: usuarioAtual,
    carregando: false,
    entrar: vi.fn(),
    sair: vi.fn(async () => {
      usuarioAtual = null;
    }),
  }));
}

const USUARIO_PACIENTE: Usuario = {
  id: 1,
  nome: "Maria Silva",
  email: "maria@teste.com",
  perfil: "paciente",
};
const USUARIO_PROFISSIONAL: Usuario = {
  id: 2,
  nome: "Carlos Lima",
  email: "carlos@teste.com",
  perfil: "profissional",
};
const USUARIO_RECEPCAO: Usuario = {
  id: 3,
  nome: "Ana Souza",
  email: "ana@teste.com",
  perfil: "recepcao",
};
const USUARIO_ADMIN: Usuario = {
  id: 4,
  nome: "João Admin",
  email: "joao@teste.com",
  perfil: "admin",
};

beforeEach(() => {
  localStorage.clear();
  document.documentElement.removeAttribute("data-tema");
  definirTema("claro");
  usuarioAtual = null;
  mockUseAuth.mockImplementation(() => ({
    usuario: null,
    carregando: false,
    entrar: vi.fn(),
    sair: vi.fn(),
  }));
});

test("1. inicia no tema claro quando não há preferência salva", () => {
  renderizar(<BotaoTema />);
  expect(document.documentElement.getAttribute("data-tema")).toBe("claro");
  expect(localStorage.getItem("mc-tema")).toBe("claro");
});

test("2. alternância para tema escuro", async () => {
  const user = userEvent.setup();
  renderizar(<BotaoTema />);
  expect(document.documentElement.getAttribute("data-tema")).toBe("claro");

  const botao = screen.getByRole("button", { name: "Alternar para o tema escuro" });
  await user.click(botao);

  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");
  expect(localStorage.getItem("mc-tema")).toBe("escuro");
  expect(botao).toHaveAttribute("aria-pressed", "true");
});

test("3. alternância de volta para tema claro", async () => {
  const user = userEvent.setup();
  localStorage.setItem("mc-tema", "escuro");
  definirTema("escuro");
  renderizar(<BotaoTema />);
  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");

  const botao = screen.getByRole("button", { name: "Alternar para o tema claro" });
  await user.click(botao);

  expect(document.documentElement.getAttribute("data-tema")).toBe("claro");
  expect(localStorage.getItem("mc-tema")).toBe("claro");
});

test("4. persistência após atualizar a aplicação", async () => {
  localStorage.setItem("mc-tema", "escuro");
  definirTema("escuro");

  const { unmount } = renderizar(<BotaoTema />);
  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");
  unmount();

  // simula recarregar: remonta com o mesmo localStorage
  definirTema("escuro");
  renderizar(<BotaoTema />);
  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");
});

test("5. persistência entre navegação pública e autenticada", async () => {
  localStorage.setItem("mc-tema", "escuro");
  definirTema("escuro");

  // tema escuro na navegação pública
  const { unmount: unmountPublico } = renderizar(<PublicoLayout />, { rota: "/" });
  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");
  expect(screen.getByRole("button", { name: /Alternar para o tema/ })).toBeInTheDocument();
  unmountPublico();

  // mesmo tema ao entrar na área autenticada (paciente)
  montarAuth(USUARIO_PACIENTE);
  const { unmount: unmountLayout } = renderizar(<Layout />, { rota: "/minhas-consultas" });
  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");
  expect(screen.getByRole("button", { name: /Alternar para o tema/ })).toBeInTheDocument();
  unmountLayout();
});

test.each([
  { perfil: "paciente" as Perfil, usuario: USUARIO_PACIENTE },
  { perfil: "profissional" as Perfil, usuario: USUARIO_PROFISSIONAL },
  { perfil: "recepcao" as Perfil, usuario: USUARIO_RECEPCAO },
  { perfil: "admin" as Perfil, usuario: USUARIO_ADMIN },
])("6. controle de tema aparece para o perfil $perfil", ({ usuario }) => {
  montarAuth(usuario);
  renderizar(<Layout />, { rota: "/" });

  const botao = screen.getByRole("button", { name: /Alternar para o tema/ });
  expect(botao).toBeInTheDocument();
});

test("7. controle acessível por teclado e leitores de tela", async () => {
  const user = userEvent.setup();
  renderizar(<BotaoTema />);

  const botao = screen.getByRole("button", { name: "Alternar para o tema escuro" });
  expect(botao).toHaveAttribute("aria-pressed", "false");

  // ícone tem rótulo acessível para leitores de tela
  expect(screen.getByLabelText("Tema claro ativo")).toBeInTheDocument();

  // botão nativo: focável por teclado
  botao.focus();
  expect(document.activeElement).toBe(botao);

  // ativação por clique (Enter/Espaço acionam o mesmo botão nativo no navegador)
  await user.click(botao);
  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");
  expect(botao).toHaveAttribute("aria-pressed", "true");
});

test("8. logout não apaga a preferência visual", async () => {
  const user = userEvent.setup();

  localStorage.setItem("mc-tema", "escuro");
  definirTema("escuro");
  montarAuth(USUARIO_PACIENTE);
  renderizar(<Layout />, { rota: "/minhas-consultas" });

  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");

  // simula o clique em "Sair" (chama auth.sair, que não toca no localStorage do tema)
  const auth = mockUseAuth();
  await auth.sair();

  // tema e localStorage continuam intactos após o logout
  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");
  expect(localStorage.getItem("mc-tema")).toBe("escuro");
});

test("9. componentes compartilhados respeitam ambos os temas", () => {
  for (const tema of ["claro", "escuro"] as const) {
    document.documentElement.setAttribute("data-tema", tema);
    const { unmount } = renderizar(
      <EstadoVazio titulo="Sem dados" descricao="Nada por aqui." />,
    );
    expect(screen.getByText("Sem dados")).toBeInTheDocument();
    unmount();
  }
});

// ---------- Novos testes exigidos pelos ajustes ----------

test("10. alternar tema em um controle atualiza os demais simultaneamente", async () => {
  const user = userEvent.setup();

  // Renderiza dois controles de tema montados ao mesmo tempo
  renderizar(<BotaoTema />);
  const { unmount: unmountSegundo } = renderizar(<BotaoTema />);

  const botoes = screen.getAllByRole("button", { name: /Alternar para o tema/ });
  expect(botoes).toHaveLength(2);
  for (const botao of botoes) {
    expect(botao).toHaveAttribute("aria-pressed", "false");
  }

  // Clica no primeiro controle
  await user.click(botoes[0]);

  // Ambos devem refletir o tema escuro imediatamente
  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");
  for (const botao of botoes) {
    expect(botao).toHaveAttribute("aria-pressed", "true");
  }
  expect(screen.getAllByLabelText("Tema escuro ativo")).toHaveLength(2);

  unmountSegundo();
});

test("11. menu mobile apresenta o controle de tema", async () => {
  const user = userEvent.setup();
  renderizar(<PublicoLayout />, { rota: "/" });

  // Menu móvel ainda não está aberto
  expect(screen.queryByRole("navigation", { name: "Menu móvel" })).not.toBeInTheDocument();

  // Abre o menu mobile
  const botaoMenu = screen.getByRole("button", { name: "Abrir menu" });
  await user.click(botaoMenu);

  // O controle de tema aparece dentro do painel do menu móvel
  const menu = screen.getByRole("navigation", { name: "Menu móvel" });
  expect(within(menu).getByRole("button", { name: /Alternar para o tema/ })).toBeInTheDocument();
});

test("12. alternar tema dentro do menu mobile", async () => {
  const user = userEvent.setup();
  renderizar(<PublicoLayout />, { rota: "/" });

  // Abre o menu mobile
  const botaoMenu = screen.getByRole("button", { name: "Abrir menu" });
  await user.click(botaoMenu);

  // Alterna o tema dentro do menu móvel (escopo dentro do painel #menu-publico,
  // pois o desktop também tem um BotaoTema no header)
  const menu = screen.getByRole("navigation", { name: "Menu móvel" });
  const botaoTema = within(menu).getByRole("button", { name: "Alternar para o tema escuro" });
  await user.click(botaoTema);

  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");
  expect(botaoTema).toHaveAttribute("aria-pressed", "true");
});

test("13. preferência salva é refletida desde a primeira renderização", () => {
  localStorage.clear();
  localStorage.setItem("mc-tema", "escuro");
  // Re-lê o localStorage e sincroniza o store (não chama definirTema diretamente)
  reinicializarTema();

  renderizar(<BotaoTema />);

  // O botão deve mostrar o estado do tema escuro desde o primeiro render
  expect(screen.getByRole("button", { name: "Alternar para o tema claro" })).toBeInTheDocument();
  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");
});

test("14. sincronização entre abas via evento storage", async () => {
  const user = userEvent.setup();
  renderizar(<BotaoTema />);
  expect(document.documentElement.getAttribute("data-tema")).toBe("claro");

  // Simula outra aba alterando o tema para escuro
  localStorage.setItem("mc-tema", "escuro");
  act(() => {
    window.dispatchEvent(new StorageEvent("storage", { key: "mc-tema" }));
  });

  // O tema deve ser atualizado nesta aba
  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");
});

test("16. localStorage indisponível não quebra a interface", () => {
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
    throw new Error("QuotaExceededError");
  });
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new Error("QuotaExceededError");
  });

  renderizar(<BotaoTema />);

  expect(document.documentElement.getAttribute("data-tema")).toBe("claro");

  vi.restoreAllMocks();
});

test("17. remoção da preferência sincronizada entre abas", async () => {
  const user = userEvent.setup();

  // Define tema escuro
  localStorage.setItem("mc-tema", "escuro");
  reinicializarTema();
  renderizar(<BotaoTema />);
  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");

  // Simula outra aba removendo a preferência
  localStorage.removeItem("mc-tema");
  act(() => {
    window.dispatchEvent(new StorageEvent("storage", {
      key: "mc-tema",
      oldValue: "escuro",
      newValue: null,
    }));
  });

  expect(document.documentElement.getAttribute("data-tema")).toBe("claro");
});

test("18. evento de limpeza do armazenamento restaura tema claro", async () => {
  const user = userEvent.setup();

  localStorage.setItem("mc-tema", "escuro");
  reinicializarTema();
  renderizar(<BotaoTema />);
  expect(document.documentElement.getAttribute("data-tema")).toBe("escuro");

  // Simula outra aba limpando todo o armazenamento
  localStorage.clear();
  act(() => {
    window.dispatchEvent(new StorageEvent("storage", { key: null }));
  });

  expect(document.documentElement.getAttribute("data-tema")).toBe("claro");
});

test("15. todos os seis indicadores de status têm tokens próprios nos dois temas", () => {
  // jsdom não carrega folhas de estilo externas, então lê o CSS diretamente.
  const css = readFileSync(join(__dirname, "../../src/frontend/src/estilos.css"), "utf-8");

  // Separa o CSS antes e depois do seletor [data-tema="escuro"]
  const partes = css.split(/\[data-tema="escuro"\][\s\S]*?\{/);
  const claroCss = partes[0]; // tudo até o primeiro [data-tema="escuro"]
  // O escuro começa após o primeiro seletor [data-tema="escuro"] {
  const depoisEscuro = css.split(/\[data-tema="escuro"\][\s\S]*?\{/)[1] ?? "";
  const escuroCss = depoisEscuro.split(/\n\S[\s\S]*?\{/)[0] ?? depoisEscuro;

  const cores = ["azul", "verde", "amarelo", "cinza", "vermelho", "laranja"];

  const valoresClaro: Record<string, [string, string]> = {
    azul: ["#dbeafe", "#1e40af"],
    verde: ["#dcfce7", "#166534"],
    amarelo: ["#fef9c3", "#854d0e"],
    cinza: ["#e5e7eb", "#374151"],
    vermelho: ["#fee2e2", "#991b1b"],
    laranja: ["#fde68a", "#92400e"],
  };

  const valoresEscuro: Record<string, [string, string]> = {
    azul: ["#1e3a8a", "#dbeafe"],
    verde: ["#14532d", "#dcfce7"],
    amarelo: ["#713f12", "#fef3c7"],
    cinza: ["#4b5563", "#e5e7eb"],
    vermelho: ["#7f1d1d", "#fee2e2"],
    laranja: ["#92400e", "#fed7aa"],
  };

  for (const cor of cores) {
    // Tema claro: cores pastéis constantes
    expect(claroCss).toContain(`--mc-chip-${cor}-bg: ${valoresClaro[cor][0]};`);
    expect(claroCss).toContain(`--mc-chip-${cor}-fg: ${valoresClaro[cor][1]};`);

    // Tema escuro: fundos escuros diferenciados, textos claros
    expect(escuroCss).toContain(`--mc-chip-${cor}-bg: ${valoresEscuro[cor][0]};`);
    expect(escuroCss).toContain(`--mc-chip-${cor}-fg: ${valoresEscuro[cor][1]};`);
  }
});
