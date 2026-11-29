import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import DocumentosPaciente from "@/features/documentos/DocumentosPaciente";
import ProntuarioPaciente from "@/features/prontuario/ProntuarioPaciente";
import type { PaginaDocumentos } from "@/features/documentos/tipos";
import { mockFetch, renderizar } from "./apoio";

const TOKENS = { access_token: "access-1", refresh_token: "refresh-1" };
const PACIENTE = { id: 2, nome: "Maria Paciente", email: "maria@teste.com", perfil: "paciente" };
const PROFISSIONAL_PRONTUARIO = { id: 1, nome: "Dr. João Souza", email: "joao@exemplo.com", perfil: "profissional" };

/** Escolhe um arquivo no input (fireEvent.change: mais confiável que userEvent.upload no jsdom). */
async function escolherArquivo(arquivo: File) {
  const input = (await screen.findByLabelText("Arquivo")) as HTMLInputElement;
  fireEvent.change(input, { target: { files: [arquivo] } });
}

const documentoExame = {
  id: 1,
  titulo: "Hemograma de novembro",
  categoria: "exames",
  mime: "application/pdf",
  tamanho: 1024,
  nome_arquivo: "hemograma.pdf",
  criado_em: "2026-11-25T12:00:00Z",
  consulta: { id: 5, inicio: "2026-11-25T12:00:00Z", status: "realizada" },
};

const paginaCheia: PaginaDocumentos = {
  paciente: { id: 2, nome: "Maria Paciente" },
  itens: [
    documentoExame,
    {
      id: 2,
      titulo: "Receita antiga",
      categoria: "receitas_externas",
      mime: "image/jpeg",
      tamanho: 3 * 1024 * 1024,
      nome_arquivo: "receita.jpg",
      criado_em: "2026-11-20T10:00:00Z",
      consulta: null,
    },
  ],
  total: 2,
  pagina: 1,
  paginas: 1,
};

function rotasDocumentos(pagina: PaginaDocumentos = paginaCheia, respostaEnvio: unknown = documentoExame) {
  const falhou = typeof respostaEnvio === "object" && respostaEnvio !== null && "detail" in respostaEnvio;
  return [
    (url: string) => (url.endsWith("/auth/eu") ? { corpo: PACIENTE } : undefined),
    (url: string) =>
      url.endsWith("/consultas/minhas") ? { corpo: { proximas: [], passadas: [] } } : undefined,
    (url: string, init?: RequestInit) =>
      url.endsWith("/documentos") && init?.method === "POST"
        ? { corpo: respostaEnvio, status: falhou ? 422 : 201 }
        : undefined,
    (url: string) => (url.includes("/documentos/paciente/2") ? { corpo: pagina } : undefined),
    (url: string) =>
      url.includes("/documentos/1/arquivo")
        ? {
            texto: "%PDF-1.4",
            cabecalhos: {
              "Content-Type": "application/pdf",
              "Content-Disposition": 'attachment; filename="hemograma.pdf"',
            },
          }
        : undefined,
  ];
}

function renderizarPaciente() {
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
  return renderizar(<DocumentosPaciente />, { rota: "/documentos", caminho: "/documentos" });
}

test("lista mostra documentos com categoria, tamanho e vínculo com consulta", async () => {
  mockFetch(...rotasDocumentos());
  renderizarPaciente();
  expect(await screen.findByText("Hemograma de novembro")).toBeInTheDocument();
  const lista = screen.getByRole("list");
  expect(within(lista).getByText("Hemograma de novembro")).toBeInTheDocument();
  expect(within(lista).getByText("Exames")).toBeInTheDocument();
  expect(within(lista).getByText("Receita antiga")).toBeInTheDocument();
  expect(within(lista).getByText("Receitas externas")).toBeInTheDocument();
  expect(within(lista).getByText(/1,0 KB/)).toBeInTheDocument();
  expect(within(lista).getByText(/3,0 MB/)).toBeInTheDocument();
  expect(within(lista).getByText(/Consulta de/)).toBeInTheDocument();
});

test("estado vazio orienta o envio", async () => {
  const vazia: PaginaDocumentos = { paciente: { id: 2, nome: "Maria Paciente" }, itens: [], total: 0, pagina: 1, paginas: 1 };
  mockFetch(...rotasDocumentos(vazia));
  renderizarPaciente();
  expect(await screen.findByText("Nenhum documento enviado.")).toBeInTheDocument();
});

test("envio monta FormData sem Content-Type e mostra sucesso", async () => {
  const fetch = mockFetch(...rotasDocumentos());
  renderizarPaciente();
  const arquivo = new File(["%PDF-1.4 conteudo"], "exame.pdf", { type: "application/pdf" });
  await escolherArquivo(arquivo);
  await userEvent.type(screen.getByLabelText(/^Título$/), "Hemograma");
  await userEvent.selectOptions(screen.getByLabelText(/^Categoria$/), "exames");
  await userEvent.click(screen.getByRole("button", { name: "Enviar documento" }));
  expect(await screen.findByRole("status")).toHaveTextContent("Documento enviado com sucesso.");
  const chamada = fetch.mock.calls.find(([, init]) => init?.method === "POST");
  expect(chamada).toBeDefined();
  const [, init] = chamada!;
  const corpo = init!.body as FormData;
  expect(corpo).toBeInstanceOf(FormData);
  expect(corpo.get("titulo")).toBe("Hemograma");
  expect(corpo.get("categoria")).toBe("exames");
  expect(corpo.get("arquivo")).toBe(arquivo);
  expect((init!.headers as Headers).has("Content-Type")).toBe(false);
});

test("validação no cliente impede envio de extensão não permitida", async () => {
  const fetch = mockFetch(...rotasDocumentos());
  renderizarPaciente();
  await escolherArquivo(new File(["texto"], "exame.txt", { type: "text/plain" }));
  await userEvent.click(screen.getByRole("button", { name: "Enviar documento" }));
  expect(await screen.findByText("Formato não permitido. Envie PDF, JPG, JPEG ou PNG.")).toBeInTheDocument();
  expect(fetch.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
});

test("erro da API no envio é exibido", async () => {
  mockFetch(...rotasDocumentos(paginaCheia, { detail: "O arquivo excede o limite de 10 MB." }));
  renderizarPaciente();
  await escolherArquivo(new File(["%PDF-1.4"], "grande.pdf", { type: "application/pdf" }));
  await userEvent.type(screen.getByLabelText(/^Título$/), "Grande");
  await userEvent.click(screen.getByRole("button", { name: "Enviar documento" }));
  expect(await screen.findByText("O arquivo excede o limite de 10 MB.")).toBeInTheDocument();
});

test("filtro por categoria refaz a listagem", async () => {
  const fetch = mockFetch(...rotasDocumentos());
  renderizarPaciente();
  await screen.findByText("Hemograma de novembro");
  await userEvent.selectOptions(screen.getByLabelText("Filtrar por categoria"), "laudos");
  await waitFor(() =>
    expect(
      fetch.mock.calls.some(([url]) => String(url).includes("/documentos/paciente/2") && String(url).includes("categoria=laudos")),
    ).toBe(true),
  );
});

test("download do documento baixa o arquivo com o nome do servidor", async () => {
  URL.createObjectURL = vi.fn(() => "blob:documento");
  URL.revokeObjectURL = vi.fn();
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  const fetch = mockFetch(...rotasDocumentos());
  renderizarPaciente();
  const botoes = await screen.findAllByRole("button", { name: "Baixar" });
  await userEvent.click(botoes[0]);
  await waitFor(() => expect(URL.createObjectURL).toHaveBeenCalled());
  expect(fetch.mock.calls.some(([url]) => String(url).includes("/documentos/1/arquivo"))).toBe(true);
});

// ---------- prontuário do profissional ----------

const paginaProntuario = {
  paciente: { id: 3, nome: "Maria Paciente", cpf: "12345678901" },
  itens: [],
  total: 0,
  pagina: 1,
  paginas: 1,
};

function rotasProntuarioComDocumentos(pagina: PaginaDocumentos) {
  return [
    (url: string) => (url.includes("/prontuario/pacientes/3") ? { corpo: paginaProntuario } : undefined),
    (url: string) => (url.includes("/documentos/paciente/3") ? { corpo: pagina } : undefined),
    (url: string) =>
      url.includes("/documentos/1/arquivo")
        ? {
            texto: "%PDF-1.4",
            cabecalhos: {
              "Content-Type": "application/pdf",
              "Content-Disposition": 'attachment; filename="hemograma.pdf"',
            },
          }
        : undefined,
  ];
}

test("prontuário mostra os documentos autorizados com download", async () => {
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
  URL.createObjectURL = vi.fn(() => "blob:documento");
  URL.revokeObjectURL = vi.fn();
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  const pagina: PaginaDocumentos = {
    paciente: { id: 3, nome: "Maria Paciente" },
    itens: [documentoExame],
    total: 1,
    pagina: 1,
    paginas: 1,
  };
  mockFetch(
    (url) => (url.endsWith("/auth/eu") ? { corpo: PROFISSIONAL_PRONTUARIO } : undefined),
    ...rotasProntuarioComDocumentos(pagina),
  );
  renderizar(<ProntuarioPaciente />, { rota: "/prontuario/pacientes/3", caminho: "/prontuario/pacientes/:pacienteId" });
  expect(await screen.findByText("Hemograma de novembro")).toBeInTheDocument();
  expect(screen.getByText("Exames")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Baixar" }));
  await waitFor(() => expect(URL.createObjectURL).toHaveBeenCalled());
});

test("prontuário sem documentos autorizados mostra estado vazio", async () => {
  localStorage.setItem("marcaconsulta.tokens", JSON.stringify(TOKENS));
  const vazia: PaginaDocumentos = { paciente: { id: 3, nome: "Maria Paciente" }, itens: [], total: 0, pagina: 1, paginas: 1 };
  mockFetch(
    (url) => (url.endsWith("/auth/eu") ? { corpo: PROFISSIONAL_PRONTUARIO } : undefined),
    ...rotasProntuarioComDocumentos(vazia),
  );
  renderizar(<ProntuarioPaciente />, { rota: "/prontuario/pacientes/3", caminho: "/prontuario/pacientes/:pacienteId" });
  expect(await screen.findByText("Nenhum documento disponível para você neste prontuário.")).toBeInTheDocument();
});
