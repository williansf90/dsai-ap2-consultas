import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import AgendaProfissional from "@/features/agenda/AgendaProfissional";
import AnamneseForm from "@/features/anamnese/AnamneseForm";
import AnamneseProfissional from "@/features/anamnese/AnamneseProfissional";
import MinhasConsultas from "@/features/agendamento/MinhasConsultas";
import { mockFetch, renderizar } from "./apoio";

const respostas = {
  queixa_principal: "Dor de cabeça há três dias.",
  sintomas: "Náusea leve.",
  alergias: "",
  medicamentos: "",
  doencas: "",
  cirurgias: "",
  historico_familiar: "",
  habitos: "",
};

const versaoRascunho = {
  id: 11, versao: 1, status: "rascunho", respostas,
  respondido_por: { id: 2, nome: "Maria Paciente" },
  criado_em: "2026-11-25T10:00:00Z", atualizado_em: null, submetida_em: null,
};

const versaoSubmetida = {
  ...versaoRascunho, status: "submetida", submetida_em: "2026-11-25T11:00:00Z",
};

const anamnese = (versao = versaoSubmetida, extra = {}) => ({
  consulta_id: 5, versao_atual: versao.versao, status: versao.status, preenchimento: 25,
  pode_editar: versao.status === "rascunho", pode_submeter: versao.status === "rascunho",
  pode_corrigir: versao.status === "submetida", pode_revisar: false,
  revisada_em: null, revisada_por: null, versoes: [versao], ...extra,
});

const ROTA_PACIENTE = "/minhas-consultas/5/anamnese";

test("formulário do paciente mostra seções e indicador de preenchimento; cria rascunho", async () => {
  const fetch = mockFetch(
    (url) => (url.includes("/anamneses/consulta/5") ? { status: 404, corpo: { detail: "Anamnese não encontrada." } } : undefined),
    (url, init) =>
      url.endsWith("/anamneses") && init?.method === "POST"
        ? { status: 201, corpo: versaoRascunho }
        : undefined,
  );
  renderizar(<AnamneseForm />, { rota: ROTA_PACIENTE, caminho: "/minhas-consultas/:id/anamnese" });
  expect(await screen.findByText("Queixa principal e motivo da consulta")).toBeInTheDocument();
  expect(screen.getByText("Sintomas relatados")).toBeInTheDocument();
  expect(screen.getByText("Alergias conhecidas")).toBeInTheDocument();
  expect(screen.getByText(/autodeclaradas por você/i)).toBeInTheDocument();
  expect(screen.getByText("Preenchimento: 0%")).toBeInTheDocument();
  await userEvent.type(screen.getByLabelText("Queixa principal e motivo da consulta"), "Dor forte.");
  expect(screen.getByText("Preenchimento: 12%")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Salvar rascunho" }));
  await waitFor(() => {
    const post = fetch.mock.calls.find(([, init]) => init?.method === "POST");
    expect(post).toBeTruthy();
    expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({ consulta_id: 5 });
  });
});

test("rascunho existente é atualizado por PUT e a submissão pede confirmação", async () => {
  const fetch = mockFetch(
    (url) => (url.includes("/anamneses/consulta/5") ? { corpo: anamnese(versaoRascunho) } : undefined),
    (url, init) => (url.endsWith("/anamneses/11") && init?.method === "PUT" ? { corpo: versaoRascunho } : undefined),
    (url, init) =>
      url.endsWith("/anamneses/11/submeter") && init?.method === "POST" ? { corpo: versaoSubmetida } : undefined,
  );
  renderizar(<AnamneseForm />, { rota: ROTA_PACIENTE, caminho: "/minhas-consultas/:id/anamnese" });
  expect(await screen.findByDisplayValue("Dor de cabeça há três dias.")).toBeInTheDocument();
  expect(screen.getByText(/versão 1 · Rascunho/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Salvar rascunho" }));
  await waitFor(() => expect(fetch.mock.calls.some(([, init]) => init?.method === "PUT")).toBe(true));
  await userEvent.click(screen.getByRole("button", { name: "Submeter respostas" }));
  expect(await screen.findByText(/Depois de submeter, esta versão fica registrada/)).toBeInTheDocument();
  await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Submeter respostas" }));
  await waitFor(() => expect(fetch.mock.calls.some(([u, init]) => String(u).endsWith("/submeter") && init?.method === "POST")).toBe(true));
});

test("submetida é somente leitura com histórico e correção por nova versão", async () => {
  const fetch = mockFetch(
    (url) => (url.includes("/anamneses/consulta/5") ? { corpo: anamnese(versaoSubmetida) } : undefined),
    (url, init) =>
      url.endsWith("/anamneses/11/versao") && init?.method === "POST"
        ? { status: 201, corpo: { ...versaoRascunho, id: 12, versao: 2 } }
        : undefined,
  );
  renderizar(<AnamneseForm />, { rota: ROTA_PACIENTE, caminho: "/minhas-consultas/:id/anamnese" });
  expect(await screen.findByText(/Anamnese submetida\. Suas respostas foram enviadas/)).toBeInTheDocument();
  const campo = screen.getByLabelText("Queixa principal e motivo da consulta");
  expect(campo).toHaveAttribute("readonly");
  expect(screen.queryByRole("button", { name: "Salvar rascunho" })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Corrigir (nova versão)" }));
  await waitFor(() => expect(fetch.mock.calls.some(([u]) => String(u).endsWith("/versao"))).toBe(true));
});

test("profissional vê aviso de autodeclarado, seções e marca como revisada", async () => {
  const fetch = mockFetch(
    (url) =>
      url.includes("/anamneses/consulta/5")
        ? { corpo: anamnese(versaoSubmetida, { pode_revisar: true }) }
        : undefined,
    (url, init) =>
      url.endsWith("/anamneses/11/revisar") && init?.method === "POST"
        ? {
            corpo: {
              ...versaoSubmetida, revisada_em: "2026-11-25T12:00:00Z",
            },
          }
        : undefined,
  );
  renderizar(<AnamneseProfissional />, {
    rota: "/profissional/consultas/5/anamnese",
    caminho: "/profissional/consultas/:consultaId/anamnese",
  });
  expect(await screen.findByText("Informações autodeclaradas pelo paciente.")).toBeInTheDocument();
  expect(screen.getByText("Dor de cabeça há três dias.")).toBeInTheDocument();
  expect(screen.getAllByText("Não informado.").length).toBeGreaterThan(0); // campos vazios
  await userEvent.click(screen.getByRole("button", { name: "Marcar como revisada" }));
  await waitFor(() => expect(fetch.mock.calls.some(([u, init]) => String(u).endsWith("/revisar") && init?.method === "POST")).toBe(true));
});

test("profissional mostra revisão já registrada e sem botão de revisar", async () => {
  mockFetch((url) =>
    url.includes("/anamneses/consulta/5")
      ? {
          corpo: anamnese(versaoSubmetida, {
            pode_revisar: false,
            revisada_em: "2026-11-25T12:00:00Z",
            revisada_por: { id: 7, nome: "Dr. João Souza" },
          }),
        }
      : undefined,
  );
  renderizar(<AnamneseProfissional />, {
    rota: "/profissional/consultas/5/anamnese",
    caminho: "/profissional/consultas/:consultaId/anamnese",
  });
  expect(await screen.findByText(/revisada por Dr\. João Souza em/)).toBeInTheDocument();
  expect(screen.getByText(/Anamnese revisada em/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Marcar como revisada" })).not.toBeInTheDocument();
});

test("profissional sem versão submetida recebe o erro da API", async () => {
  mockFetch((url) =>
    url.includes("/anamneses/consulta/5") ? { status: 404, corpo: { detail: "Anamnese não encontrada." } } : undefined,
  );
  renderizar(<AnamneseProfissional />, {
    rota: "/profissional/consultas/5/anamnese",
    caminho: "/profissional/consultas/:consultaId/anamnese",
  });
  expect(await screen.findByRole("alert")).toHaveTextContent("Anamnese não encontrada.");
});

const eu = { id: 1, nome: "Dr. João Souza", unidades: [{ id: 5, nome: "Unidade Centro" }] };

test("agenda profissional indica anamnese pendente e preenchida", async () => {
  mockFetch(
    (url) => (url.endsWith("/eu/profissional") ? { corpo: eu } : undefined),
    (url) =>
      url.includes("/profissionais/1/agenda")
        ? {
            corpo: [
              {
                id: 9, inicio: "2026-10-07T12:00:00Z", fim: "2026-10-07T12:30:00Z", status: "confirmada",
                paciente: { id: 2, nome: "Carlos" }, profissional: { id: 1, nome: "Dr. João Souza" },
                unidade: { id: 5, nome: "Unidade Centro", endereco: "" },
                tipo_consulta: { id: 3, nome: "Consulta", duracao_min: 30 }, anamnese: null,
              },
              {
                id: 10, inicio: "2026-10-07T13:00:00Z", fim: "2026-10-07T13:30:00Z", status: "marcada",
                paciente: { id: 3, nome: "Maria" }, profissional: { id: 1, nome: "Dr. João Souza" },
                unidade: { id: 5, nome: "Unidade Centro", endereco: "" },
                tipo_consulta: { id: 3, nome: "Consulta", duracao_min: 30 },
                anamnese: { status: "submetida", versao: 1, preenchimento: 50, revisada: false },
              },
            ],
          }
        : undefined,
  );
  renderizar(<AgendaProfissional />);
  await userEvent.click(await screen.findByRole("tab", { name: "Semana" }));
  fireEvent.change(screen.getByLabelText("Data"), { target: { value: "2026-10-08" } });
  const dia = await screen.findByRole("region", { name: "2026-10-07" });
  expect(await within(dia).findByText("Anamnese pendente")).toBeInTheDocument();
  expect(await within(dia).findByRole("link", { name: /Ver anamnese · não revisada/ })).toHaveAttribute(
    "href",
    "/profissional/consultas/10/anamnese",
  );
});

const consultaMinhas = (extra = {}) => ({
  id: 9, inicio: "2026-11-30T12:00:00Z", fim: "2026-11-30T12:30:00Z", status: "marcada",
  forma_pagamento: "particular", preco_centavos: 25000, remarcacoes: 0,
  paciente: { id: 2, nome: "Maria" }, profissional: { id: 10, nome: "Dr. João Souza" },
  unidade: { id: 5, nome: "Unidade Centro", endereco: "Rua A, 1" },
  tipo_consulta: { id: 3, nome: "Consulta", duracao_min: 30 },
  pode_cancelar: false, pode_remarcar: false, anamnese: null, ...extra,
});

test("Minhas Consultas oferece preencher/continuar/ver anamnese conforme o estado", async () => {
  mockFetch((url) =>
    url.includes("/consultas/minhas")
      ? {
          corpo: {
            proximas: [
              consultaMinhas({ id: 1 }),
              consultaMinhas({ id: 2, anamnese: { status: "rascunho", versao: 1, preenchimento: 10, revisada: false } }),
              consultaMinhas({ id: 3, anamnese: { status: "submetida", versao: 1, preenchimento: 50, revisada: true } }),
            ],
            passadas: [],
          },
        }
      : undefined,
  );
  renderizar(<MinhasConsultas />, { rota: "/minhas-consultas" });
  expect(await screen.findByRole("link", { name: "Preencher anamnese" })).toHaveAttribute(
    "href",
    "/minhas-consultas/1/anamnese",
  );
  expect(screen.getByRole("link", { name: "Continuar anamnese" })).toHaveAttribute("href", "/minhas-consultas/2/anamnese");
  expect(screen.getByRole("link", { name: "Ver anamnese" })).toHaveAttribute("href", "/minhas-consultas/3/anamnese");
  expect(screen.getByText("Anamnese revisada pela equipe")).toBeInTheDocument();
});
