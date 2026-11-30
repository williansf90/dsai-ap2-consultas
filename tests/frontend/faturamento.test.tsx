import { screen, waitFor, within, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import Faturamento from "@/features/faturamento/Faturamento";
import { mockFetch, renderizar } from "./apoio";

const UNIDADES = [{ id: 3, nome: "Unidade Centro" }];

const TABELA = {
  id: 1,
  unidade_id: null,
  convenio_id: 10,
  plano_id: 20,
  nome: "Tabela Unimed 2026",
  versao: "1.0",
  vigencia_inicial: "2026-01-01",
  vigencia_final: null,
  ativo: true,
  criado_em: "2026-01-01T00:00:00Z",
  atualizado_em: "2026-01-01T00:00:00Z",
  itens: [],
};

const TUSS_ITEM = {
  id: 100,
  codigo_tuss: "40101019",
  descricao: "Consulta médica",
  grupo: "01",
  subgrupo: "01",
  versao_origem: "202609",
  vigencia_inicial: "2026-01-01",
  vigencia_final: null,
  status: "ativo",
  criado_em: "2026-01-01T00:00:00Z",
};

const AUTORIZACAO = {
  id: 1,
  unidade_id: null,
  convenio_id: 10,
  plano_id: null,
  carteirinha_id: null,
  paciente_id: 5,
  profissional_solicitante_id: null,
  profissional_executante_id: null,
  consulta_id: null,
  numero_solicitacao: "SOL-0001",
  status: "rascunho",
  protocolo: null,
  prazo_resposta: null,
  resposta_em: null,
  cancelado_em: null,
  expirado_em: null,
  criado_em: "2026-01-01T00:00:00Z",
  atualizado_em: "2026-01-01T00:00:00Z",
  itens: [],
};

const GUIA = {
  id: 1,
  unidade_id: null,
  convenio_id: 10,
  plano_id: null,
  carteirinha_id: null,
  paciente_id: 5,
  profissional_solicitante_id: null,
  profissional_executante_id: null,
  consulta_id: null,
  autorizacao_id: null,
  numero_guia: "GUIA-0001",
  tipo_guia: "consulta",
  data_atendimento: "2026-01-15",
  data_emissao: "2026-01-15",
  situacao: "aberta",
  valor_bruto_centavos: 20000,
  valor_aprovado_centavos: 0,
  valor_glosado_centavos: 0,
  cancelado_em: null,
  cancelado_por_id: null,
  motivo_cancelamento: null,
  criado_em: "2026-01-15T00:00:00Z",
  atualizado_em: "2026-01-15T00:00:00Z",
  itens: [],
  lotes: [],
};

const LOTE = {
  id: 1,
  convenio_id: 10,
  unidade_id: null,
  numero_lote: "LOTE-2026-01",
  competencia: "2026-01",
  status: "aberto",
  total_guias: 0,
  total_itens: 0,
  valor_bruto_centavos: 0,
  valor_aprovado_centavos: 0,
  valor_glosado_centavos: 0,
  tiss_versao: null,
  arquivo_transmissao: null,
  hash_arquivo: null,
  protocolo_envio: null,
  data_envio: null,
  data_retorno: null,
  aceite_em: null,
  rejeicao_motivo: null,
  fechado_em: null,
  reaberto_em: null,
  criado_em: "2026-01-15T00:00:00Z",
  atualizado_em: "2026-01-15T00:00:00Z",
  guias: [],
};

const GLOSA = {
  id: 1,
  unidade_id: null,
  guia_id: 1,
  item_guia_id: null,
  lote_id: null,
  tipo_glosa: "parcial",
  valor_apresentado_centavos: 20000,
  valor_aprovado_centavos: 0,
  valor_glosado_centavos: 5000,
  codigo_motivo: "GL01",
  descricao_motivo: "Procedimento não coberto",
  responsabilidade: "externa",
  responsavel_analise_id: null,
  data_recebimento: "2026-02-01",
  prazo_contestacao: null,
  status: "recebida",
  decisao: null,
  observacoes: null,
  criado_em: "2026-02-01T00:00:00Z",
  atualizado_em: "2026-02-01T00:00:00Z",
};

const RECURSO = {
  id: 1,
  unidade_id: null,
  glosa_id: 1,
  guia_id: 1,
  lote_id: null,
  protocolo: "PROT-001",
  destinatario: "Unimed",
  data_envio: null,
  fundamentacao: "O procedimento está coberto pelo contrato",
  valor_solicitado_centavos: 5000,
  valor_recuperado_centavos: 0,
  saldo_glosado_centavos: 5000,
  status: "preparado",
  decisao: null,
  data_decisao: null,
  responsavel_id: null,
  criado_em: "2026-02-10T00:00:00Z",
  atualizado_em: "2026-02-10T00:00:00Z",
  anexos: [],
};

const RECEBIMENTO = {
  id: 1,
  lote_id: 1,
  demonstrativo_id: "DEMO-001",
  valor_recebido_centavos: 15000,
  data_recebimento: "2026-02-15",
  data_prevista: null,
  status: "pendente",
  diferenca_centavos: 5000,
  observacoes: null,
  criado_em: "2026-02-15T00:00:00Z",
  atualizado_em: "2026-02-15T00:00:00Z",
};

function mockTodasListas(comSobrePOST?: (url: string, init?: RequestInit) => { status: number; corpo: unknown } | undefined) {
  return mockFetch(
    (url) => (url.endsWith("/unidades?pagina=1&ordem=nome") ? { corpo: UNIDADES } : undefined),
    (url) => (url.includes("/faturamento/tabelas-honorario") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/catalogo-tuss") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/autorizacoes") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/guias") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/lotes") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/glosas") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/recursos") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/recebimentos") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    comSobrePOST ?? (() => undefined),
  );
}

test("lista unidades, tabelas de honorarios, catalogo TUSS e todas as secoes", async () => {
  mockFetch(
    (url) => (url.endsWith("/unidades?pagina=1&ordem=nome") ? { corpo: UNIDADES } : undefined),
    (url) => (url.includes("/faturamento/tabelas-honorario") ? { corpo: { itens: [TABELA], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/catalogo-tuss") ? { corpo: { itens: [TUSS_ITEM], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/autorizacoes") ? { corpo: { itens: [AUTORIZACAO], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/guias") ? { corpo: { itens: [GUIA], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/lotes") ? { corpo: { itens: [LOTE], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/glosas") ? { corpo: { itens: [GLOSA], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/recursos") ? { corpo: { itens: [RECURSO], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/recebimentos") ? { corpo: { itens: [RECEBIMENTO], total: 1, pagina: 1, paginas: 1 } } : undefined),
  );
  renderizar(<Faturamento />);
  expect(await screen.findAllByText("Unidade Centro")).toHaveLength(3);
  expect(await screen.findByText("Tabela Unimed 2026")).toBeInTheDocument();
  expect(await screen.findByText("40101019")).toBeInTheDocument();
  expect(await screen.findByText("Consulta médica")).toBeInTheDocument();
  expect(await screen.findByText("SOL-0001")).toBeInTheDocument();
  expect(await screen.findByText("GUIA-0001")).toBeInTheDocument();
  expect(await screen.findByText("LOTE-2026-01")).toBeInTheDocument();
  expect(await screen.findByText(/GL01/)).toBeInTheDocument();
});

function selecionarConvenio(secaoTitulo: string, opcao: string) {
  const secao = screen.getByText(secaoTitulo).closest("article");
  expect(secao).not.toBeNull();
  return userEvent.selectOptions(within(secao).getByLabelText("Convênio"), opcao);
}

function preencherItensJSON(secaoTitulo: string, valor: string) {
  const secao = screen.getByText(secaoTitulo).closest("article");
  expect(secao).not.toBeNull();
  const textarea = within(secao).getByLabelText("Itens (JSON)");
  fireEvent.change(textarea, { target: { value: valor } });
}

function preencherCampoNaSecao(secaoTitulo: string, label: string, valor: string, ehData = false) {
  const secao = screen.getByText(secaoTitulo).closest("article");
  expect(secao).not.toBeNull();
  const input = within(secao).getByLabelText(label);
  return userEvent.type(input, valor, ehData ? { skipAutoAccept: true } : undefined);
}

test("cadastra tabela de honorarios", async () => {
  const fetch = mockTodasListas((url, init) =>
    url.includes("/faturamento/tabelas-honorario") && init?.method === "POST"
      ? { status: 201, corpo: TABELA }
      : undefined,
  );
  renderizar(<Faturamento />);
  const inputNome = screen.getByLabelText("Nome da tabela");
  await userEvent.clear(inputNome);
  await userEvent.type(inputNome, "Tabela Teste");
  await selecionarConvenio("Tabelas de honorários", "Unidade Centro");
  await preencherCampoNaSecao("Tabelas de honorários", "Vigência inicial", "2026-01-01", true);
  await userEvent.click(screen.getByRole("button", { name: "Cadastrar tabela de honorários" }));
  await waitFor(() => {
    const post = fetch.mock.calls.find(([, init]) => init?.method === "POST" && String(init?.body).includes("Tabela Teste"));
    expect(post).toBeTruthy();
  });
});

test("cadastra autorizacao com itens", async () => {
  const fetch = mockTodasListas((url, init) =>
    url.includes("/faturamento/autorizacoes") && init?.method === "POST"
      ? { status: 201, corpo: AUTORIZACAO }
      : undefined,
  );
  renderizar(<Faturamento />);
  await userEvent.type(screen.getByLabelText("Número da solicitação"), "SOL-999");
  await selecionarConvenio("Autorizações", "Unidade Centro");
  await userEvent.type(screen.getByLabelText("Paciente (id)"), "5");
  preencherItensJSON("Autorizações", JSON.stringify([{ codigo_tuss: "40101019", descricao: "Consulta", quantidade: 1, valor_solicitado_centavos: 20000 }]));
  await userEvent.click(screen.getByRole("button", { name: "Criar autorização" }));
  await waitFor(() => {
    const post = fetch.mock.calls.find(([, init]) => init?.method === "POST" && String(init?.body).includes("SOL-999"));
    expect(post).toBeTruthy();
  });
});

test("cadastra guia", async () => {
  const fetch = mockTodasListas((url, init) =>
    url.includes("/faturamento/guias") && init?.method === "POST"
      ? { status: 201, corpo: GUIA }
      : undefined,
  );
  renderizar(<Faturamento />);
  await userEvent.type(screen.getByLabelText("Número da guia"), "GUIA-999");
  await userEvent.type(screen.getByLabelText("Paciente (id)"), "5");
  await userEvent.type(screen.getByLabelText("Data atendimento"), "2026-01-15", { skipAutoAccept: true });
  await userEvent.type(screen.getByLabelText("Data emissão"), "2026-01-15", { skipAutoAccept: true });
  preencherItensJSON("Guias de faturamento", JSON.stringify([{ codigo_tuss: "40101019", descricao: "Consulta", quantidade: 1, valor_unitario_centavos: 20000, valor_total_centavos: 20000 }]));
  await userEvent.click(screen.getByRole("button", { name: "Gerar guia" }));
  await waitFor(() => {
    const post = fetch.mock.calls.find(([, init]) => init?.method === "POST" && String(init?.body).includes("GUIA-999"));
    expect(post).toBeTruthy();
  });
});

test("cadastra lote", async () => {
  const fetch = mockTodasListas((url, init) =>
    url.includes("/faturamento/lotes") && init?.method === "POST"
      ? { status: 201, corpo: LOTE }
      : undefined,
  );
  renderizar(<Faturamento />);
  await userEvent.type(screen.getByLabelText("Número do lote"), "LOTE-999");
  await userEvent.type(screen.getByLabelText("Competência (YYYY-MM)"), "2026-02");
  await selecionarConvenio("Lotes de faturamento", "Unidade Centro");
  await userEvent.click(screen.getByRole("button", { name: "Criar lote" }));
  await waitFor(() => {
    const post = fetch.mock.calls.find(([, init]) => init?.method === "POST" && String(init?.body).includes("LOTE-999"));
    expect(post).toBeTruthy();
  });
});

test("registra glosa", async () => {
  const fetch = mockTodasListas((url, init) =>
    url.includes("/faturamento/glosas") && init?.method === "POST"
      ? { status: 201, corpo: GLOSA }
      : undefined,
  );
  renderizar(<Faturamento />);
  await preencherCampoNaSecao("Glosas", "Guia (id)", "1");
  await preencherCampoNaSecao("Glosas", "Valor apresentado (centavos)", "20000");
  await preencherCampoNaSecao("Glosas", "Valor glosado (centavos)", "5000");
  await preencherCampoNaSecao("Glosas", "Código do motivo", "GL01");
  await preencherCampoNaSecao("Glosas", "Descrição do motivo", "Procedimento não coberto");
  await preencherCampoNaSecao("Glosas", "Data recebimento", "2026-02-01", true);
  await userEvent.click(screen.getByRole("button", { name: "Registrar glosa" }));
  await waitFor(() => {
    const post = fetch.mock.calls.find(([, init]) => init?.method === "POST" && String(init?.body).includes("GL01"));
    expect(post).toBeTruthy();
  });
});

test("abre formulário de recurso a partir de uma glosa", async () => {
  mockFetch(
    (url) => (url.endsWith("/unidades?pagina=1&ordem=nome") ? { corpo: UNIDADES } : undefined),
    (url) => (url.includes("/faturamento/tabelas-honorario") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/catalogo-tuss") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/autorizacoes") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/guias") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/lotes") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/glosas") ? { corpo: { itens: [GLOSA], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/recursos") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/recebimentos") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
  );
  renderizar(<Faturamento />);
  expect(await screen.findByText(/GL01/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Criar recurso" }));
  expect(await screen.findByText("Recurso — glosa #1")).toBeInTheDocument();
});

test("cadastra recurso", async () => {
  const fetch = mockFetch(
    (url) => (url.endsWith("/unidades?pagina=1&ordem=nome") ? { corpo: UNIDADES } : undefined),
    (url) => (url.includes("/faturamento/tabelas-honorario") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/catalogo-tuss") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/autorizacoes") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/guias") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/lotes") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
    (url) => (url.includes("/faturamento/glosas") ? { corpo: { itens: [GLOSA], total: 1, pagina: 1, paginas: 1 } } : undefined),
    (url, init) =>
      url.includes("/faturamento/recursos") && init?.method === "POST"
        ? { status: 201, corpo: RECURSO }
        : undefined,
    (url) => (url.includes("/faturamento/recebimentos") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined),
  );
  renderizar(<Faturamento />);
  await screen.findByText(/GL01/);
  await userEvent.click(screen.getByRole("button", { name: "Criar recurso" }));
  const formSecao = screen.getByText("Recurso — glosa #1").closest("article");
  expect(formSecao).not.toBeNull();
  const form = formSecao.querySelector("form");
  expect(form).not.toBeNull();
  fireEvent.change(within(formSecao).getByLabelText("Valor solicitado (centavos)"), { target: { value: "5000" } });
  fireEvent.change(within(formSecao).getByLabelText("Protocolo"), { target: { value: "PROT-999" } });
  fireEvent.change(within(formSecao).getByLabelText("Destinatário"), { target: { value: "Unimed" } });
  fireEvent.change(within(formSecao).getByLabelText("Fundamentação"), { target: { value: "Procedimento coberto" } });
  await userEvent.click(within(formSecao).getByRole("button", { name: "Criar recurso" }));
  await waitFor(() => {
    const post = fetch.mock.calls.find(([, init]) => init?.method === "POST" && String(init?.body).includes("PROT-999"));
    expect(post).toBeTruthy();
  });
});

test("registra recebimento", async () => {
  const fetch = mockTodasListas((url, init) =>
    url.includes("/faturamento/recebimentos") && init?.method === "POST"
      ? { status: 201, corpo: RECEBIMENTO }
      : undefined,
  );
  renderizar(<Faturamento />);
  await preencherCampoNaSecao("Recebimentos (conciliação)", "Lote (id)", "1");
  await preencherCampoNaSecao("Recebimentos (conciliação)", "Valor recebido (centavos)", "15000");
  await preencherCampoNaSecao("Recebimentos (conciliação)", "Data recebimento", "2026-02-15", true);
  await userEvent.click(screen.getByRole("button", { name: "Registrar recebimento" }));
  await waitFor(() => {
    const post = fetch.mock.calls.find(([, init]) => init?.method === "POST" && String(init?.body).includes("15000"));
    expect(post).toBeTruthy();
  });
});

test("estado vazio quando nao ha registros", async () => {
  mockTodasListas();
  renderizar(<Faturamento />);
  expect(await screen.findByText("Nenhuma tabela de honorários cadastrada.")).toBeInTheDocument();
  expect(await screen.findByText("Nenhum procedimento TUSS encontrado.")).toBeInTheDocument();
  expect(await screen.findByText("Nenhuma autorização cadastrada.")).toBeInTheDocument();
  expect(await screen.findByText("Nenhuma guia cadastrada.")).toBeInTheDocument();
  expect(await screen.findByText("Nenhum lote cadastrado.")).toBeInTheDocument();
  expect(await screen.findByText("Nenhuma glosa registrada.")).toBeInTheDocument();
  expect(await screen.findByText("Nenhum recurso cadastrado.")).toBeInTheDocument();
  expect(await screen.findByText("Nenhum recebimento registrado.")).toBeInTheDocument();
});
