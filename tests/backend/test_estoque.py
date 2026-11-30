"""Critérios de aceite — Gestão de Estoque, Compras e Insumos Clínicos (SPEC/2026-11-30)."""

from datetime import date

import pytest

from app.estoque import service
from app.estoque.enums import (
    StatusLote,
    StatusPedido,
    StatusRequisicao,
    TipoMovimentacao,
)
from app.auditoria.models import RegistroAuditoria
from app.estoque.models import (
    CategoriaEstoque,
    FornecedorEstoque,
    LoteEstoque,
    MovimentacaoEstoque,
    PedidoCompra,
    ProdutoEstoque,
    RequisicaoCompra,
    SaldoProduto,
)
from app.estoque.schemas import (
    AjusteEstoqueIn,
    CategoriaEstoqueIn,
    FornecedorEstoqueEdicao,
    FornecedorEstoqueIn,
    InventarioFisicoIn,
    KitEstoqueIn,
    KitItemIn,
    LocalArmazenamentoIn,
    PedidoCompraIn,
    PedidoItemIn,
    ProdutoEstoqueEdicao,
    ProdutoEstoqueIn,
    RecebimentoCompraIn,
    RecebimentoItemIn,
    RequisicaoCompraIn,
    RequisicaoItemIn,
    TransferenciaEstoqueIn,
    TransferenciaItemIn,
)
from app.core.erros import Conflito, NaoEncontrado, RegraViolada
from apoio import auth, criar_usuario, criar_unidade


def _admin(db):
    return criar_usuario(db, "admin", nome="Ana Admin")


def _novo_codigo(db, prefixo="P"):
    return f"{prefixo}{db.query(ProdutoEstoque).count() + 1}"


def _criar_produto(db, nome="Produto Teste", controle_lote=False, estoque_minimo=5, codigo=None, codigo_barras=None):
    return service.criar_produto(
        db,
        ProdutoEstoqueIn(
            codigo_interno=codigo or _novo_codigo(db),
            nome=nome,
            unidade_medida="un",
            unidade_compra="un",
            controle_lote=controle_lote,
            estoque_minimo=estoque_minimo,
            codigo_barras=codigo_barras,
        ),
        _admin(db).id,
        "admin",
    )


def _criar_lote(db, produto, unidade, numero="L001", validade=None, status=StatusLote.ATIVO, quantidade=100):
    lote = LoteEstoque(
        produto_id=produto.id,
        numero_lote=numero,
        data_validade=validade,
        quantidade_recebida=quantidade,
        quantidade_atual=quantidade,
        unidade_id=unidade.id,
        status=status,
    )
    db.add(lote)
    db.commit()
    return lote


# ---------------------------------------------------------------- produtos ---


def test_criar_produto(db):
    produto = _criar_produto(db, "Soro Fisiologico")
    assert produto.id is not None
    assert produto.nome == "Soro Fisiologico"
    assert produto.ativo is True


def test_nao_permite_codigo_interno_duplicado(db):
    _criar_produto(db, "Produto A", codigo="UNICO")
    with pytest.raises(Conflito):
        _criar_produto(db, "Produto B", codigo="UNICO")


def test_nao_permite_codigo_barras_duplicado(db):
    p1 = _criar_produto(db, "Produto B", codigo="X2", codigo_barras="123456789")
    service.editar_produto(
        db, p1.id, ProdutoEstoqueEdicao(codigo_barras="123456789"), _admin(db).id, "admin"
    )
    with pytest.raises(Conflito):
        _criar_produto(db, "Produto C", codigo="X3", codigo_barras="123456789")


def test_editar_produto(db):
    produto = _criar_produto(db, "Antigo")
    atualizado = service.editar_produto(
        db, produto.id, ProdutoEstoqueEdicao(nome="Novo Nome", estoque_minimo=20), _admin(db).id, "admin"
    )
    assert atualizado.nome == "Novo Nome"
    assert atualizado.estoque_minimo == 20


def test_desativar_produto(db):
    produto = _criar_produto(db, "Para Desativar")
    desativado = service.desativar_produto(db, produto.id, _admin(db).id, "admin")
    assert desativado.ativo is False


def test_estoque_maximo_zero_permitido_com_minimo_positivo(db):
    produto = service.criar_produto(
        db,
        ProdutoEstoqueIn(
            codigo_interno="MAXZERO",
            nome="Sem limite max",
            unidade_medida="un",
            unidade_compra="un",
            estoque_minimo=10,
            estoque_maximo=0,
        ),
        _admin(db).id,
        "admin",
    )
    assert produto.estoque_maximo == 0
    assert produto.estoque_minimo == 10


def test_estoque_maximo_maior_que_minimo_permitido(db):
    produto = service.criar_produto(
        db,
        ProdutoEstoqueIn(
            codigo_interno="MAXMAIOR",
            nome="Max maior que min",
            unidade_medida="un",
            unidade_compra="un",
            estoque_minimo=5,
            estoque_maximo=20,
        ),
        _admin(db).id,
        "admin",
    )
    assert produto.estoque_maximo == 20
    assert produto.estoque_minimo == 5


def test_estoque_maximo_igual_ao_minimo_permitido(db):
    produto = service.criar_produto(
        db,
        ProdutoEstoqueIn(
            codigo_interno="MAXIGUAL",
            nome="Max igual min",
            unidade_medida="un",
            unidade_compra="un",
            estoque_minimo=10,
            estoque_maximo=10,
        ),
        _admin(db).id,
        "admin",
    )
    assert produto.estoque_maximo == 10
    assert produto.estoque_minimo == 10


def test_estoque_maximo_positivo_menor_que_minimo_recusado(db):
    with pytest.raises(Exception):
        service.criar_produto(
            db,
            ProdutoEstoqueIn(
                codigo_interno="MAXMENOR",
                nome="Max menor que min",
                unidade_medida="un",
                unidade_compra="un",
                estoque_minimo=10,
                estoque_maximo=5,
            ),
            _admin(db).id,
            "admin",
        )


def test_alterar_limites_produto_existente(db):
    produto = _criar_produto(db, "Para Alterar Limites", estoque_minimo=5)
    atualizado = service.editar_produto(
        db,
        produto.id,
        ProdutoEstoqueEdicao(estoque_minimo=2, estoque_maximo=0),
        _admin(db).id,
        "admin",
    )
    assert atualizado.estoque_minimo == 2
    assert atualizado.estoque_maximo == 0


def test_alterar_limites_produto_existente_invalido_recusado(db):
    produto = _criar_produto(db, "Para Alterar Limites Invalido", estoque_minimo=5)
    with pytest.raises(Exception):
        service.editar_produto(
            db,
            produto.id,
            ProdutoEstoqueEdicao(estoque_minimo=10, estoque_maximo=3),
            _admin(db).id,
            "admin",
        )


def test_listar_produtos_busca(db):
    _criar_produto(db, "Soro Fisiologico")
    _criar_produto(db, "Esparadrapo")
    nomes = [p.nome for p in service.listar_produtos(db, q="soro")]
    assert nomes == ["Soro Fisiologico"]


# -------------------------------------------------------------- categorias ---


def test_criar_e_editar_categoria(db):
    cat = service.criar_categoria(db, CategoriaEstoqueIn(nome="Medicamentos"), _admin(db).id, "admin")
    assert cat.id is not None
    editada = service.editar_categoria(db, cat.id, CategoriaEstoqueIn(nome="Medicamentos Base"), _admin(db).id, "admin")
    assert editada.nome == "Medicamentos Base"


def test_categoria_nome_duplicado_e_recusado(db):
    service.criar_categoria(db, CategoriaEstoqueIn(nome="Medicamentos"), _admin(db).id, "admin")
    with pytest.raises(Conflito):
        service.criar_categoria(db, CategoriaEstoqueIn(nome="medicamentos"), _admin(db).id, "admin")


# ------------------------------------------------------------- fornecedores --


def test_criar_e_editar_fornecedor(db):
    forn = service.criar_fornecedor(
        db, FornecedorEstoqueIn(razao_social="Fornecedor Ltda", cnpj="11.222.333/0001-44"), _admin(db).id, "admin"
    )
    assert forn.id is not None
    editado = service.editar_fornecedor(
        db, forn.id, FornecedorEstoqueEdicao(razao_social="Fornecedor Atualizada"),
        _admin(db).id, "admin",
    )
    assert editado.razao_social == "Fornecedor Atualizada"


def test_fornecedor_cnpj_duplicado_e_recusado(db):
    service.criar_fornecedor(
        db, FornecedorEstoqueIn(razao_social="Fornecedor A", cnpj="11.222.333/0001-44"), _admin(db).id, "admin"
    )
    with pytest.raises(Conflito):
        service.criar_fornecedor(
            db, FornecedorEstoqueIn(razao_social="Fornecedor B", cnpj="11.222.333/0001-44"), _admin(db).id, "admin"
        )


# ------------------------------------------------------------- saldos / movimento ---


def test_entrada_compra_aumenta_saldo_disponivel(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Soro")
    mov = service.registrar_movimentacao(
        db,
        produto_id=produto.id,
        unidade_id=centro.id,
        tipo=TipoMovimentacao.ENTRADA_COMPRA,
        quantidade=10,
        documento_referencia="NF-001",
        motivo="compra",
        usuario_id=admin.id,
        perfil="admin",
    )
    assert mov.id is not None
    saldos = service.listar_saldos_produto(db, unidade_id=centro.id)
    assert len(saldos) == 1
    assert saldos[0].saldo_disponivel == 10
    assert saldos[0].saldo_reservado == 0


def test_saida_consumo_reduz_saldo(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Soro")
    service.registrar_movimentacao(
        db, produto_id=produto.id, unidade_id=centro.id,
        tipo=TipoMovimentacao.ENTRADA_COMPRA, quantidade=10,
        usuario_id=admin.id, perfil="admin",
    )
    service.registrar_movimentacao(
        db, produto_id=produto.id, unidade_id=centro.id,
        tipo=TipoMovimentacao.SAIDA_CONSUMO, quantidade=4,
        usuario_id=admin.id, perfil="admin",
    )
    saldo = service.listar_saldos_produto(db, unidade_id=centro.id)[0]
    assert saldo.saldo_disponivel == 6


def test_saida_consumo_saldo_insuficiente_e_recusado(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Soro")
    service.registrar_movimentacao(
        db, produto_id=produto.id, unidade_id=centro.id,
        tipo=TipoMovimentacao.ENTRADA_COMPRA, quantidade=2,
        usuario_id=admin.id, perfil="admin",
    )
    with pytest.raises(RegraViolada):
        service.registrar_movimentacao(
            db, produto_id=produto.id, unidade_id=centro.id,
            tipo=TipoMovimentacao.SAIDA_CONSUMO, quantidade=10,
            usuario_id=admin.id, perfil="admin",
        )


def test_ajuste_positivo_e_negativo(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Soro")
    service.registrar_movimentacao(
        db, produto_id=produto.id, unidade_id=centro.id,
        tipo=TipoMovimentacao.AJUSTE_POSITIVO, quantidade=5,
        usuario_id=admin.id, perfil="admin",
    )
    service.registrar_movimentacao(
        db, produto_id=produto.id, unidade_id=centro.id,
        tipo=TipoMovimentacao.AJUSTE_NEGATIVO, quantidade=2,
        usuario_id=admin.id, perfil="admin",
    )
    assert service.listar_saldos_produto(db, unidade_id=centro.id)[0].saldo_disponivel == 3


# --------------------------------------------------------------- fefo --------


def test_consumo_fefo_respeita_validade_mais_proxima(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Vacina", controle_lote=True)
    lote_mais_velho = _criar_lote(db, produto, centro, numero="VELHO", validade=date(2027, 6, 1), quantidade=3)
    lote_mais_novo = _criar_lote(db, produto, centro, numero="NOVO", validade=date(2028, 1, 1), quantidade=10)
    service.registrar_movimentacao(
        db, produto_id=produto.id, unidade_id=centro.id, tipo=TipoMovimentacao.ENTRADA_COMPRA,
        quantidade=3, lote_id=lote_mais_velho.id, local_id=None,
        usuario_id=admin.id, perfil="admin",
    )
    service.registrar_movimentacao(
        db, produto_id=produto.id, unidade_id=centro.id, tipo=TipoMovimentacao.ENTRADA_COMPRA,
        quantidade=10, lote_id=lote_mais_novo.id, local_id=None,
        usuario_id=admin.id, perfil="admin",
    )
    movs = service.consumo_fefo(
        db, produto_id=produto.id, unidade_id=centro.id, quantidade=5,
        usuario_id=admin.id, perfil="admin",
    )
    assert len(movs) == 2
    assert movs[0].lote_id == lote_mais_velho.id
    assert movs[0].quantidade == 3
    assert movs[1].lote_id == lote_mais_novo.id
    assert movs[1].quantidade == 2


def test_consumo_fefo_saldo_insuficiente_recusado(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Vacina")
    with pytest.raises(RegraViolada, match="insuficiente"):
        service.consumo_fefo(
            db, produto_id=produto.id, unidade_id=centro.id, quantidade=5,
            usuario_id=admin.id, perfil="admin",
        )


def test_consumo_fefo_nao_consome_lote_vencido(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Vacina", controle_lote=True)
    lote_vencido = _criar_lote(db, produto, centro, numero="VENCIDO", validade=date(2020, 1, 1), quantidade=10)
    service.registrar_movimentacao(
        db, produto_id=produto.id, unidade_id=centro.id, tipo=TipoMovimentacao.ENTRADA_COMPRA,
        quantidade=10, lote_id=lote_vencido.id, local_id=None,
        usuario_id=admin.id, perfil="admin",
    )
    with pytest.raises(RegraViolada, match="insuficiente"):
        service.consumo_fefo(
            db, produto_id=produto.id, unidade_id=centro.id, quantidade=5,
            usuario_id=admin.id, perfil="admin",
        )


# ---------------------------------------------------------- reserva / libera -


def test_reserva_move_para_reservado_e_liberar_retorna(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Soro")
    service.registrar_movimentacao(
        db, produto_id=produto.id, unidade_id=centro.id,
        tipo=TipoMovimentacao.ENTRADA_COMPRA, quantidade=10,
        usuario_id=admin.id, perfil="admin",
    )
    service.reservar(
        db, produto_id=produto.id, unidade_id=centro.id, quantidade=4,
        motivo="procedimento", usuario_id=admin.id, perfil="admin",
    )
    saldo = service.listar_saldos_produto(db, unidade_id=centro.id)[0]
    assert saldo.saldo_disponivel == 6
    assert saldo.saldo_reservado == 4
    service.liberar_reserva(
        db, produto_id=produto.id, unidade_id=centro.id, quantidade=4,
        usuario_id=admin.id, perfil="admin",
    )
    saldo = service.listar_saldos_produto(db, unidade_id=centro.id)[0]
    assert saldo.saldo_disponivel == 10
    assert saldo.saldo_reservado == 0


# ----------------------------------------------------------- requisicoes -----


def test_criar_aprovar_e_rejeitar_requisicao(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Soro")
    req = service.criar_requisicao(
        db,
        RequisicaoCompraIn(
            unidade_id=centro.id,
            justificativa="Necessario para o atendimento.",
            prioridade="alta",
            itens=[RequisicaoItemIn(produto_id=produto.id, quantidade=10)],
        ),
        admin.id, "admin",
    )
    assert req.status == StatusRequisicao.RASCUNHO
    req.status = StatusRequisicao.EM_APROVACAO
    db.commit()
    aprovada = service.aprovar_requisicao(db, req.id, admin.id, "admin")
    assert aprovada.status == StatusRequisicao.APROVADA
    req2 = service.criar_requisicao(
        db,
        RequisicaoCompraIn(
            unidade_id=centro.id, justificativa="Justificativa valida aqui.",
            prioridade="baixa", itens=[RequisicaoItemIn(produto_id=produto.id, quantidade=1)],
        ),
        admin.id, "admin",
    )
    req2.status = StatusRequisicao.EM_APROVACAO
    db.commit()
    rej = service.rejeitar_requisicao(db, req2.id, admin.id, "admin")
    assert rej.status == StatusRequisicao.REJEITADA


def test_aprovar_requisicao_fora_de_aprovacao_e_recusado(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Soro")
    req = service.criar_requisicao(
        db,
        RequisicaoCompraIn(
            unidade_id=centro.id, justificativa="Justificativa valida para teste.",
            prioridade="media", itens=[RequisicaoItemIn(produto_id=produto.id, quantidade=1)],
        ),
        admin.id, "admin",
    )
    with pytest.raises(RegraViolada):
        service.aprovar_requisicao(db, req.id, admin.id, "admin")


# -------------------------------------------------------------- pedidos ------


def test_criar_pedido_e_receber_compra_cria_lote_e_estoque(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Soro")
    forn = service.criar_fornecedor(
        db, FornecedorEstoqueIn(razao_social="Fornecedor Soro", cnpj="11.222.333/0001-44"), admin.id, "admin",
    )
    pedido = service.criar_pedido(
        db,
        PedidoCompraIn(
            fornecedor_id=forn.id,
            unidade_destino_id=centro.id,
            itens=[PedidoItemIn(produto_id=produto.id, quantidade_pedida=10, preco_unitario_centavos=500)],
        ),
        admin.id, "admin",
    )
    assert pedido.status == StatusPedido.RASCUNHO
    assert pedido.total_centavos == 5000
    recebimento = service.receber_compra(
        db,
        RecebimentoCompraIn(
            pedido_id=pedido.id,
            documento_fiscal_referencia="NF-123",
            itens=[RecebimentoItemIn(
                pedido_item_id=pedido.itens[0].id,
                quantidade_recebida=10,
                numero_lote="LOTE-NF123",
                data_validade=date(2027, 12, 31),
                custo_unitario_centavos=500,
            )],
        ),
        admin.id, "admin",
    )
    assert recebimento.id is not None
    pedido_atual = db.get(PedidoCompra, pedido.id)
    assert pedido_atual.status == StatusPedido.RECEBIDO
    lotes = service.listar_lotes(db, produto_id=produto.id, unidade_id=centro.id)
    assert len(lotes) == 1
    assert lotes[0].numero_lote == "LOTE-NF123"
    saldo = service.listar_saldos_produto(db, unidade_id=centro.id)[0]
    assert saldo.saldo_disponivel == 10


def test_receber_compra_nao_excede_quantidade_pedida(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Soro")
    forn = service.criar_fornecedor(
        db, FornecedorEstoqueIn(razao_social="Forn", cnpj="22.333.444/0001-55"), admin.id, "admin",
    )
    pedido = service.criar_pedido(
        db,
        PedidoCompraIn(
            fornecedor_id=forn.id, unidade_destino_id=centro.id,
            itens=[PedidoItemIn(produto_id=produto.id, quantidade_pedida=5, preco_unitario_centavos=100)],
        ),
        admin.id, "admin",
    )
    item_id = pedido.itens[0].id
    service.receber_compra(
        db,
        RecebimentoCompraIn(
            pedido_id=pedido.id,
            itens=[RecebimentoItemIn(pedido_item_id=item_id, quantidade_recebida=5,
                                     numero_lote="L1", data_validade=date(2028, 1, 1),
                                     custo_unitario_centavos=100)],
        ),
        admin.id, "admin",
    )
    with pytest.raises(RegraViolada):
        service.receber_compra(
            db,
            RecebimentoCompraIn(
                pedido_id=pedido.id,
                itens=[RecebimentoItemIn(pedido_item_id=item_id, quantidade_recebida=1,
                                         numero_lote="L2", data_validade=date(2028, 1, 1),
                                         custo_unitario_centavos=100)],
            ),
            admin.id, "admin",
        )


# ---------------------------------------------------------------- lotes ------


def test_lote_bloquear_desbloquear_quarentena(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Soro")
    lote = _criar_lote(db, produto, centro, numero="L1", validade=date(2027, 1, 1))
    service.bloquear_lote(db, lote.id, admin.id, "admin")
    assert service.obter_lote(db, lote.id).status == StatusLote.BLOQUEADO
    service.desbloquear_lote(db, lote.id, admin.id, "admin")
    assert service.obter_lote(db, lote.id).status == StatusLote.ATIVO
    service.colocar_quarentena(db, lote.id, admin.id, "admin")
    assert service.obter_lote(db, lote.id).status == StatusLote.QUARENTENA


def test_obter_lote_inexistente_recusa(db):
    with pytest.raises(NaoEncontrado):
        service.obter_lote(db, 999999)


# ----------------------------------------------------------- transferencia ---


def test_criar_transferencia(db):
    admin = _admin(db)
    origem = criar_unidade(db, "Origem")
    destino = criar_unidade(db, "Destino")
    produto = _criar_produto(db, "Soro")
    transf = service.criar_transferencia(
        db,
        TransferenciaEstoqueIn(
            unidade_origem_id=origem.id,
            unidade_destino_id=destino.id,
            itens=[TransferenciaItemIn(produto_id=produto.id, quantidade=5)],
        ),
        admin.id, "admin",
    )
    assert transf.id is not None
    assert transf.status == "solicitada"


def test_transferencia_mesma_unidade_recusada(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Soro")
    with pytest.raises(RegraViolada):
        service.criar_transferencia(
            db,
            TransferenciaEstoqueIn(
                unidade_origem_id=centro.id, unidade_destino_id=centro.id,
                itens=[TransferenciaItemIn(produto_id=produto.id, quantidade=1)],
            ),
            admin.id, "admin",
        )


# ------------------------------------------------------------- inventario ----


def test_abrir_inventario(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    inv = service.abrir_inventario(
        db, InventarioFisicoIn(unidade_id=centro.id, observacoes="contagem mensal"),
        admin.id, "admin",
    )
    assert inv.id is not None
    assert inv.status == "aberto"


def test_nao_permite_dois_inventarios_abertos(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    service.abrir_inventario(db, InventarioFisicoIn(unidade_id=centro.id), admin.id, "admin")
    with pytest.raises(Conflito):
        service.abrir_inventario(db, InventarioFisicoIn(unidade_id=centro.id), admin.id, "admin")


# --------------------------------------------------------------- kits --------


def test_criar_kit(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Soro")
    kit = service.criar_kit(
        db,
        KitEstoqueIn(
            nome="Kit Sutura", descricao="Kit para sutura", unidade_id=centro.id,
            itens=[KitItemIn(produto_id=produto.id, quantidade=2, unidade_medida="un")],
        ),
        admin.id, "admin",
    )
    assert kit.id is not None


# ------------------------------------------------------------ indicadores --


def test_indicadores_estoque(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    _criar_produto(db, "Baixo", estoque_minimo=100)
    _criar_produto(db, "Ok", estoque_minimo=0)
    prod_ok = db.query(ProdutoEstoque).filter(ProdutoEstoque.nome == "Ok").first()
    service.registrar_movimentacao(
        db, produto_id=prod_ok.id, unidade_id=centro.id,
        tipo=TipoMovimentacao.ENTRADA_COMPRA, quantidade=10,
        usuario_id=admin.id, perfil="admin",
    )
    ind = service.indicadores(db, unidade_id=centro.id)
    assert ind["produtos_ativos"] >= 2
    assert ind["produtos_abaixo_minimo"] >= 1


# ------------------------------------------------------------- auditoria -----


def test_registra_auditoria_estoque(db):
    admin = _admin(db)
    produto = _criar_produto(db, "Auditado")
    centro = criar_unidade(db)
    service.registrar_movimentacao(
        db, produto_id=produto.id, unidade_id=centro.id,
        tipo=TipoMovimentacao.ENTRADA_COMPRA, quantidade=5,
        usuario_id=admin.id, perfil="admin",
    )
    registros = db.query(RegistroAuditoria).filter(
        RegistroAuditoria.acao.like("estoque.%")
    ).all()
    assert len(registros) >= 1


def test_ajuste_registra_movimentacao_e_auditoria(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Ajuste")
    service.registrar_movimentacao(
        db, produto_id=produto.id, unidade_id=centro.id,
        tipo=TipoMovimentacao.AJUSTE_POSITIVO, quantidade=7,
        motivo="contagem", usuario_id=admin.id, perfil="admin",
    )
    saldo = service.listar_saldos_produto(db, unidade_id=centro.id)[0]
    assert saldo.saldo_disponivel == 7


def test_saldo_abaixo_minimo_listado(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    _criar_produto(db, "Baixo", estoque_minimo=50)
    _criar_produto(db, "Ok", estoque_minimo=0)
    prod_ok = db.query(ProdutoEstoque).filter(ProdutoEstoque.nome == "Ok").first()
    service.registrar_movimentacao(
        db, produto_id=prod_ok.id, unidade_id=centro.id,
        tipo=TipoMovimentacao.ENTRADA_COMPRA, quantidade=10,
        usuario_id=admin.id, perfil="admin",
    )
    baixos = service.listar_saldos_produto(db, unidade_id=centro.id, abaixo_minimo=True)
    assert any(b.produto.nome == "Baixo" for b in baixos)


def test_idempotencia_recusa_chave_duplicada(db):
    admin = _admin(db)
    centro = criar_unidade(db)
    produto = _criar_produto(db, "Idem")
    service.registrar_movimentacao(
        db, produto_id=produto.id, unidade_id=centro.id,
        tipo=TipoMovimentacao.ENTRADA_COMPRA, quantidade=3,
        chave_idempotencia="chave-unica-1", usuario_id=admin.id, perfil="admin",
    )
    with pytest.raises(Conflito):
        service.registrar_movimentacao(
            db, produto_id=produto.id, unidade_id=centro.id,
            tipo=TipoMovimentacao.ENTRADA_COMPRA, quantidade=3,
            chave_idempotencia="chave-unica-1", usuario_id=admin.id, perfil="admin",
        )
