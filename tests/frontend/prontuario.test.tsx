import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import AgendaProfissional from "@/features/agenda/AgendaProfissional";
import ProntuarioPaciente from "@/features/prontuario/ProntuarioPaciente";
import type { ProntuarioPagina } from "@/features/prontuario/tipos";
import { mockFetch, renderizar } from "./apoio";

const eu = { id: 1, nome: "Dr. João Souza", unidades: [{ id: 5, nome: "Unidade Centro" }] };

const pagina: ProntuarioPagina = {
  paciente: { id: 3, nome: "Maria Paciente", cpf: "12345678901" },
  itens: [
    {
      consulta_id: 5,
      inicio: "2026-11-25T12:00:00Z",
      fim: "2026-11-25T12:30:00Z",
      status: "realizada",
      profissional: { id: 1, nome: "Dr. João Souza", registro: "CRM 10000/PA" },
      especialidade: { id: 1, nome: "Cardiologia" },
      unidade: { id: 5, nome: "Unidade Centro" },
      tipo_consulta: { id: 3, nome: "Consulta" },
      anotacao_autorizada: true,
    },
    {
      consulta_id: 3,
      inicio: "2026-11-08T14:00:00Z",
      fim: "2026-11-08T14:30:00Z",
      status: "realizada",
      profissional: { id: 2, nome: "Dra. Bia Beta", registro: "CRM 10001/PA" },
      especialidade: { id: 2, nome: "Dermatologia" },
      unidade: { id: 5, nome: "Unidade Centro" },
      tipo_consulta: { id: 4, nome: "Avaliação" },
      anotacao_autorizada: false,
    },
    {
      consulta_id: 4,
      inicio: "2026-11-12T12:00:00Z",
      fim: "2026-11-12T12:30:00Z",
      status: "faltou",
      profissional: { id: 1, nome: "Dr. João Souza", registro: "CRM 10000/PA" },
      especialidade: { id: 1, nome: "Cardiologia" },
      unidade: { id: 5, nome: "Unidade Centro" },
      tipo_consulta: { id: 3, nome: "Consulta" },
      anotacao_autorizada: true,
    },
  ],
  total: 4,
  pagina: 1,
  paginas: 2,
};

const detalheAutorizado = {
  ...pagina.itens[0],
  anotacao: "Anotação do Dr. João sobre a paciente.",
};

function rotasProntuario(pag: ProntuarioPagina = pagina) {
  return [
    (url: string) =>
      url.includes("/prontuario/pacientes/3") && url.includes("/consultas/5")
        ? { corpo: detalheAutorizado }
        : undefined,
    (url: string) => (url.includes("/prontuario/pacientes/3") ? { corpo: pag } : undefined),
    (url: string) =>
      url.includes("/documentos/paciente/3")
        ? { corpo: { paciente: { id: 3, nome: "Maria Paciente" }, itens: [], total: 0, pagina: 1, paginas: 1 } }
        : undefined,
  ];
}

function renderizarProntuario() {
  return renderizar(<ProntuarioPaciente />, {
    rota: "/prontuario/pacientes/3",
    caminho: "/prontuario/pacientes/:pacienteId",
  });
}

test("linha do tempo mostra paciente, profissional, especialidade, unidade, tipo e status", async () => {
  mockFetch(...rotasProntuario());
  renderizarProntuario();
  expect(await screen.findByText("Maria Paciente")).toBeInTheDocument();
  expect(screen.getByText(/CPF 12345678901/)).toBeInTheDocument();
  expect(screen.getAllByText("Dr. João Souza")).toHaveLength(2);
  expect(screen.getAllByText(/CRM 10000\/PA · Cardiologia · Unidade Centro · Consulta/)).toHaveLength(2);
  expect(screen.getByText(/CRM 10001\/PA · Dermatologia · Unidade Centro · Avaliação/)).toBeInTheDocument();
  expect(screen.getAllByText("Realizada")).toHaveLength(2);
  expect(screen.getByText("Faltou")).toBeInTheDocument();
  expect(screen.getByText(/4 atendimento\(s\) — página 1 de 2/)).toBeInTheDocument();
});

test("detalhe busca a anotação apenas quando autorizada; sem autorização mostra acesso negado", async () => {
  const fetch = mockFetch(...rotasProntuario());
  renderizarProntuario();
  await screen.findByText("Maria Paciente");
  // autorizado: chama o detalhe e mostra a anotação
  const cardJoao = screen.getAllByText("Dr. João Souza")[0].closest("li")!;
  await userEvent.click(within(cardJoao).getByRole("button", { name: "Ver detalhes" }));
  expect(await screen.findByText(/Anotação do Dr\. João sobre a paciente\./)).toBeInTheDocument();
  // não autorizado: mostra a negação sem chamar a API do detalhe
  const cardBia = screen.getByText("Dra. Bia Beta").closest("li")!;
  await userEvent.click(within(cardBia).getByRole("button", { name: "Ver detalhes" }));
  expect(await screen.findByText("Você não tem acesso à anotação deste atendimento.")).toBeInTheDocument();
  const urls = fetch.mock.calls.map((c) => String(c[0]));
  expect(urls.some((u) => u.includes("/consultas/5"))).toBe(true);
  expect(urls.some((u) => u.includes("/consultas/3"))).toBe(false);
  // consulta que não é realizada não oferece detalhes
  const cardFalta = screen.getByText("Faltou").closest("li")!;
  expect(within(cardFalta).queryByRole("button", { name: "Ver detalhes" })).not.toBeInTheDocument();
});

test("filtros por período vão para a API e voltam à primeira página", async () => {
  const fetch = mockFetch(...rotasProntuario());
  renderizarProntuario();
  await screen.findByText("Maria Paciente");
  fireEvent.change(screen.getByLabelText("Data inicial"), { target: { value: "2026-11-01" } });
  fireEvent.change(screen.getByLabelText("Data final"), { target: { value: "2026-11-10" } });
  const urls = fetch.mock.calls.map((c) => String(c[0]));
  const ultima = urls.filter((u) => u.includes("/prontuario/pacientes/3?")).at(-1) ?? "";
  expect(ultima).toContain("data_inicio=2026-11-01");
  expect(ultima).toContain("data_fim=2026-11-10");
  expect(ultima).toContain("pagina=1");
});

test("paginação busca a próxima página", async () => {
  const fetch = mockFetch(...rotasProntuario());
  renderizarProntuario();
  await userEvent.click(await screen.findByRole("button", { name: "Próxima" }));
  const urls = fetch.mock.calls.map((c) => String(c[0]));
  expect(urls.some((u) => u.includes("/prontuario/pacientes/3?") && u.includes("pagina=2"))).toBe(true);
});

test("estado vazio quando não há atendimentos", async () => {
  mockFetch(...rotasProntuario({ ...pagina, itens: [], total: 0, paginas: 1 }));
  renderizarProntuario();
  expect(await screen.findByText("Nenhum atendimento neste histórico.")).toBeInTheDocument();
});

test("acesso negado e erro mostram mensagem", async () => {
  mockFetch(
    (url: string) =>
      url.includes("/prontuario/pacientes/3")
        ? { status: 403, corpo: { detail: "Seu perfil não tem permissão para esta ação." } }
        : undefined,
    (url: string) =>
      url.includes("/documentos/paciente/3")
        ? { corpo: { paciente: { id: 3, nome: "Maria Paciente" }, itens: [], total: 0, pagina: 1, paginas: 1 } }
        : undefined,
  );
  renderizarProntuario();
  const alerta = await screen.findByRole("alert");
  expect(alerta).toHaveTextContent("Seu perfil não tem permissão para esta ação.");
});

test("agenda profissional tem o atalho Ver prontuário por consulta", async () => {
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
                tipo_consulta: { id: 3, nome: "Consulta", duracao_min: 30 },
              },
            ],
          }
        : undefined,
  );
  renderizar(<AgendaProfissional />);
  await userEvent.click(await screen.findByRole("tab", { name: "Semana" }));
  fireEvent.change(screen.getByLabelText("Data"), { target: { value: "2026-10-08" } });
  const quarta = await screen.findByRole("region", { name: "2026-10-07" });
  const atalho = await within(quarta).findByRole("link", { name: "Ver prontuário" });
  expect(atalho).toHaveAttribute("href", "/prontuario/pacientes/2");
});
