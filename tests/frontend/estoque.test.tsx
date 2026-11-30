import { screen, within, waitFor, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { mockFetch, renderizar } from "./apoio";
import DashboardEstoque from "@/features/estoque/DashboardEstoque";
import AdminProdutos from "@/features/estoque/AdminProdutos";
import AdminFornecedores from "@/features/estoque/AdminFornecedores";
import SaldosEstoque from "@/features/estoque/SaldosEstoque";
import AdminLotes from "@/features/estoque/AdminLotes";
import MovimentacoesEstoque from "@/features/estoque/MovimentacoesEstoque";
import RequisicoesCompra from "@/features/estoque/RequisicoesCompra";
import PedidosCompra from "@/features/estoque/PedidosCompra";
import RecebimentosCompra from "@/features/estoque/RecebimentosCompra";
import TransferenciasEstoque from "@/features/estoque/TransferenciasEstoque";
import InventariosEstoque from "@/features/estoque/InventariosEstoque";
import KitsEstoque from "@/features/estoque/KitsEstoque";
import ConsumoClinico from "@/features/estoque/ConsumoClinico";
import RelatoriosEstoque from "@/features/estoque/RelatoriosEstoque";

function urlsDe(fetch: ReturnType<typeof mockFetch>) {
  return fetch.mock.calls.map((c) => String(c[0]));
}

function postPara(fetch: ReturnType<typeof mockFetch>, caminho: string) {
  return fetch.mock.calls.find(([url, init]) => init?.method === "POST" && String(url).includes(caminho));
}

async function preencher(label: string, valor: string) {
  const input = screen.getByLabelText(label);
  await userEvent.clear(input);
  await userEvent.type(input, valor);
}

function clicarSubmit(nome: string) {
  const botao = screen.getByRole("button", { name: nome });
  fireEvent.submit(botao.closest("form")!);
}

test("cadastro de produto envia os dados para a API", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/estoque/produtos") && init?.method === "POST"
        ? { status: 201, corpo: { id: 1, codigo_interno: "INS-001", nome: "Seringa descartável", ativo: true } }
        : undefined,
    (url) =>
      url.includes("/estoque/produtos?") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined,
  );
  renderizar(<AdminProdutos />);
  await preencher("Código interno", "INS-001");
  await preencher("Nome", "Seringa descartável");
  clicarSubmit("Cadastrar produto");
  await waitFor(() => expect(postPara(fetch, "/estoque/produtos")).toBeTruthy());
  const post = postPara(fetch, "/estoque/produtos");
  const corpo = JSON.parse(String(post?.[1]?.body));
  expect(corpo).toMatchObject({ codigo_interno: "INS-001", nome: "Seringa descartável" });
});

test("listagem de produtos manda filtro, ordem e página para a API", async () => {
  const fetch = mockFetch(
    (url) =>
      url.includes("/estoque/produtos?")
        ? { corpo: { itens: [{ id: 1, codigo_interno: "INS-001", nome: "Seringa", categoria_nome: "—", unidade_medida: "un", estoque_minimo: 10, ativo: true }], total: 25, pagina: 1, paginas: 2 } }
        : undefined,
  );
  renderizar(<AdminProdutos />);
  await preencher("Filtrar", "seringa");
  await userEvent.selectOptions(screen.getByLabelText("Ordenar"), "-nome");
  await userEvent.click(screen.getByRole("button", { name: "Próxima" }));
  const urls = urlsDe(fetch);
  expect(urls.some((u) => u.includes("pagina=2") && u.includes("ordem=-nome") && u.includes("q=seringa"))).toBe(true);
});

test("desativar produto chama o endpoint e mostra confirmação", async () => {
  const produto = { id: 1, codigo_interno: "INS-001", nome: "Seringa", categoria_nome: "—", unidade_medida: "un", estoque_minimo: 10, ativo: true };
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/estoque/produtos/1/desativar") && init?.method === "POST"
        ? { status: 200, corpo: { ...produto, ativo: false } }
        : undefined,
    (url) =>
      url.includes("/estoque/produtos?") ? { corpo: { itens: [produto], total: 1, pagina: 1, paginas: 1 } } : undefined,
  );
  renderizar(<AdminProdutos />);
  await userEvent.click(await screen.findByRole("button", { name: "Desativar" }));
  const dialogo = await screen.findByRole("dialog", { name: "Desativar produto" });
  await userEvent.click(within(dialogo).getByRole("button", { name: "Confirmar desativação" }));
  const post = postPara(fetch, "/desativar");
  expect(post).toBeTruthy();
});

test("cadastro de fornecedor envia dados para a API", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/estoque/fornecedores") && init?.method === "POST"
        ? { status: 201, corpo: { id: 1, razao_social: "Fornecedor Ltda", cnpj: "12.345.678/0001-90", ativo: true } }
        : undefined,
    (url) =>
      url.includes("/estoque/fornecedores?") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined,
  );
  renderizar(<AdminFornecedores />);
  await preencher("Razão social", "Fornecedor Ltda");
  await preencher("CNPJ", "12.345.678/0001-90");
  clicarSubmit("Cadastrar fornecedor");
  await waitFor(() => expect(postPara(fetch, "/estoque/fornecedores")).toBeTruthy());
  const post = postPara(fetch, "/estoque/fornecedores");
  const corpo = JSON.parse(String(post?.[1]?.body));
  expect(corpo).toMatchObject({ razao_social: "Fornecedor Ltda", cnpj: "12.345.678/0001-90" });
});

test("saldos lista por produto e lote", async () => {
  const fetch = mockFetch(
    (url) =>
      url.includes("/estoque/saldos/produto")
        ? { corpo: [{ produto_id: 1, produto_nome: "Seringa", codigo_interno: "INS-001", unidade_id: 1, unidade_nome: "Centro", saldo_disponivel: 50, saldo_reservado: 0, saldo_em_transito: 0, estoque_minimo: 10, ponto_reposicao: 20 }] }
        : undefined,
    (url) =>
      url.includes("/estoque/saldos/lote")
        ? { corpo: [{ lote_id: 1, numero_lote: "LOTE-2026", data_validade: "2027-10-01", unidade_id: 1, local_id: null, quantidade: 50, status: "ativo" }] }
        : undefined,
  );
  renderizar(<SaldosEstoque />);
  expect(await screen.findByText("Seringa")).toBeInTheDocument();
  expect(screen.getByText(/LOTE-2026/)).toBeInTheDocument();
  const urls = urlsDe(fetch);
  expect(urls.some((u) => u.includes("/estoque/saldos/produto"))).toBe(true);
  expect(urls.some((u) => u.includes("/estoque/saldos/lote"))).toBe(true);
});

test("lotes bloquear/desbloquear chamam os endpoints", async () => {
  const loteBase = { id: 1, numero_lote: "LOTE-2026", produto_nome: "Seringa" };
  let bloqueado = false;
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/estoque/lotes/1/bloquear") && init?.method === "POST"
        ? (bloqueado = true, { status: 200, corpo: { ...loteBase, status: "bloqueado" } })
        : undefined,
    (url, init) =>
      url.endsWith("/estoque/lotes/1/desbloquear") && init?.method === "POST"
        ? (bloqueado = false, { status: 200, corpo: { ...loteBase, status: "ativo" } })
        : undefined,
    (url) =>
      url.includes("/estoque/lotes?")
        ? { corpo: { itens: [{ ...loteBase, status: bloqueado ? "bloqueado" : "ativo" }], total: 1, pagina: 1, paginas: 1 } }
        : undefined,
  );
  renderizar(<AdminLotes />);
  await userEvent.click(await screen.findByRole("button", { name: "Bloquear" }));
  await userEvent.click(await screen.findByRole("button", { name: "Confirmar" }));
  await waitFor(() => expect(postPara(fetch, "/bloquear")).toBeTruthy());
  await waitFor(() => screen.getByRole("button", { name: "Desbloquear" }));
  await userEvent.click(await screen.findByRole("button", { name: "Desbloquear" }));
  await userEvent.click(await screen.findByRole("button", { name: "Confirmar" }));
  await waitFor(() => expect(postPara(fetch, "/desbloquear")).toBeTruthy());
});

test("movimentações: ajuste, consumo FEFO, reservar e liberar reserva chamam endpoints", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/estoque/ajuste") && init?.method === "POST"
        ? { status: 200, corpo: { id: 1, produto_nome: "Seringa", tipo: "ajuste_positivo", quantidade: 10 } }
        : undefined,
    (url, init) =>
      url.endsWith("/estoque/consumo") && init?.method === "POST"
        ? { status: 200, corpo: [{ id: 2, produto_nome: "Seringa", tipo: "saida_consumo", quantidade: -5 }] }
        : undefined,
    (url, init) =>
      url.endsWith("/estoque/reservar") && init?.method === "POST"
        ? { status: 200, corpo: { id: 3, produto_nome: "Seringa", tipo: "reserva", quantidade: -3 } }
        : undefined,
    (url, init) =>
      url.endsWith("/estoque/liberar-reserva") && init?.method === "POST"
        ? { status: 200, corpo: { id: 4, produto_nome: "Seringa", tipo: "liberacao_reserva", quantidade: 3 } }
        : undefined,
    (url) =>
      url.includes("/estoque/movimentacoes?") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined,
  );
  renderizar(<MovimentacoesEstoque />);

  const btnAjuste = screen.getByRole("button", { name: "Registrar ajuste" });
  const btnConsumo = screen.getByRole("button", { name: "Confirmar consumo (FEFO)" });
  const btnReserva = screen.getByRole("button", { name: "Reservar" });
  const btnLiberar = screen.getByRole("button", { name: "Liberar reserva" });
  const formAjuste = btnAjuste.closest("form")!;
  const formConsumo = btnConsumo.closest("form")!;
  const formReserva = btnReserva.closest("form")!;
  const formLiberar = btnLiberar.closest("form")!;

  // Formulário de ajuste
  const ajustes = {
    produto: within(formAjuste).getAllByLabelText("Produto (id)")[0],
    unidade: within(formAjuste).getAllByLabelText("Unidade (id)")[0],
    quantidade: within(formAjuste).getAllByLabelText("Quantidade")[0],
    motivo: within(formAjuste).getAllByLabelText("Motivo")[0],
  };
  await userEvent.clear(ajustes.produto);
  await userEvent.type(ajustes.produto, "1");
  await userEvent.clear(ajustes.unidade);
  await userEvent.type(ajustes.unidade, "1");
  await userEvent.clear(ajustes.quantidade);
  await userEvent.type(ajustes.quantidade, "10");
  await userEvent.clear(ajustes.motivo);
  await userEvent.type(ajustes.motivo, "Ajuste de teste");
  fireEvent.submit(formAjuste);
  await waitFor(() => expect(postPara(fetch, "/estoque/ajuste")).toBeTruthy());

  // Formulário de consumo
  const consumo = {
    produto: within(formConsumo).getAllByLabelText("Produto (id)")[0],
    unidade: within(formConsumo).getAllByLabelText("Unidade (id)")[0],
    quantidade: within(formConsumo).getAllByLabelText("Quantidade")[0],
    motivo: within(formConsumo).getAllByLabelText("Motivo")[0],
  };
  await userEvent.clear(consumo.produto);
  await userEvent.type(consumo.produto, "1");
  await userEvent.clear(consumo.unidade);
  await userEvent.type(consumo.unidade, "1");
  await userEvent.clear(consumo.quantidade);
  await userEvent.type(consumo.quantidade, "5");
  await userEvent.clear(consumo.motivo);
  await userEvent.type(consumo.motivo, "Consumo teste");
  fireEvent.submit(formConsumo);
  await waitFor(() => expect(postPara(fetch, "/estoque/consumo")).toBeTruthy());

  // Formulário de reservar
  const reserva = {
    produto: within(formReserva).getAllByLabelText("Produto (id)")[0],
    unidade: within(formReserva).getAllByLabelText("Unidade (id)")[0],
    quantidade: within(formReserva).getAllByLabelText("Quantidade")[0],
    motivo: within(formReserva).getAllByLabelText("Motivo")[0],
  };
  await userEvent.clear(reserva.produto);
  await userEvent.type(reserva.produto, "1");
  await userEvent.clear(reserva.unidade);
  await userEvent.type(reserva.unidade, "1");
  await userEvent.clear(reserva.quantidade);
  await userEvent.type(reserva.quantidade, "3");
  await userEvent.clear(reserva.motivo);
  await userEvent.type(reserva.motivo, "Reserva teste");
  fireEvent.submit(formReserva);
  await waitFor(() => expect(postPara(fetch, "/estoque/reservar")).toBeTruthy());

  // Formulário de liberar reserva
  const liberar = {
    produto: within(formLiberar).getAllByLabelText("Produto (id)")[0],
    unidade: within(formLiberar).getAllByLabelText("Unidade (id)")[0],
    quantidade: within(formLiberar).getAllByLabelText("Quantidade")[0],
    motivo: within(formLiberar).getAllByLabelText("Motivo")[0],
  };
  await userEvent.clear(liberar.produto);
  await userEvent.type(liberar.produto, "1");
  await userEvent.clear(liberar.unidade);
  await userEvent.type(liberar.unidade, "1");
  await userEvent.clear(liberar.quantidade);
  await userEvent.type(liberar.quantidade, "3");
  await userEvent.clear(liberar.motivo);
  await userEvent.type(liberar.motivo, "Liberação teste");
  fireEvent.submit(formLiberar);
  await waitFor(() => expect(postPara(fetch, "/estoque/liberar-reserva")).toBeTruthy());
});

test("requisições: criar, aprovar e rejeitar", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/estoque/requisicoes") && init?.method === "POST"
        ? { status: 201, corpo: { id: 1, unidade_nome: "Centro", responsavel_nome: "Ana", justificativa: "Falta de insumos", prioridade: "media", status: "enviado", itens: [] } }
        : undefined,
    (url, init) =>
      url.endsWith("/estoque/requisicoes/1/aprovar") && init?.method === "POST"
        ? { status: 200, corpo: { id: 1, status: "aprovada" } }
        : undefined,
    (url, init) =>
      url.endsWith("/estoque/requisicoes/1/rejeitar") && init?.method === "POST"
        ? { status: 200, corpo: { id: 1, status: "rejeitada" } }
        : undefined,
    (url) =>
      url.includes("/estoque/requisicoes?") ? { corpo: { itens: [{ id: 1, unidade_nome: "Centro", responsavel_nome: "Ana", justificativa: "Falta de insumos", prioridade: "media", status: "enviado", itens: [], criado_em: "2026-11-30" }], total: 1, pagina: 1, paginas: 1 } } : undefined,
  );
  renderizar(<RequisicoesCompra />);
  await preencher("Unidade (id)", "1");
  await preencher("Justificativa", "Falta de insumos");
  clicarSubmit("Criar requisição");
  await waitFor(() => expect(postPara(fetch, "/estoque/requisicoes")).toBeTruthy());
  const post = postPara(fetch, "/estoque/requisicoes");
  const corpo = JSON.parse(String(post?.[1]?.body));
  expect(corpo).toMatchObject({ justificativa: "Falta de insumos", prioridade: "media" });
  await userEvent.click(await screen.findByRole("button", { name: "Aprovar" }));
  expect(postPara(fetch, "/aprovar")).toBeTruthy();
  await userEvent.click(await screen.findByRole("button", { name: "Rejeitar" }));
  expect(postPara(fetch, "/rejeitar")).toBeTruthy();
});

test("pedidos de compra: criar envia itens e totais", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/estoque/pedidos") && init?.method === "POST"
        ? { status: 201, corpo: { id: 1, fornecedor_nome: "Fornecedor", total_centavos: 25000, status: "rascunho", itens: [] } }
        : undefined,
    (url) =>
      url.includes("/estoque/pedidos?") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined,
  );
  renderizar(<PedidosCompra />);
  await preencher("Fornecedor (id)", "1");
  await preencher("Unidade destino (id)", "1");
  const itens = {
    produto: screen.getAllByLabelText("Produto (id)")[0],
    qtd: screen.getAllByLabelText("Qtd pedida")[0],
    preco: screen.getAllByLabelText("Preço unitário (centavos)")[0],
  };
  fireEvent.change(itens.produto, { target: { value: "1" } });
  fireEvent.change(itens.qtd, { target: { value: "10" } });
  fireEvent.change(itens.preco, { target: { value: "2500" } });
  const btnPedido = screen.getAllByRole("button", { name: "Criar pedido" })[0];
  fireEvent.submit(btnPedido.closest("form")!);
  await waitFor(() => expect(postPara(fetch, "/estoque/pedidos")).toBeTruthy());
  const post = postPara(fetch, "/estoque/pedidos");
  const corpo = JSON.parse(String(post?.[1]?.body));
  expect(corpo.itens[0]).toMatchObject({ produto_id: 1, quantidade_pedida: 10, preco_unitario_centavos: 2500 });
});

test("recebimento de compra envia itens com lote e custo", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/estoque/recebimentos") && init?.method === "POST"
        ? { status: 201, corpo: { id: 1, pedido_id: 1, pedido_numero: 1, responsavel_nome: "Ana", itens: [] } }
        : undefined,
  );
  renderizar(<RecebimentosCompra />);
  await preencher("Pedido (id)", "1");
  const itens = {
    itemPedido: screen.getAllByLabelText("Item do pedido (id)")[0],
    qtd: screen.getAllByLabelText("Qtd recebida")[0],
    lote: screen.getAllByLabelText("Número do lote")[0],
    custo: screen.getAllByLabelText("Custo unitário (centavos)")[0],
  };
  await userEvent.clear(itens.itemPedido);
  await userEvent.type(itens.itemPedido, "1");
  await userEvent.clear(itens.qtd);
  await userEvent.type(itens.qtd, "10");
  await userEvent.clear(itens.lote);
  await userEvent.type(itens.lote, "LOTE-2026");
  await userEvent.clear(itens.custo);
  await userEvent.type(itens.custo, "2500");
  const btnReceb = screen.getAllByRole("button", { name: "Confirmar recebimento" })[0];
  fireEvent.submit(btnReceb.closest("form")!);
  await waitFor(() => expect(postPara(fetch, "/estoque/recebimentos")).toBeTruthy());
  const post = postPara(fetch, "/estoque/recebimentos");
  const corpo = JSON.parse(String(post?.[1]?.body));
  expect(corpo.itens[0].numero_lote).toBe("LOTE-2026");
  expect(corpo.itens[0].custo_unitario_centavos).toBe(2500);
});

test("transferência entre unidades chama o endpoint", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/estoque/transferencias") && init?.method === "POST"
        ? { status: 201, corpo: { id: 1, status: "solicitada", itens: [] } }
        : undefined,
  );
  renderizar(<TransferenciasEstoque />);
  await preencher("Unidade origem (id)", "1");
  await preencher("Unidade destino (id)", "2");
  const itens = {
    produto: screen.getAllByLabelText("Produto (id)")[0],
    quantidade: screen.getAllByLabelText("Quantidade")[0],
  };
  await userEvent.clear(itens.produto);
  await userEvent.type(itens.produto, "1");
  await userEvent.clear(itens.quantidade);
  await userEvent.type(itens.quantidade, "5");
  const btnTransf = screen.getAllByRole("button", { name: "Solicitar transferência" })[0];
  fireEvent.submit(btnTransf.closest("form")!);
  await waitFor(() => expect(postPara(fetch, "/estoque/transferencias")).toBeTruthy());
  const post = postPara(fetch, "/estoque/transferencias");
  const corpo = JSON.parse(String(post?.[1]?.body));
  expect(corpo.unidade_origem_id).toBe(1);
  expect(corpo.unidade_destino_id).toBe(2);
});

test("inventário: abrir envia unidade e contagem", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/estoque/inventarios") && init?.method === "POST"
        ? { status: 201, corpo: { id: 1, unidade_id: 1, status: "aberto", itens: [] } }
        : undefined,
  );
  renderizar(<InventariosEstoque />);
  await preencher("Unidade (id)", "1");
  const itens = {
    produto: screen.getAllByLabelText("Produto (id)")[0],
    contado: screen.getAllByLabelText("Quantidade contada")[0],
  };
  await userEvent.clear(itens.produto);
  await userEvent.type(itens.produto, "1");
  await userEvent.clear(itens.contado);
  await userEvent.type(itens.contado, "50");
  const btnInv = screen.getAllByRole("button", { name: "Abrir inventário" })[0];
  fireEvent.submit(btnInv.closest("form")!);
  await waitFor(() => expect(postPara(fetch, "/estoque/inventarios")).toBeTruthy());
  const post = postPara(fetch, "/estoque/inventarios");
  const corpo = JSON.parse(String(post?.[1]?.body));
  expect(corpo.itens[0].quantidade_contada).toBe(50);
});

test("kits: criar envia itens do kit", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/estoque/kits") && init?.method === "POST"
        ? { status: 201, corpo: { id: 1, nome: "Kit curativo", ativo: true, itens: [] } }
        : undefined,
    (url) =>
      url.includes("/estoque/kits?") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined,
  );
  renderizar(<KitsEstoque />);
  await preencher("Nome", "Kit curativo");
  const itens = {
    produto: screen.getAllByLabelText("Produto (id)")[0],
    quantidade: screen.getAllByLabelText("Quantidade")[0],
  };
  fireEvent.change(itens.produto, { target: { value: "1" } });
  fireEvent.change(itens.quantidade, { target: { value: "2" } });
  const btnKit = screen.getAllByRole("button", { name: "Criar kit" })[0];
  fireEvent.submit(btnKit.closest("form")!);
  await waitFor(() => expect(postPara(fetch, "/estoque/kits")).toBeTruthy());
  const post = postPara(fetch, "/estoque/kits");
  const corpo = JSON.parse(String(post?.[1]?.body));
  expect(corpo.itens[0]).toMatchObject({ produto_id: 1, quantidade: 2 });
});

test("consumo clínico: confirmar e devolver chamam endpoints", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/estoque/consumo/confirmar") && init?.method === "POST"
        ? { status: 200, corpo: [{ id: 1, tipo: "saida_consumo", quantidade: -2 }] }
        : undefined,
    (url, init) =>
      url.endsWith("/estoque/consumo/devolver") && init?.method === "POST"
        ? { status: 200, corpo: [{ id: 2, tipo: "entrada_devolucao", quantidade: 1 }] }
        : undefined,
  );
  renderizar(<ConsumoClinico />);

  const btnConfirmar = screen.getByRole("button", { name: "Confirmar consumo (FEFO)" });
  const btnDevolver = screen.getByRole("button", { name: "Devolver itens" });
  const formConfirmar = btnConfirmar.closest("form")!;
  const formDevolver = btnDevolver.closest("form")!;

  // Formulário de confirmar consumo
  const c = {
    produto: within(formConfirmar).getAllByLabelText("Produto (id)")[0],
    quantidade: within(formConfirmar).getAllByLabelText("Quantidade")[0],
    unidade: within(formConfirmar).getAllByLabelText("Unidade (id)")[0],
  };
  await userEvent.clear(c.produto);
  await userEvent.type(c.produto, "1");
  await userEvent.clear(c.quantidade);
  await userEvent.type(c.quantidade, "2");
  await userEvent.clear(c.unidade);
  await userEvent.type(c.unidade, "1");
  fireEvent.submit(formConfirmar);
  await waitFor(() => expect(postPara(fetch, "/estoque/consumo/confirmar")).toBeTruthy());

  // Formulário de devolver
  const d = {
    produto: within(formDevolver).getAllByLabelText("Produto (id)")[0],
    quantidade: within(formDevolver).getAllByLabelText("Quantidade")[0],
    unidade: within(formDevolver).getAllByLabelText("Unidade (id)")[0],
  };
  await userEvent.clear(d.produto);
  await userEvent.type(d.produto, "1");
  await userEvent.clear(d.quantidade);
  await userEvent.type(d.quantidade, "1");
  await userEvent.clear(d.unidade);
  await userEvent.type(d.unidade, "1");
  fireEvent.submit(formDevolver);
  await waitFor(() => expect(postPara(fetch, "/estoque/consumo/devolver")).toBeTruthy());
});

test("relatórios: indicadores carregam e mostram valores", async () => {
  const indicadores = {
    valor_total_estoque_centavos: 125000,
    produtos_ativos: 25,
    produtos_abaixo_minimo: 3,
    produtos_proximos_vencimento: 2,
    produtos_vencidos: 0,
    compras_periodo_centavos: 50000,
    consumo_periodo_centavos: 30000,
    perdas_periodo_centavos: 5000,
    transferencias_pendentes: 1,
    requisicoes_aprovacao: 2,
    pedidos_parcialmente_recebidos: 1,
  };
  const fetch = mockFetch(
    (url) => url.includes("/estoque/relatorios/indicadores") ? { corpo: indicadores } : undefined,
  );
  renderizar(<RelatoriosEstoque />);
  expect(await screen.findByText(/1\.250/)).toBeInTheDocument();
  expect(screen.getByText("25")).toBeInTheDocument();
  expect(screen.getByText("3")).toBeInTheDocument();
  expect(fetch.mock.calls.some((c) => String(c[0]).includes("/estoque/relatorios/indicadores"))).toBe(true);
});

test("dashboard mostra indicadores e links dos módulos", async () => {
  const fetch = mockFetch(
    (url) =>
      url.includes("/estoque/relatorios/indicadores")
        ? { corpo: { valor_total_estoque_centavos: 100000, produtos_ativos: 10, produtos_abaixo_minimo: 0, produtos_proximos_vencimento: 0, produtos_vencidos: 0, compras_periodo_centavos: 0, consumo_periodo_centavos: 0, perdas_periodo_centavos: 0, transferencias_pendentes: 0, requisicoes_aprovacao: 0, pedidos_parcialmente_recebidos: 0 } }
        : undefined,
  );
  renderizar(<DashboardEstoque />);
  expect(await screen.findByText("Estoque e compras")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Produtos / insumos" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Requisições de compra" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Consumo clínico" })).toBeInTheDocument();
});

test("erro da API exibe alerta", async () => {
  const fetch = mockFetch(
    (url, init) =>
      url.endsWith("/estoque/produtos") && init?.method === "POST"
        ? { status: 409, corpo: { detail: "Já existe um produto com este código interno." } }
        : undefined,
    (url) =>
      url.includes("/estoque/produtos?") ? { corpo: { itens: [], total: 0, pagina: 1, paginas: 1 } } : undefined,
  );
  renderizar(<AdminProdutos />);
  await preencher("Código interno", "INS-001");
  await preencher("Nome", "Produto");
  clicarSubmit("Cadastrar produto");
  expect(await screen.findByRole("alert")).toHaveTextContent("Já existe um produto com este código interno.");
});
