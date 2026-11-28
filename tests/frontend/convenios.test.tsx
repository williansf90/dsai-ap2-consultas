import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import AdminConvenios from "@/features/convenios/AdminConvenios";
import CaixaDoDia from "@/features/convenios/CaixaDoDia";
import MeusConvenios from "@/features/convenios/MeusConvenios";
import { mockFetch, renderizar } from "./apoio";

const CONVENIO = {
  id: 1, nome: "Unimed", codigo_ans: "012345", ativo: true, planos: [], unidades: [], profissionais: [],
};

const CONVENIO_DETALHE = {
  ...CONVENIO,
  planos: [{ id: 7, convenio_id: 1, nome: "Essencial", ativo: true }],
  unidades: [{ id: 3, nome: "Unidade Centro" }],
  profissionais: [{ id: 9, nome: "Dr. João Souza" }],
};

const CARTEIRINHA = {
  id: 1, numero: "10000000001", validade: "2026-12-31", ativa: true,
  convenio: { id: 1, nome: "Unimed", codigo_ans: "012345", ativo: true },
  plano: { id: 7, convenio_id: 1, nome: "Essencial", ativo: true },
};

test("admin lista e cadastra convênio com ANS", async () => {
  const fetch = mockFetch(
    (url) => (url.includes("/convenios?") ? { corpo: { itens: [CONVENIO], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url, init) => (url.endsWith("/convenios") && init?.method === "POST" ? { status: 201, corpo: CONVENIO } : undefined),
  );
  renderizar(<AdminConvenios />);
  expect(await screen.findByText("Unimed")).toBeInTheDocument();
  await userEvent.type(screen.getByLabelText("Nome"), "Hapvida");
  await userEvent.type(screen.getByLabelText("Código ANS (6 dígitos)"), "654321");
  await userEvent.click(screen.getByRole("button", { name: "Cadastrar convênio" }));
  await waitFor(() => {
    const post = fetch.mock.calls.find(([, init]) => init?.method === "POST");
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ nome: "Hapvida", codigo_ans: "654321" });
  });
});

test("gerenciar convênio lista planos, unidades e profissionais e adiciona plano", async () => {
  const fetch = mockFetch(
    (url) => (url.includes("/convenios?") ? { corpo: { itens: [CONVENIO], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.endsWith("/convenios/1") ? { corpo: CONVENIO_DETALHE } : undefined),
    (url) => (url.includes("/unidades?") ? { corpo: { itens: [{ id: 4, nome: "Unidade B" }], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/profissionais?") ? { corpo: { itens: [{ id: 8, nome: "Dra. Ana" }], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url, init) => (url.endsWith("/convenios/1/planos") && init?.method === "POST" ? { status: 201, corpo: {} } : undefined),
  );
  renderizar(<AdminConvenios />);
  await userEvent.click(await screen.findByRole("button", { name: "Gerenciar" }));
  expect(await screen.findByText("Essencial")).toBeInTheDocument();
  expect(screen.getByText("Unidade Centro")).toBeInTheDocument();
  expect(screen.getByText("Dr. João Souza")).toBeInTheDocument();
  await userEvent.type(screen.getByLabelText("Nome do plano"), "Premium");
  await userEvent.click(screen.getByRole("button", { name: "Adicionar plano" }));
  await waitFor(() => {
    const post = fetch.mock.calls.find(([u, init]) => init?.method === "POST" && String(u).endsWith("/convenios/1/planos"));
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ nome: "Premium" });
  });
});

test("paciente lista carteirinhas e cadastra nova", async () => {
  const fetch = mockFetch(
    (url) => (url.endsWith("/carteirinhas") ? { corpo: [CARTEIRINHA] } : undefined),
    (url) => (url.includes("/convenios?") ? { corpo: { itens: [CONVENIO], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.endsWith("/convenios/1") ? { corpo: CONVENIO_DETALHE } : undefined),
    (url, init) => (url.endsWith("/carteirinhas") && init?.method === "POST" ? { status: 201, corpo: CARTEIRINHA } : undefined),
  );
  renderizar(<MeusConvenios />);
  expect(await screen.findByText("Unimed")).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText("Convênio"), "1");
  await userEvent.selectOptions(await screen.findByLabelText("Plano"), "7");
  await userEvent.type(screen.getByLabelText("Número"), "10000000002");
  await userEvent.type(screen.getByLabelText("Validade"), "2026-12-31");
  await userEvent.click(screen.getByRole("button", { name: "Cadastrar carteirinha" }));
  await waitFor(() => {
    const post = fetch.mock.calls.find(([, init]) => init?.method === "POST" && String(init?.body).includes("plano_id"));
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({
      convenio_id: 1, plano_id: 7, numero: "10000000002", validade: "2026-12-31",
    });
  });
});

test("paciente sem carteirinhas vê estado vazio", async () => {
  mockFetch(
    (url) => (url.endsWith("/carteirinhas") ? { corpo: [] } : undefined),
    (url) => (url.includes("/convenios?") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
  );
  renderizar(<MeusConvenios />);
  expect(await screen.findByText("Você ainda não cadastrou nenhuma carteirinha.")).toBeInTheDocument();
});

test("caixa do dia mostra totais e pendentes e confirma pix", async () => {
  const fetch = mockFetch(
    (url) => (url.endsWith("/fila/unidades") ? { corpo: [{ id: 3, nome: "Unidade Centro", endereco: "Rua A" }] } : undefined),
    (url) =>
      url.includes("/pagamentos/caixa")
        ? {
            corpo: {
              totais: { cartao: 25000, pix: 0, dinheiro: 0 },
              pendentes: [
                { pagamento_id: 5, consulta_id: 2, forma: "pix", valor_centavos: 18000, codigo_pix: "00020126abc",
                  paciente: "Maria Silva", inicio: "2026-10-12T12:00:00Z" },
              ],
            },
          }
        : undefined,
    (url, init) => (url.endsWith("/pagamentos/5/confirmar") && init?.method === "POST" ? { corpo: {} } : undefined),
  );
  renderizar(<CaixaDoDia />);
  await screen.findByRole("option", { name: "Unidade Centro" });
  await userEvent.selectOptions(screen.getByLabelText("Unidade"), "3");
  expect(await screen.findByText("Maria Silva")).toBeInTheDocument();
  expect(screen.getByText(/00020126abc/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Confirmar recebimento" }));
  await waitFor(() => {
    expect(fetch.mock.calls.some(([u, init]) => String(u).endsWith("/pagamentos/5/confirmar") && init?.method === "POST")).toBe(true);
  });
});

test("caixa do dia sem unidade selecionada mostra estado vazio", async () => {
  mockFetch((url) => (url.endsWith("/fila/unidades") ? { corpo: [{ id: 3, nome: "Unidade Centro", endereco: "Rua A" }] } : undefined));
  renderizar(<CaixaDoDia />);
  expect(await screen.findByText("Escolha uma unidade para ver o caixa do dia.")).toBeInTheDocument();
});

test("erro de pagamento pendente de outra unidade aparece na caixa", async () => {
  mockFetch(
    (url) => (url.endsWith("/fila/unidades") ? { corpo: [{ id: 3, nome: "Unidade Centro", endereco: "Rua A" }] } : undefined),
    (url) => (url.includes("/pagamentos/caixa") ? { status: 403, corpo: { detail: "Você não tem acesso a esta unidade." } } : undefined),
  );
  renderizar(<CaixaDoDia />);
  await screen.findByRole("option", { name: "Unidade Centro" });
  await userEvent.selectOptions(screen.getByLabelText("Unidade"), "3");
  expect(await screen.findByRole("alert")).toHaveTextContent("Você não tem acesso a esta unidade.");
});

test("AdminConvenios mantém tabela acessível com cabeçalhos", async () => {
  mockFetch(
    (url) => (url.includes("/convenios?") ? { corpo: { itens: [CONVENIO], total: 1, pagina: 1, paginas: 1 } } : undefined),
  );
  renderizar(<AdminConvenios />);
  const tabela = await screen.findByRole("table");
  expect(within(tabela).getByRole("columnheader", { name: "ANS" })).toBeInTheDocument();
});
