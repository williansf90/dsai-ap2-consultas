import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { vi } from "vitest";
import { useNavigate } from "react-router-dom";
import ListaTermos from "@/features/termos_consentimento/ListaTermos";
import TermoForm from "@/features/termos_consentimento/TermoForm";
import Disponibilizar from "@/features/termos_consentimento/Disponibilizar";
import TermoPublico from "@/features/termos_consentimento/TermoPublico";
import MinhasSolicitacoes from "@/features/termos_consentimento/MinhasSolicitacoes";
import TermosProntuario from "@/features/termos_consentimento/TermosProntuario";
import { mockFetch, renderizar } from "./apoio";

const TOKENS = { access_token: "access-1", refresh_token: "refresh-1" };
const ADMIN = { id: 1, nome: "Admin", email: "admin@teste.com", perfil: "admin" as const };
const PROFISSIONAL = { id: 3, nome: "Prof", email: "prof@teste.com", perfil: "profissional" as const };
const PACIENTE = { id: 4, nome: "Maria Paciente", email: "maria@teste.com", perfil: "paciente" as const };

// useNavigate não deve navegar nos testes; evita desmontagem do componente após sucesso
vi.mock("react-router-dom", async (importOriginal) => {
  const actual = await importOriginal<typeof import("react-router-dom")>();
  return {
    ...actual,
    useNavigate: () => vi.fn(),
  };
});

const termoExemplo = {
  id: 1,
  numero_versao: "1.0",
  titulo: "Termo de Uso de Imagem",
  categoria: "consentimento",
  ativo: true,
  unidade_id: 5,
  unidade_nome: "Centro",
  criado_em: "2026-11-20T08:00:00Z",
};

const paginaTermos = {
  itens: [termoExemplo],
  total: 1,
  pagina: 1,
  paginas: 1,
};

const termoDetalhe = {
  id: 1,
  versao_atual_id: 10,
  ativo: true,
  unidade_id: 5,
  unidade_nome: "Centro",
  criado_por_id: 1,
  criado_em: "2026-11-20T08:00:00Z",
  atualizado_em: "2026-11-20T08:00:00Z",
  versao_atual: {
    id: 10,
    termo_id: 1,
    numero_versao: "1.0",
    titulo: "Termo de Uso de Imagem",
    categoria: "consentimento",
    conteudo: "Conteúdo do termo de consentimento.",
    criado_por_id: 1,
    criado_em: "2026-11-20T08:00:00Z",
  },
};

const solicitacaoExemplo = {
  id: 1,
  status: "pendente",
  categoria: "consentimento",
  titulo: "Termo de Uso de Imagem",
  numero_versao: "1.0",
  data_expiracao: "2026-11-27T08:00:00Z",
  data_resposta: null,
  criado_em: "2026-11-20T08:00:00Z",
};

const paginaSolicitacoes = {
  itens: [solicitacaoExemplo],
  total: 1,
  pagina: 1,
  paginas: 1,
};

const leituraPublica = {
  id: 1,
  termo_id: 1,
  versao_termo_id: 10,
  numero_versao: "1.0",
  titulo: "Termo de Uso de Imagem",
  categoria: "consentimento",
  conteudo: "Conteúdo do termo de consentimento.",
  data_expiracao: "2026-11-27T08:00:00Z",
  status: "pendente",
};

const solicitacaoComToken = {
  ...solicitacaoExemplo,
  token: "tokentesteseguro123",
};

// ---------- helpers ----------

/** Extrai o caminho da URL (sem query string) para comparar com rotas da API. */
function caminho(url: string): string {
  return url.split("?")[0];
}

// ---------- rotas comuns ----------

function rotasComAuth(usuario = ADMIN) {
  return [
    (url: string) => (caminho(url) === "/api/auth/eu" ? { corpo: usuario } : undefined),
  ];
}

function rotasListagem(pagina = paginaTermos) {
  return [
    ...rotasComAuth(ADMIN),
    (url: string) =>
      caminho(url) === "/api/termos-consentimento" ? { corpo: pagina } : undefined,
  ];
}

function rotasCadastro(resposta = termoDetalhe) {
  return [
    ...rotasComAuth(ADMIN),
    (url: string, init?: RequestInit) =>
      caminho(url) === "/api/termos-consentimento" && init?.method === "POST"
        ? { corpo: resposta, status: 201 }
        : undefined,
  ];
}

function rotasEdicao(resposta = termoDetalhe) {
  return [
    ...rotasComAuth(ADMIN),
    (url: string) =>
      caminho(url) === "/api/termos-consentimento/1" ? { corpo: resposta } : undefined,
    (url: string, init?: RequestInit) =>
      caminho(url) === "/api/termos-consentimento/1" && init?.method === "PATCH"
        ? { corpo: resposta }
        : undefined,
  ];
}

function rotasAtivacaoDesativacao() {
  let ativo = true;
  return [
    ...rotasComAuth(ADMIN),
    (url: string) =>
      caminho(url) === "/api/termos-consentimento"
        ? { corpo: { ...paginaTermos, itens: [{ ...termoExemplo, ativo }] } }
        : undefined,
    (url: string, init?: RequestInit) =>
      caminho(url) === "/api/termos-consentimento/1/ativar" && init?.method === "POST"
        ? (ativo = true, { corpo: { ...termoDetalhe, ativo: true } })
        : undefined,
    (url: string, init?: RequestInit) =>
      caminho(url) === "/api/termos-consentimento/1/desativar" && init?.method === "POST"
        ? (ativo = false, { corpo: { ...termoDetalhe, ativo: false } })
        : undefined,
  ];
}

function rotasDisponibilizar(resposta = solicitacaoComToken) {
  return [
    ...rotasComAuth(ADMIN),
    (url: string) =>
      caminho(url) === "/api/termos-consentimento" &&
      url.includes("ativo=true")
        ? { corpo: paginaTermos }
        : undefined,
    (url: string, init?: RequestInit) =>
      caminho(url) === "/api/termos-consentimento/disponibilizar" &&
      init?.method === "POST"
        ? { corpo: resposta, status: 201 }
        : undefined,
  ];
}

function rotasPublico(conteudo = leituraPublica) {
  return [
    (url: string) =>
      caminho(url) === "/api/termos-consentimento/aceitar/tokentesteseguro123"
        ? { corpo: conteudo }
        : undefined,
    (url: string, init?: RequestInit) =>
      caminho(url) === "/api/termos-consentimento/aceitar/tokentesteseguro123" &&
      init?.method === "POST"
        ? { corpo: solicitacaoExemplo, status: 200 }
        : undefined,
    (url: string, init?: RequestInit) =>
      caminho(url) === "/api/termos-consentimento/recusar/tokentesteseguro123" &&
      init?.method === "POST"
        ? { corpo: { ...solicitacaoExemplo, status: "recusado" }, status: 200 }
        : undefined,
  ];
}

function rotasPublicoTokenInvalido() {
  return [
    (url: string) =>
      caminho(url) === "/api/termos-consentimento/aceitar/tokeninvalido"
        ? { status: 404, corpo: { detail: "Token inválido ou expirado." } }
        : undefined,
  ];
}

function rotasMinhasSolicitacoes(pagina = paginaSolicitacoes) {
  return [
    ...rotasComAuth(PACIENTE),
    (url: string) =>
      caminho(url) === "/api/termos-consentimento/minhas-solicitacoes" ? { corpo: pagina } : undefined,
  ];
}

function rotasProntuarioTermos(pacienteId = "4", pagina = paginaSolicitacoes) {
  return [
    ...rotasComAuth(PROFISSIONAL),
    (url: string) =>
      caminho(url) === `/api/prontuario/pacientes/${pacienteId}/termos` ? { corpo: pagina } : undefined,
  ];
}

beforeEach(() => {
  localStorage.clear();
});

afterEach(() => {
  vi.restoreAllMocks();
});

// ============================================================
// LISTAGEM
// ============================================================

test("listagem mostra modelos com título, categoria, versão e situação", async () => {
  mockFetch(...rotasListagem());
  renderizar(<ListaTermos />, { rota: "/termos-consentimento", caminho: "/termos-consentimento" });
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));

  expect(await screen.findByText("Termo de Uso de Imagem")).toBeInTheDocument();
  expect(screen.getByText("consentimento")).toBeInTheDocument();
  expect(screen.getByText(/1\.0/)).toBeInTheDocument();
  const lista = screen.getByRole("list");
  expect(within(lista).getByText("Ativo")).toBeInTheDocument();
});

test("listagem mostra estado vazio quando não há termos", async () => {
  const vazia = { ...paginaTermos, itens: [], total: 0 };
  mockFetch(...rotasListagem(vazia));
  renderizar(<ListaTermos />, { rota: "/termos-consentimento", caminho: "/termos-consentimento" });
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));

  expect(await screen.findByText("Nenhum termo de consentimento encontrado.")).toBeInTheDocument();
});

// ============================================================
// CADASTRO
// ============================================================

test("cadastro de novo modelo envia campos corretos e mostra sucesso", async () => {
  const fetch = mockFetch(...rotasCadastro());
  renderizar(<TermoForm />, { rota: "/termos-consentimento/cadastrar", caminho: "/termos-consentimento/cadastrar" });
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));

  fireEvent.change(screen.getByLabelText(/^Categoria$/), { target: { value: "consentimento" } });
  fireEvent.change(screen.getByLabelText(/^Unidade$/), { target: { value: "5" } });
  fireEvent.change(screen.getByLabelText(/^Número da versão$/), { target: { value: "1.0" } });
  fireEvent.change(screen.getByLabelText(/^Título$/), { target: { value: "Termo de Uso de Imagem" } });
  fireEvent.change(screen.getByLabelText(/^Conteúdo$/), { target: { value: "Conteúdo do termo." } });
  fireEvent.submit(document.querySelector("form")!);

  expect(await screen.findByText("Termo cadastrado com sucesso.")).toBeInTheDocument();
  const chamada = fetch.mock.calls.find(([, init]) => init?.method === "POST");
  expect(chamada).toBeDefined();
  const corpo = JSON.parse((chamada![1]!.body as unknown) as string);
  expect(corpo.categoria).toBe("consentimento");
  expect(corpo.unidade_id).toBe(5);
  expect(corpo.numero_versao).toBe("1.0");
  expect(corpo.titulo).toBe("Termo de Uso de Imagem");
  expect(corpo.conteudo).toBe("Conteúdo do termo.");
  expect(corpo.ativo).toBe(true);
});

test("cadastro valida campos obrigatórios", async () => {
  mockFetch(...rotasCadastro());
  renderizar(<TermoForm />, { rota: "/termos-consentimento/cadastrar", caminho: "/termos-consentimento/cadastrar" });
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));

  fireEvent.submit(document.querySelector("form")!);
  expect(await screen.findByText("Informe a categoria.")).toBeInTheDocument();
});

// ============================================================
// EDIÇÃO
// ============================================================

test("edição carrega dados existentes e envia PATCH", async () => {
  const fetch = mockFetch(...rotasEdicao());
  renderizar(<TermoForm termoId="1" />, { rota: "/termos-consentimento/1/editar", caminho: "/termos-consentimento/:termoId/editar" });
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));

  await screen.findByText("Editar termo de consentimento");
  expect(await screen.findByLabelText(/^Título$/)).toHaveValue("Termo de Uso de Imagem");

  fireEvent.change(screen.getByLabelText(/^Título$/), { target: { value: "Termo Atualizado" } });
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: "Salvar versão" }));

  const chamada = fetch.mock.calls.find(([, init]) => init?.method === "PATCH");
  expect(chamada).toBeDefined();
  const corpo = JSON.parse((chamada![1]!.body as unknown) as string);
  expect(corpo.titulo).toBe("Termo Atualizado");
});

// ============================================================
// ATIVAÇÃO / DESATIVAÇÃO
// ============================================================

test("lista permite ativar e desativar termos", async () => {
  const fetch = mockFetch(...rotasAtivacaoDesativacao());
  renderizar(<ListaTermos />, { rota: "/termos-consentimento", caminho: "/termos-consentimento" });
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));

  await screen.findByText("Termo de Uso de Imagem");
  await within(screen.getByRole("list")).findByText("Ativo");

  // Desativa o termo
  fireEvent.click(screen.getByRole("button", { name: "Desativar" }));
  await waitFor(() =>
    expect(
      fetch.mock.calls.some(([url]) => caminho(url) === "/api/termos-consentimento/1/desativar"),
    ).toBe(true),
  );
  // Aguarda a listagem refletir a desativação (botão muda para "Ativar")
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "Ativar" })).toBeInTheDocument(),
  );

  // Ativa o termo (mock de ativação já está no fetch)
  fireEvent.click(screen.getByRole("button", { name: "Ativar" }));
  await waitFor(() =>
    expect(
      fetch.mock.calls.some(([url]) => caminho(url) === "/api/termos-consentimento/1/ativar"),
    ).toBe(true),
  );
});

// ============================================================
// DISPONIBILIZAÇÃO
// ============================================================

test("disponibilização gera token e exibe link para copiar", async () => {
  const writeText = vi.spyOn(navigator.clipboard, "writeText").mockResolvedValue(undefined);

  const fetch = mockFetch(...rotasDisponibilizar());
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
  renderizar(<Disponibilizar />, { rota: "/termos-consentimento/disponibilizar", caminho: "/termos-consentimento/disponibilizar" });

  await screen.findByText(/Termo de Uso de Imagem \(v1\.0\)/);
  fireEvent.change(screen.getByLabelText(/^Termo$/), { target: { value: "1" } });
  fireEvent.change(screen.getByLabelText(/^ID do paciente$/), { target: { value: "42" } });
  fireEvent.change(screen.getByLabelText(/^Data de expiração$/), { target: { value: "2026-11-27T08:00" } });
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: "Disponibilizar termo" }));

  expect(await screen.findByText("Link gerado com sucesso")).toBeInTheDocument();
  expect(await screen.findByDisplayValue(/termo\/aceitar\/tokentesteseguro123/)).toBeInTheDocument();

  const chamada = fetch.mock.calls.find(([, init]) => init?.method === "POST");
  expect(chamada).toBeDefined();
  const corpo = JSON.parse((chamada![1]!.body as unknown) as string);
  expect(corpo.termo_id).toBe(1);
  expect(corpo.paciente_id).toBe(42);
  expect(corpo.data_expiracao).toBe("2026-11-27T08:00:00-03:00");

  fireEvent.click(screen.getByRole("button", { name: "Copiar link" }));
  expect(writeText).toHaveBeenCalledWith("tokentesteseguro123");
});

test("disponibilização 409 mostra erro quando já existe pendente", async () => {
  mockFetch(
    ...rotasComAuth(ADMIN),
    (url: string) =>
      caminho(url) === "/api/termos-consentimento" && url.includes("ativo=true")
        ? { corpo: paginaTermos }
        : undefined,
    (url: string, init?: RequestInit) =>
      caminho(url) === "/api/termos-consentimento/disponibilizar" && init?.method === "POST"
        ? { status: 409, corpo: { detail: "Já existe solicitação pendente para este paciente e versão." } }
        : undefined,
  );
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
  renderizar(<Disponibilizar />, { rota: "/termos-consentimento/disponibilizar", caminho: "/termos-consentimento/disponibilizar" });

  await screen.findByText(/Termo de Uso de Imagem \(v1\.0\)/);
  fireEvent.change(screen.getByLabelText(/^Termo$/), { target: { value: "1" } });
  fireEvent.change(screen.getByLabelText(/^ID do paciente$/), { target: { value: "42" } });
  fireEvent.change(screen.getByLabelText(/^Data de expiração$/), { target: { value: "2026-11-27T08:00" } });
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: "Disponibilizar termo" }));

  expect(await screen.findByText("Já existe solicitação pendente para este paciente e versão.")).toBeInTheDocument();
});

// ============================================================
// PÁGINA PÚBLICA (sem autenticação)
// ============================================================

test("página pública carrega conteúdo sem autenticação", async () => {
  mockFetch(...rotasPublico());
  renderizar(<TermoPublico />, { rota: "/termo/aceitar/tokentesteseguro123", caminho: "/termo/aceitar/:token" });
  // sem tokens em localStorage: usuário não autenticado

  expect(await screen.findByText("Termo de Uso de Imagem")).toBeInTheDocument();
  expect(await screen.findByText("Conteúdo do termo de consentimento.")).toBeInTheDocument();
  expect(screen.getByLabelText(/^Nome completo declarado$/)).toBeInTheDocument();
});

test("página pública aceita o termo com nome declarado", async () => {
  const fetch = mockFetch(...rotasPublico());
  renderizar(<TermoPublico />, { rota: "/termo/aceitar/tokentesteseguro123", caminho: "/termo/aceitar/:token" });

  await screen.findByText("Termo de Uso de Imagem");
  fireEvent.change(screen.getByLabelText(/^Nome completo declarado$/), { target: { value: "Maria Silva" } });
  fireEvent.click(screen.getByRole("button", { name: "Aceitar termo" }));

  expect(await screen.findByText("Operação concluída")).toBeInTheDocument();
  const chamada = fetch.mock.calls.find(([url, init]) => init?.method === "POST" && caminho(String(url)).includes("/aceitar/"));
  expect(chamada).toBeDefined();
  const corpo = JSON.parse((chamada![1]!.body as unknown) as string);
  expect(corpo.nome_declarado).toBe("Maria Silva");
});

test("página pública recusa o termo", async () => {
  const fetch = mockFetch(...rotasPublico());
  renderizar(<TermoPublico />, { rota: "/termo/aceitar/tokentesteseguro123", caminho: "/termo/aceitar/:token" });

  await screen.findByText("Termo de Uso de Imagem");
  fireEvent.change(screen.getByLabelText(/^Nome completo declarado$/), { target: { value: "Maria Silva" } });
  fireEvent.click(screen.getByRole("button", { name: "Recusar termo" }));

  expect(await screen.findByText("Operação concluída")).toBeInTheDocument();
  const chamada = fetch.mock.calls.find(([url, init]) => init?.method === "POST" && caminho(String(url)).includes("/recusar/"));
  expect(chamada).toBeDefined();
});

test("página pública não aceita sem nome declarado", async () => {
  mockFetch(...rotasPublico());
  renderizar(<TermoPublico />, { rota: "/termo/aceitar/tokentesteseguro123", caminho: "/termo/aceitar/:token" });

  await screen.findByText("Termo de Uso de Imagem");
  fireEvent.click(screen.getByRole("button", { name: "Aceitar termo" }));
  expect(screen.getByRole("button", { name: "Aceitar termo" })).toBeDisabled();
});

test("página pública com token inválido ou expirado mostra erro", async () => {
  mockFetch(...rotasPublicoTokenInvalido());
  renderizar(<TermoPublico />, { rota: "/termo/aceitar/tokeninvalido", caminho: "/termo/aceitar/:token" });

  expect(await screen.findByText("Erro ao acessar o termo")).toBeInTheDocument();
  expect(await screen.findByText("Token inválido ou expirado.")).toBeInTheDocument();
});

// ============================================================
// MINHAS SOLICITAÇÕES
// ============================================================

test("minhas solicitações lista termos do paciente com filtro por status", async () => {
  const fetch = mockFetch(...rotasMinhasSolicitacoes());
  renderizar(<MinhasSolicitacoes />, { rota: "/minhas-solicitacoes", caminho: "/minhas-solicitacoes" });
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));

  expect(await screen.findByText("Termo de Uso de Imagem")).toBeInTheDocument();
  expect(within(screen.getByRole("list")).getByText("Pendente")).toBeInTheDocument();
  expect(screen.getByText(/1\.0/)).toBeInTheDocument();

  fireEvent.change(screen.getByLabelText(/^Situação$/), { target: { value: "aceito" } });
  await waitFor(() =>
    expect(
      fetch.mock.calls.some(([url]) => String(url).includes("status=aceito")),
    ).toBe(true),
  );
});

test("minhas solicitações mostra estado vazio", async () => {
  const vazia = { ...paginaSolicitacoes, itens: [], total: 0 };
  mockFetch(...rotasMinhasSolicitacoes(vazia));
  renderizar(<MinhasSolicitacoes />, { rota: "/minhas-solicitacoes", caminho: "/minhas-solicitacoes" });
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));

  expect(await screen.findByText("Nenhuma solicitação de termo encontrada.")).toBeInTheDocument();
});

// ============================================================
// PRONTUÁRIO (PEP)
// ============================================================

test("prontuário exibe seção de termos com situação e download PDF", async () => {
  vi.spyOn(navigator.clipboard, "writeText").mockResolvedValue(undefined);
  URL.createObjectURL = vi.fn(() => "blob:pdf");
  URL.revokeObjectURL = vi.fn();
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

  const aceito = { ...paginaSolicitacoes, itens: [{ ...solicitacaoExemplo, status: "aceito" }] };
  mockFetch(
    ...rotasComAuth(PROFISSIONAL),
    (url: string) => caminho(url) === "/api/prontuario/pacientes/4/termos" ? { corpo: aceito } : undefined,
    (url: string) =>
      caminho(url) === "/api/termos-consentimento/solicitacoes/1/pdf"
        ? { texto: "fake pdf", cabecalhos: { "Content-Type": "application/pdf", "Content-Disposition": 'filename="termo.pdf"' } }
        : undefined,
  );
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
  renderizar(<TermosProntuario pacienteId="4" />, { rota: "/prontuario/pacientes/4", caminho: "/prontuario/pacientes/:pacienteId" });

  expect(await screen.findByText("Termo de Uso de Imagem")).toBeInTheDocument();
  expect(screen.getByText("Aceito")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Baixar PDF" }));
  await waitFor(() => expect(URL.createObjectURL).toHaveBeenCalled());
});

test("prontuário não exibe seção para paciente que não é o dono", async () => {
  mockFetch(...rotasComAuth(PACIENTE));
  renderizar(<TermosProntuario pacienteId="99" />, { rota: "/prontuario/pacientes/99", caminho: "/prontuario/pacientes/:pacienteId" });
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
  expect(screen.queryByText("Termos de consentimento")).not.toBeInTheDocument();
});

// ============================================================
// ESTADOS DE CARREGAMENTO, ERRO E VAZIO
// ============================================================

test("listagem mostra spinner durante carregamento", async () => {
  const pendente = vi.fn(() => new Promise(() => {}));
  vi.stubGlobal("fetch", pendente);
  renderizar(<ListaTermos />, { rota: "/termos-consentimento", caminho: "/termos-consentimento" });
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));

  expect(await screen.findByText("Carregando termos…")).toBeInTheDocument();
  vi.restoreAllMocks();
});

test("listagem mostra erro quando a API falha", async () => {
  mockFetch(
    ...rotasComAuth(ADMIN),
    () => ({ status: 500, corpo: { detail: "Erro interno do servidor." } }),
  );
  renderizar(<ListaTermos />, { rota: "/termos-consentimento", caminho: "/termos-consentimento" });
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));

  expect(await screen.findByText("Erro interno do servidor.")).toBeInTheDocument();
});
