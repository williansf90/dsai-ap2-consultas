import { screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import TermoPublico from "@/features/termos_consentimento/TermoPublico";
import { mockFetch, renderizar } from "./apoio";

const termoComConteudoMalicioso = {
  id: 1,
  termo_id: 1,
  versao_termo_id: 1,
  numero_versao: "1.0",
  titulo: "Termo Malicioso",
  categoria: "consentimento",
  conteudo: `<p>Conteúdo legítimo</p>
<script>alert("XSS")</script>
<img src="x" onerror="alert('XSS')">
<a href="javascript:alert('XSS')">Clique aqui</a>
<div onclick="alert('XSS')">Div perigosa</div>
# Título seguro

- Item de lista seguro

Texto com <b>negrito</b> normal.`,
  data_expiracao: "2026-12-01T10:00:00Z",
  status: "pendente",
};

function rotasTermoPublico(conteudo: string) {
  return [
    (url: string) =>
      url.endsWith("/termos-consentimento/aceitar/tokentesteseguro123")
        ? { corpo: { ...termoComConteudoMalicioso, conteudo } }
        : undefined,
  ];
}

describe("renderização segura de termos (XSS)", () => {
  it("não executa scripts <script> no conteúdo do termo", async () => {
    mockFetch(...rotasTermoPublico("<script>alert('XSS')</script>"));
    renderizar(<TermoPublico />, { rota: "/termo/aceitar/tokentesteseguro123", caminho: "/termo/aceitar/:token" });
    await waitFor(() => expect(screen.getByText("Termo Malicioso")).toBeInTheDocument());
    const conteudo = document.querySelector(".conteudo-termo")!;
    // A tag script deve estar escapada, não executada como HTML real
    expect(conteudo.innerHTML).not.toContain("<script>");
    expect(conteudo.innerHTML).toContain("&lt;script&gt;alert('XSS')&lt;/script&gt;");
  });

  it("remove atributos de evento HTML (onclick, onerror, etc.)", async () => {
    const conteudoMalicioso = `<img src="x" onerror="alert('XSS')">
<div onclick="alert('XSS')">Div perigosa</div>`;
    mockFetch(...rotasTermoPublico(conteudoMalicioso));
    renderizar(<TermoPublico />, { rota: "/termo/aceitar/tokentesteseguro123", caminho: "/termo/aceitar/:token" });
    await waitFor(() => expect(screen.getByText("Termo Malicioso")).toBeInTheDocument());
    const el = document.querySelector(".conteudo-termo")!;
    // O HTML do usuário é escapado: atributos de evento aparecem como texto escapado dentro de &lt;...&gt;
    // Não existem tags HTML reais com onerror ou onclick
    expect(el.innerHTML).not.toContain("<img");
    expect(el.innerHTML).not.toContain("<div onclick");
    expect(el.innerHTML).toContain("&lt;img");
    expect(el.innerHTML).toContain("&lt;div");
  });

  it("não permite URLs javascript:", async () => {
    mockFetch(...rotasTermoPublico('<a href="javascript:alert(\'XSS\')">Clique aqui</a>'));
    renderizar(<TermoPublico />, { rota: "/termo/aceitar/tokentesteseguro123", caminho: "/termo/aceitar/:token" });
    await waitFor(() => expect(screen.getByText("Termo Malicioso")).toBeInTheDocument());
    const el = document.querySelector(".conteudo-termo")!;
    // A tag <a> está escapada; javascript: aparece como texto dentro de &lt;...&gt;
    expect(el.innerHTML).not.toContain("<a href=");
    expect(el.innerHTML).toContain("&lt;a href=");
    expect(el.innerHTML).toContain("Clique aqui");
  });

  it("preserva formatação segura (cabeçalhos, listas, parágrafos)", async () => {
    const conteudoSeguro = "# Título do Termo\n\n- Item um\n- Item dois\n\nParágrafo normal com texto.";
    mockFetch(...rotasTermoPublico(conteudoSeguro));
    renderizar(<TermoPublico />, { rota: "/termo/aceitar/tokentesteseguro123", caminho: "/termo/aceitar/:token" });
    await waitFor(() => expect(screen.getByText("Termo Malicioso")).toBeInTheDocument());
    const el = document.querySelector(".conteudo-termo")!;
    expect(el.innerHTML).toContain("<h1>Título do Termo</h1>");
    expect(el.innerHTML).toContain("<li>Item um</li>");
    expect(el.innerHTML).toContain("<li>Item dois</li>");
    expect(el.innerHTML).toContain("<p>Parágrafo normal com texto.</p>");
  });

  it("escapa HTML do usuário mas preserva texto legível", async () => {
    mockFetch(...rotasTermoPublico("Texto com <b>negrito</b> e <i>itálico</i>."));
    renderizar(<TermoPublico />, { rota: "/termo/aceitar/tokentesteseguro123", caminho: "/termo/aceitar/:token" });
    await waitFor(() => expect(screen.getByText("Termo Malicioso")).toBeInTheDocument());
    const el = document.querySelector(".conteudo-termo")!;
    // <b> e <i> do usuário devem ser escapados, não renderizados como tags
    expect(el.innerHTML).toContain("&lt;b&gt;negrito&lt;/b&gt;");
    expect(el.innerHTML).toContain("&lt;i&gt;itálico&lt;/i&gt;");
    // Mas o texto deve ser legível
    expect(el.textContent).toContain("negrito");
    expect(el.textContent).toContain("itálico");
  });
});
