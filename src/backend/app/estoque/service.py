"""Camada de serviço do módulo de estoque, compras e insumos clínicos.

Todas as funções abaixo recebem a sessão já aberta (não fazem commit): a persiste
na transação da operação chamadora, igual a `app.auditoria.service.registrar`.
O saldo nunca fica negativo graças ao bloqueio de linha (`FOR UPDATE`) do
PostgreSQL dentro da transação.
"""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, noload

from app.auditoria.models import RegistroAuditoria
from app.auditoria.service import registrar as registrar_auditoria
from app.clinicas.models import Unidade
from app.core.erros import Conflito, NaoEncontrado, RegraViolada
from app.core.tempo import agora_utc
from app.estoque import enums
from app.estoque.models import (
    AlertaEstoque,
    CategoriaEstoque,
    FornecedorEstoque,
    InventarioFisico,
    InventarioItem,
    KitEstoque,
    KitItem,
    LocalArmazenamento,
    LoteEstoque,
    MovimentacaoEstoque,
    PedidoCompra,
    PedidoItem,
    ProdutoEstoque,
    ProdutoFornecedor,
    RecebimentoCompra,
    RecebimentoItem,
    RequisicaoCompra,
    RequisicaoItem,
    SaldoLote,
    SaldoProduto,
    TransferenciaEstoque,
    TransferenciaItem,
)
from app.estoque.schemas import (
    AjusteEstoqueIn,
    CategoriaEstoqueIn,
    FornecedorEstoqueEdicao,
    FornecedorEstoqueIn,
    InventarioFisicoIn,
    InventarioItemIn,
    KitEstoqueIn,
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


# ============================================================================
# Helpers internos
# ============================================================================

def _obter_unidade(db: Session, unidade_id: int) -> Unidade:
    unidade = db.get(Unidade, unidade_id)
    if unidade is None:
        raise NaoEncontrado("Unidade não encontrada.")
    return unidade


def _obter_produto(db: Session, produto_id: int) -> ProdutoEstoque:
    produto = db.get(ProdutoEstoque, produto_id)
    if produto is None:
        raise NaoEncontrado("Produto não encontrado.")
    return produto


def _validar_lote_para_consumo(db: Session, lote: Optional[LoteEstoque]) -> LoteEstoque:
    if lote is None:
        raise RegraViolada("Lote não encontrado.")
    if lote.status != enums.StatusLote.ATIVO:
        raise RegraViolada(f"Lote não está disponível para consumo (status: {lote.status}).")
    if lote.data_validade is not None and lote.data_validade < date.today():
        raise RegraViolada("Não é permitido consumir lote vencido.")
    return lote


def _travar_saldo_produto(db: Session, produto_id: int, unidade_id: int) -> SaldoProduto:
    saldo = (
        db.query(SaldoProduto)
        .options(noload(SaldoProduto.produto), noload(SaldoProduto.unidade))
        .filter(SaldoProduto.produto_id == produto_id, SaldoProduto.unidade_id == unidade_id)
        .with_for_update()
        .first()
    )
    if saldo is None:
        saldo = SaldoProduto(
            produto_id=produto_id,
            unidade_id=unidade_id,
            saldo_disponivel=0,
            saldo_reservado=0,
            saldo_em_transito=0,
        )
        db.add(saldo)
        db.flush()
    return saldo


def _travar_saldo_lote(
    db: Session, lote_id: int, unidade_id: int, local_id: Optional[int]
) -> SaldoLote:
    saldo = (
        db.query(SaldoLote)
        .options(noload(SaldoLote.lote), noload(SaldoLote.unidade))
        .filter(
            SaldoLote.lote_id == lote_id,
            SaldoLote.unidade_id == unidade_id,
            SaldoLote.local_id == local_id,  # type: ignore[arg-type]
        )
        .with_for_update()
        .first()
    )
    if saldo is None:
        saldo = SaldoLote(
            lote_id=lote_id,
            unidade_id=unidade_id,
            local_id=local_id,
            quantidade=0,
        )
        db.add(saldo)
        db.flush()
    return saldo


def _aplicar_saldo_produto(
    saldo: SaldoProduto, tipo: str, quantidade: int
) -> None:
    """Aplica o efeito de um tipo de movimentação no saldo agregado do produto."""
    entradas_disponivel = {
        enums.TipoMovimentacao.ENTRADA_COMPRA,
        enums.TipoMovimentacao.ENTRADA_DEVOLUCAO,
        enums.TipoMovimentacao.AJUSTE_POSITIVO,
        enums.TipoMovimentacao.TRANSFERENCIA_ENTRADA,
        enums.TipoMovimentacao.DESBLOQUEIO,
    }
    saidas_disponivel = {
        enums.TipoMovimentacao.SAIDA_CONSUMO,
        enums.TipoMovimentacao.SAIDA_PERDA,
        enums.TipoMovimentacao.AJUSTE_NEGATIVO,
        enums.TipoMovimentacao.TRANSFERENCIA_SAIDA,
        enums.TipoMovimentacao.DEVOLUCAO_FORNECEDOR,
        enums.TipoMovimentacao.BLOQUEIO,
    }
    transito_saida = {enums.TipoMovimentacao.TRANSFERENCIA_SAIDA}
    transito_entrada = {enums.TipoMovimentacao.TRANSFERENCIA_ENTRADA}

    if tipo == enums.TipoMovimentacao.RESERVA:
        saldo.saldo_disponivel -= quantidade
        saldo.saldo_reservado += quantidade
    elif tipo == enums.TipoMovimentacao.LIBERACAO_RESERVA:
        saldo.saldo_disponivel += quantidade
        saldo.saldo_reservado -= quantidade
    elif tipo in entradas_disponivel:
        saldo.saldo_disponivel += quantidade
    elif tipo in saidas_disponivel:
        saldo.saldo_disponivel -= quantidade
    elif tipo in transito_saida:
        saldo.saldo_disponivel -= quantidade
        saldo.saldo_em_transito += quantidade
    elif tipo in transito_entrada:
        saldo.saldo_em_transito -= quantidade
        saldo.saldo_disponivel += quantidade

    if saldo.saldo_disponivel < 0:
        raise RegraViolada("Saldo disponível insuficiente para esta operação.")
    if saldo.saldo_reservado < 0:
        raise RegraViolada("Saldo reservado insuficiente para esta operação.")
    if saldo.saldo_em_transito < 0:
        raise RegraViolada("Saldo em trânsito insuficiente para esta operação.")


def _aplicar_saldo_lote(
    saldo: SaldoLote, tipo: str, quantidade: int
) -> None:
    if tipo in {
        enums.TipoMovimentacao.ENTRADA_COMPRA,
        enums.TipoMovimentacao.ENTRADA_DEVOLUCAO,
        enums.TipoMovimentacao.AJUSTE_POSITIVO,
        enums.TipoMovimentacao.TRANSFERENCIA_ENTRADA,
        enums.TipoMovimentacao.LIBERACAO_RESERVA,
        enums.TipoMovimentacao.DESBLOQUEIO,
    }:
        saldo.quantidade += quantidade
    elif tipo in {
        enums.TipoMovimentacao.SAIDA_CONSUMO,
        enums.TipoMovimentacao.SAIDA_PERDA,
        enums.TipoMovimentacao.AJUSTE_NEGATIVO,
        enums.TipoMovimentacao.TRANSFERENCIA_SAIDA,
        enums.TipoMovimentacao.RESERVA,
        enums.TipoMovimentacao.DEVOLUCAO_FORNECEDOR,
        enums.TipoMovimentacao.BLOQUEIO,
    }:
        saldo.quantidade -= quantidade
        if saldo.quantidade < 0:
            raise RegraViolada("Saldo do lote insuficiente para esta operação.")
    elif tipo == enums.TipoMovimentacao.TRANSFERENCIA_ENTRADA:
        saldo.quantidade += quantidade


def _gravar_movimentacao(
    db: Session,
    *,
    produto_id: int,
    unidade_id: int,
    tipo: str,
    quantidade: int,
    lote_id: Optional[int] = None,
    local_id: Optional[int] = None,
    custo_unitario_centavos: Optional[int] = None,
    custo_total_centavos: Optional[int] = None,
    documento_referencia: str = "",
    motivo: str = "",
    observacoes: str = "",
    operacao_origem: str = "",
    chave_idempotencia: Optional[str] = None,
    usuario_id: Optional[int] = None,
) -> MovimentacaoEstoque:
    """Cria o registro imutável de movimentação (sem commit)."""
    movimentacao = MovimentacaoEstoque(
        produto_id=produto_id,
        lote_id=lote_id,
        unidade_id=unidade_id,
        local_id=local_id,
        tipo=tipo,
        quantidade=quantidade,
        custo_unitario_centavos=custo_unitario_centavos,
        custo_total_centavos=custo_total_centavos,
        documento_referencia=documento_referencia,
        motivo=motivo,
        observacoes=observacoes,
        operacao_origem=operacao_origem,
        chave_idempotencia=chave_idempotencia,
        usuario_id=usuario_id,
    )
    db.add(movimentacao)
    db.flush()
    return movimentacao


def _auditar(
    db: Session,
    *,
    acao: str,
    entidade: str,
    entidade_id: Optional[int],
    unidade_id: Optional[int],
    usuario_id: Optional[int],
    perfil: Optional[str],
    detalhes: dict,
) -> None:
    registro = RegistroAuditoria(
        usuario_id=usuario_id,
        perfil=perfil or "sistema",
        acao=acao,
        entidade=entidade,
        entidade_id=entidade_id,
        unidade_id=unidade_id,
        detalhes=detalhes or {},
    )
    db.add(registro)


# ============================================================================
# Categorias
# ==========================================================================

def listar_categorias(db: Session, q: str | None = None, ordem: str = "nome"):
    from app.core.texto import normalizar

    consulta = select(CategoriaEstoque)
    if q:
        consulta = consulta.where(CategoriaEstoque.nome_busca.contains(normalizar(q)))
    coluna = getattr(CategoriaEstoque, {"nome": "nome_busca", "-nome": "nome_busca", "recentes": "criado_em"}.get(ordem, "nome_busca"))
    direcao = desc_para(ordem)
    return db.scalars(consulta.order_by(direcao(coluna), CategoriaEstoque.id)).all()


def desc_para(ordem: str):
    from sqlalchemy import desc, asc

    return desc if ordem in ("-nome", "recentes") else asc


def criar_categoria(db: Session, dados: CategoriaEstoqueIn, usuario_id: Optional[int], perfil: Optional[str]) -> CategoriaEstoque:
    from app.core.texto import normalizar

    nome = dados.nome.strip()
    existente = db.scalar(
        select(CategoriaEstoque).where(CategoriaEstoque.nome_busca == normalizar(nome))
    )
    if existente:
        raise Conflito("Já existe uma categoria com este nome.")
    categoria = CategoriaEstoque(
        nome=nome,
        nome_busca=normalizar(nome),
        categoria_pai_id=dados.categoria_pai_id,
    )
    db.add(categoria)
    db.flush()
    _auditar(
        db,
        acao="estoque.categoria.criar",
        entidade="categoria",
        entidade_id=categoria.id,
        unidade_id=None,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"nome": nome, "categoria_pai_id": dados.categoria_pai_id},
    )
    return categoria


def editar_categoria(
    db: Session, categoria_id: int, dados: CategoriaEstoqueIn, usuario_id: Optional[int], perfil: Optional[str]
) -> CategoriaEstoque:
    from app.core.texto import normalizar

    categoria = db.get(CategoriaEstoque, categoria_id)
    if categoria is None:
        raise NaoEncontrado("Categoria não encontrada.")
    nome = dados.nome.strip()
    if normalizar(nome) != categoria.nome_busca:
        existente = db.scalar(
            select(CategoriaEstoque).where(
                CategoriaEstoque.nome_busca == normalizar(nome), CategoriaEstoque.id != categoria_id
            )
        )
        if existente:
            raise Conflito("Já existe uma categoria com este nome.")
    categoria.nome = nome
    categoria.nome_busca = normalizar(nome)
    categoria.categoria_pai_id = dados.categoria_pai_id
    db.flush()
    _auditar(
        db,
        acao="estoque.categoria.editar",
        entidade="categoria",
        entidade_id=categoria.id,
        unidade_id=None,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"nome": nome, "categoria_pai_id": dados.categoria_pai_id},
    )
    return categoria


# ============================================================================
# Produtos
# ==========================================================================


def listar_produtos(db: Session, q: str | None = None, ordem: str = "nome"):
    from app.core.texto import normalizar

    consulta = select(ProdutoEstoque)
    if q:
        consulta = consulta.where(ProdutoEstoque.nome_busca.contains(normalizar(q)))
    coluna = getattr(
        ProdutoEstoque, {"nome": "nome_busca", "-nome": "nome_busca", "recentes": "criado_em"}.get(ordem, "nome_busca")
    )
    direcao = desc_para(ordem)
    return db.scalars(consulta.order_by(direcao(coluna), ProdutoEstoque.id)).all()


def obter_produto(db: Session, produto_id: int) -> ProdutoEstoque:
    return _obter_produto(db, produto_id)


def criar_produto(
    db: Session, dados: ProdutoEstoqueIn, usuario_id: Optional[int], perfil: Optional[str]
) -> ProdutoEstoque:
    from app.core.texto import normalizar

    if dados.codigo_barras:
        existente = db.scalar(
            select(ProdutoEstoque.id).where(ProdutoEstoque.codigo_barras == dados.codigo_barras)
        )
        if existente:
            raise Conflito("Já existe um produto com este código de barras.")
    existente = db.scalar(
        select(ProdutoEstoque.id).where(ProdutoEstoque.codigo_interno == dados.codigo_interno)
    )
    if existente:
        raise Conflito("Já existe um produto com este código interno.")
    produto = ProdutoEstoque(
        codigo_interno=dados.codigo_interno,
        codigo_barras=dados.codigo_barras,
        nome=dados.nome.strip(),
        nome_busca=normalizar(dados.nome),
        descricao=dados.descricao,
        categoria_id=dados.categoria_id,
        fabricante=dados.fabricante,
        marca=dados.marca,
        unidade_medida=dados.unidade_medida,
        unidade_compra=dados.unidade_compra,
        fator_conversao=dados.fator_conversao,
        estoque_minimo=dados.estoque_minimo,
        estoque_maximo=dados.estoque_maximo,
        ponto_reposicao=dados.ponto_reposicao,
        controle_lote=dados.controle_lote,
        controle_validade=dados.controle_validade,
        armazenamento_especial=dados.armazenamento_especial,
        observacoes=dados.observacoes,
        criado_por_id=usuario_id,
    )
    db.add(produto)
    db.flush()

    # Cria saldo zerado para o produto em todas as unidades existentes,
    # de modo que consultas de saldo abaixo do mínimo enxergam produtos sem movimentações.
    unidades = db.scalars(select(Unidade.id)).all()
    for unidade_id in unidades:
        db.add(
            SaldoProduto(
                produto_id=produto.id,
                unidade_id=unidade_id,
                saldo_disponivel=0,
                saldo_reservado=0,
                saldo_em_transito=0,
            )
        )
    db.flush()
    _auditar(
        db,
        acao=enums.ACAO_PRODUTO_CRIAR,
        entidade="produto",
        entidade_id=produto.id,
        unidade_id=None,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={
            "codigo_interno": produto.codigo_interno,
            "nome": produto.nome,
            "categoria_id": produto.categoria_id,
        },
    )
    return produto


def editar_produto(
    db: Session, produto_id: int, dados: ProdutoEstoqueEdicao, usuario_id: Optional[int], perfil: Optional[str]
) -> ProdutoEstoque:
    from app.core.texto import normalizar

    produto = _obter_produto(db, produto_id)
    valores = dados.model_dump(exclude_unset=True)
    if "codigo_barras" in valores and valores["codigo_barras"] is not None:
        existente = db.scalar(
            select(ProdutoEstoque.id).where(
                ProdutoEstoque.codigo_barras == valores["codigo_barras"], ProdutoEstoque.id != produto_id
            )
        )
        if existente:
            raise Conflito("Já existe um produto com este código de barras.")
    if "codigo_interno" in valores and valores["codigo_interno"] is not None:
        existente = db.scalar(
            select(ProdutoEstoque.id).where(
                ProdutoEstoque.codigo_interno == valores["codigo_interno"], ProdutoEstoque.id != produto_id
            )
        )
        if existente:
            raise Conflito("Já existe um produto com este código interno.")
    alterados = []
    for campo, valor in valores.items():
        antigo = getattr(produto, campo)
        if antigo != valor:
            setattr(produto, campo, valor)
            alterados.append(campo)
    if "nome" in alterados:
        produto.nome_busca = normalizar(produto.nome)
    db.flush()
    _auditar(
        db,
        acao=enums.ACAO_PRODUTO_EDITAR,
        entidade="produto",
        entidade_id=produto.id,
        unidade_id=None,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"alterados": alterados},
    )
    return produto


def desativar_produto(
    db: Session, produto_id: int, usuario_id: Optional[int], perfil: Optional[str]
) -> ProdutoEstoque:
    """Produtos com movimentações históricas são desativados, não excluídos."""
    produto = _obter_produto(db, produto_id)
    tem_mov = db.scalar(
        select(MovimentacaoEstoque.id).where(MovimentacaoEstoque.produto_id == produto_id).limit(1)
    )
    if tem_mov:
        # ainda pode ser desativado, mas não excluído (a exclusão física é impedida por design)
        pass
    produto.ativo = False
    db.flush()
    _auditar(
        db,
        acao=enums.ACAO_PRODUTO_DESATIVAR,
        entidade="produto",
        entidade_id=produto.id,
        unidade_id=None,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"nome": produto.nome},
    )
    return produto


# ============================================================================
# Fornecedores
# ==========================================================================


def listar_fornecedores(db: Session, q: str | None = None, ordem: str = "nome"):
    from app.core.texto import normalizar

    consulta = select(FornecedorEstoque)
    if q:
        consulta = consulta.where(FornecedorEstoque.razao_social.contains(normalizar(q)))
    coluna = getattr(FornecedorEstoque, {"nome": "razao_social", "-nome": "razao_social", "recentes": "criado_em"}.get(ordem, "razao_social"))
    direcao = desc_para(ordem)
    return db.scalars(consulta.order_by(direcao(coluna), FornecedorEstoque.id)).all()


def criar_fornecedor(
    db: Session, dados: FornecedorEstoqueIn, usuario_id: Optional[int], perfil: Optional[str]
) -> FornecedorEstoque:
    if dados.cnpj:
        existente = db.scalar(
            select(FornecedorEstoque.id).where(FornecedorEstoque.cnpj == dados.cnpj)
        )
        if existente:
            raise Conflito("Já existe um fornecedor com este CNPJ.")
    fornecedor = FornecedorEstoque(**dados.model_dump())
    db.add(fornecedor)
    db.flush()
    _auditar(
        db,
        acao=enums.ACAO_FORNECEDOR_CRIAR,
        entidade="fornecedor",
        entidade_id=fornecedor.id,
        unidade_id=None,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"razao_social": fornecedor.razao_social, "cnpj": fornecedor.cnpj},
    )
    return fornecedor


def editar_fornecedor(
    db: Session, fornecedor_id: int, dados: FornecedorEstoqueEdicao, usuario_id: Optional[int], perfil: Optional[str]
) -> FornecedorEstoque:
    fornecedor = db.get(FornecedorEstoque, fornecedor_id)
    if fornecedor is None:
        raise NaoEncontrado("Fornecedor não encontrado.")
    valores = dados.model_dump(exclude_unset=True)
    if "cnpj" in valores and valores["cnpj"] is not None:
        existente = db.scalar(
            select(FornecedorEstoque.id).where(
                FornecedorEstoque.cnpj == valores["cnpj"], FornecedorEstoque.id != fornecedor_id
            )
        )
        if existente:
            raise Conflito("Já existe um fornecedor com este CNPJ.")
    alterados = []
    for campo, valor in valores.items():
        if getattr(fornecedor, campo) != valor:
            setattr(fornecedor, campo, valor)
            alterados.append(campo)
    db.flush()
    _auditar(
        db,
        acao=enums.ACAO_FORNECEDOR_EDITAR,
        entidade="fornecedor",
        entidade_id=fornecedor.id,
        unidade_id=None,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"alterados": alterados},
    )
    return fornecedor


# ============================================================================
# Locais de armazenamento
# ==========================================================================


def listar_locais(db: Session, unidade_id: int):
    consulta = select(LocalArmazenamento).where(
        LocalArmazenamento.unidade_id == unidade_id
    )
    return db.scalars(consulta.order_by(LocalArmazenamento.nome)).all()


def criar_local(db: Session, dados: LocalArmazenamentoIn) -> LocalArmazenamento:
    _obter_unidade(db, dados.unidade_id)
    local = LocalArmazenamento(**dados.model_dump())
    db.add(local)
    db.flush()
    return local


# ============================================================================
# Saldos
# ==========================================================================


def listar_saldos_produto(
    db: Session, unidade_id: Optional[int] = None, produto_id: Optional[int] = None, abaixo_minimo: bool = False
):
    consulta = select(SaldoProduto)
    if unidade_id is not None:
        consulta = consulta.where(SaldoProduto.unidade_id == unidade_id)
    if produto_id is not None:
        consulta = consulta.where(SaldoProduto.produto_id == produto_id)
    if abaixo_minimo:
        consulta = consulta.join(ProdutoEstoque).where(
            SaldoProduto.saldo_disponivel < ProdutoEstoque.estoque_minimo
        )
    return db.scalars(consulta.order_by(SaldoProduto.produto_id)).all()


def listar_saldos_lote(db: Session, lote_id: Optional[int] = None, unidade_id: Optional[int] = None):
    consulta = select(SaldoLote)
    if lote_id is not None:
        consulta = consulta.where(SaldoLote.lote_id == lote_id)
    if unidade_id is not None:
        consulta = consulta.where(SaldoLote.unidade_id == unidade_id)
    return db.scalars(consulta.order_by(SaldoLote.lote_id)).all()


# ============================================================================
# Lotes
# ==========================================================================


def listar_lotes(db: Session, produto_id: Optional[int] = None, unidade_id: Optional[int] = None, apenas_ativos: bool = False):
    consulta = select(LoteEstoque)
    if produto_id is not None:
        consulta = consulta.where(LoteEstoque.produto_id == produto_id)
    if unidade_id is not None:
        consulta = consulta.where(LoteEstoque.unidade_id == unidade_id)
    if apenas_ativos:
        consulta = consulta.where(LoteEstoque.status == enums.StatusLote.ATIVO)
    return db.scalars(consulta.order_by(LoteEstoque.data_validade.nullslast(), LoteEstoque.id)).all()


def obter_lote(db: Session, lote_id: int) -> LoteEstoque:
    lote = db.get(LoteEstoque, lote_id)
    if lote is None:
        raise NaoEncontrado("Lote não encontrado.")
    return lote


def bloquear_lote(
    db: Session, lote_id: int, usuario_id: Optional[int], perfil: Optional[str], motivo: str = ""
) -> LoteEstoque:
    lote = obter_lote(db, lote_id)
    lote.status = enums.StatusLote.BLOQUEADO
    db.flush()
    _auditar(
        db,
        acao=enums.ACAO_LOTE_BLOQUEAR,
        entidade="lote",
        entidade_id=lote.id,
        unidade_id=lote.unidade_id,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"status": lote.status, "motivo": motivo},
    )
    return lote


def desbloquear_lote(
    db: Session, lote_id: int, usuario_id: Optional[int], perfil: Optional[str]
) -> LoteEstoque:
    lote = obter_lote(db, lote_id)
    lote.status = enums.StatusLote.ATIVO
    db.flush()
    _auditar(
        db,
        acao=enums.ACAO_LOTE_DESBLOQUEAR,
        entidade="lote",
        entidade_id=lote.id,
        unidade_id=lote.unidade_id,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"status": lote.status},
    )
    return lote


def colocar_quarentena(
    db: Session, lote_id: int, usuario_id: Optional[int], perfil: Optional[str]
) -> LoteEstoque:
    lote = obter_lote(db, lote_id)
    lote.status = enums.StatusLote.QUARENTENA
    db.flush()
    _auditar(
        db,
        acao=enums.ACAO_LOTE_QUARENTENA,
        entidade="lote",
        entidade_id=lote.id,
        unidade_id=lote.unidade_id,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"status": lote.status},
    )
    return lote


# ============================================================================
# Movimentações (core)
# ==========================================================================


def registrar_movimentacao(
    db: Session,
    *,
    produto_id: int,
    unidade_id: int,
    tipo: str,
    quantidade: int,
    lote_id: Optional[int] = None,
    local_id: Optional[int] = None,
    custo_unitario_centavos: Optional[int] = None,
    custo_total_centavos: Optional[int] = None,
    documento_referencia: str = "",
    motivo: str = "",
    observacoes: str = "",
    operacao_origem: str = "",
    chave_idempotencia: Optional[str] = None,
    usuario_id: Optional[int] = None,
    perfil: Optional[str] = None,
) -> MovimentacaoEstoque:
    """Registra uma movimentação e atualiza saldos de produto e lote na mesma transação.

    Bloqueia as linhas de saldo (`FOR UPDATE`) para impedir saldo negativo sob
    concorrência. Não faz commit.
    """
    if quantidade <= 0:
        raise RegraViolada("A quantidade deve ser maior que zero.")
    _obter_produto(db, produto_id)
    _obter_unidade(db, unidade_id)

    if chave_idempotencia:
        ja_existe = db.scalar(
            select(MovimentacaoEstoque.id).where(MovimentacaoEstoque.chave_idempotencia == chave_idempotencia)
        )
        if ja_existe:
            raise Conflito("Esta movimentação já foi lançada (idempotência).")

    # Trava saldos antes de alterar (ordem fixa evita deadlock: produto/unidade, depois lote/unidade/local)
    saldo_produto = _travar_saldo_produto(db, produto_id, unidade_id)
    saldo_lote = None
    if lote_id is not None:
        lote = obter_lote(db, lote_id)
        if lote.unidade_id != unidade_id:
            raise RegraViolada("O lote não pertence à unidade informada.")
        saldo_lote = _travar_saldo_lote(db, lote_id, unidade_id, local_id)

    _aplicar_saldo_produto(saldo_produto, tipo, quantidade)
    if saldo_lote is not None:
        _aplicar_saldo_lote(saldo_lote, tipo, quantidade)
        # atualiza quantidade_atual do lote quando houver saldo_lote
        lote_obj = db.get(LoteEstoque, lote_id)
        if lote_obj is not None:
            lote_obj.quantidade_atual = saldo_lote.quantidade

    movimentacao = _gravar_movimentacao(
        db,
        produto_id=produto_id,
        unidade_id=unidade_id,
        tipo=tipo,
        quantidade=quantidade,
        lote_id=lote_id,
        local_id=local_id,
        custo_unitario_centavos=custo_unitario_centavos,
        custo_total_centavos=custo_total_centavos,
        documento_referencia=documento_referencia,
        motivo=motivo,
        observacoes=observacoes,
        operacao_origem=operacao_origem,
        chave_idempotencia=chave_idempotencia,
        usuario_id=usuario_id,
    )
    _auditar(
        db,
        acao=enums.ACAO_MOVIMENTACAO_CRIAR,
        entidade="movimentacao",
        entidade_id=movimentacao.id,
        unidade_id=unidade_id,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={
            "produto_id": produto_id,
            "lote_id": lote_id,
            "tipo": tipo,
            "quantidade": quantidade,
            "chave_idempotencia": chave_idempotencia,
        },
    )
    db.flush()
    return movimentacao


def consumo_fefo(
    db: Session,
    *,
    produto_id: int,
    unidade_id: int,
    quantidade: int,
    local_id: Optional[int] = None,
    documento_referencia: str = "",
    motivo: str = "",
    usuario_id: Optional[int] = None,
    perfil: Optional[str] = None,
) -> list[MovimentacaoEstoque]:
    """Consome `quantidade` de um produto respeitando FEFO (validade mais próxima primeiro).

    Só consome lotes ativos, não vencidos, com saldo > 0. Retorna as movimentações geradas.
    """
    if quantidade <= 0:
        raise RegraViolada("A quantidade deve ser maior que zero.")
    _obter_produto(db, produto_id)
    _obter_unidade(db, unidade_id)

    lotes = (
        db.query(LoteEstoque)
        .options(
            noload(LoteEstoque.produto),
            noload(LoteEstoque.fornecedor),
            noload(LoteEstoque.unidade),
            noload(LoteEstoque.local),
        )
        .filter(
            LoteEstoque.produto_id == produto_id,
            LoteEstoque.unidade_id == unidade_id,
            LoteEstoque.status == enums.StatusLote.ATIVO,
        )
        .order_by(LoteEstoque.data_validade.asc().nullslast(), LoteEstoque.id.asc())
        .with_for_update()
        .all()
    )
    restante = quantidade
    movs: list[MovimentacaoEstoque] = []
    hoje = date.today()
    for lote in lotes:
        if restante <= 0:
            break
        if lote.data_validade is not None and lote.data_validade < hoje:
            continue  # vencido: não consome (mesmo que esteja marcado ativo por atraso)
        saldo_lote = _travar_saldo_lote(db, lote.id, unidade_id, lote.local_id)
        disponivel = saldo_lote.quantidade
        if disponivel <= 0:
            continue
        usar = min(restante, disponivel)
        _aplicar_saldo_lote(saldo_lote, enums.TipoMovimentacao.SAIDA_CONSUMO, usar)
        lote.quantidade_atual = saldo_lote.quantidade
        _aplicar_saldo_produto(
            _travar_saldo_produto(db, produto_id, unidade_id),
            enums.TipoMovimentacao.SAIDA_CONSUMO,
            usar,
        )
        mov = _gravar_movimentacao(
            db,
            produto_id=produto_id,
            unidade_id=unidade_id,
            tipo=enums.TipoMovimentacao.SAIDA_CONSUMO,
            quantidade=usar,
            lote_id=lote.id,
            local_id=local_id or lote.local_id,
            documento_referencia=documento_referencia,
            motivo=motivo or "consumo",
            operacao_origem="consumo_clinico",
            usuario_id=usuario_id,
        )
        _auditar(
            db,
            acao=enums.ACAO_CONSUMO_CONFIRMAR,
            entidade="movimentacao",
            entidade_id=mov.id,
            unidade_id=unidade_id,
            usuario_id=usuario_id,
            perfil=perfil,
            detalhes={
                "produto_id": produto_id,
                "lote_id": lote.id,
                "quantidade": usar,
                "documento_referencia": documento_referencia,
            },
        )
        movs.append(mov)
        restante -= usar

    if restante > 0:
        raise RegraViolada(f"Saldo insuficiente em lotes ativos. Faltam {restante} unidade(s).")

    db.flush()
    return movs


def reservar(
    db: Session,
    *,
    produto_id: int,
    unidade_id: int,
    quantidade: int,
    lote_id: Optional[int] = None,
    local_id: Optional[int] = None,
    motivo: str = "",
    usuario_id: Optional[int] = None,
    perfil: Optional[str] = None,
) -> MovimentacaoEstoque:
    """Reserva estoque: diminui disponível, aumenta reservado (saldo total inalterado)."""
    return registrar_movimentacao(
        db,
        produto_id=produto_id,
        unidade_id=unidade_id,
        tipo=enums.TipoMovimentacao.RESERVA,
        quantidade=quantidade,
        lote_id=lote_id,
        local_id=local_id,
        motivo=motivo or "reserva",
        operacao_origem="reserva",
        usuario_id=usuario_id,
    )


def liberar_reserva(
    db: Session,
    *,
    produto_id: int,
    unidade_id: int,
    quantidade: int,
    lote_id: Optional[int] = None,
    local_id: Optional[int] = None,
    motivo: str = "",
    usuario_id: Optional[int] = None,
    perfil: Optional[str] = None,
) -> MovimentacaoEstoque:
    """Libera uma reserva: aumenta disponível, diminui reservado."""
    return registrar_movimentacao(
        db,
        produto_id=produto_id,
        unidade_id=unidade_id,
        tipo=enums.TipoMovimentacao.LIBERACAO_RESERVA,
        quantidade=quantidade,
        lote_id=lote_id,
        local_id=local_id,
        motivo=motivo or "liberacao_reserva",
        operacao_origem="liberacao_reserva",
        usuario_id=usuario_id,
    )


def listar_movimentacoes(
    db: Session,
    produto_id: Optional[int] = None,
    lote_id: Optional[int] = None,
    unidade_id: Optional[int] = None,
    tipo: Optional[str] = None,
    data_inicio: Optional[date] = None,
    data_fim: Optional[date] = None,
):
    consulta = select(MovimentacaoEstoque)
    if produto_id is not None:
        consulta = consulta.where(MovimentacaoEstoque.produto_id == produto_id)
    if lote_id is not None:
        consulta = consulta.where(MovimentacaoEstoque.lote_id == lote_id)
    if unidade_id is not None:
        consulta = consulta.where(MovimentacaoEstoque.unidade_id == unidade_id)
    if tipo:
        consulta = consulta.where(MovimentacaoEstoque.tipo == tipo)
    if data_inicio is not None:
        consulta = consulta.where(MovimentacaoEstoque.criado_em >= data_inicio)
    if data_fim is not None:
        consulta = consulta.where(MovimentacaoEstoque.criado_em < data_fim)
    return db.scalars(consulta.order_by(MovimentacaoEstoque.criado_em.desc(), MovimentacaoEstoque.id.desc())).all()


# ============================================================================
# Kits
# ==========================================================================


def listar_kits(db: Session, unidade_id: Optional[int] = None, apenas_ativos: bool = False):
    consulta = select(KitEstoque)
    if unidade_id is not None:
        consulta = consulta.where(KitEstoque.unidade_id == unidade_id)
    if apenas_ativos:
        consulta = consulta.where(KitEstoque.ativo.is_(True))
    return db.scalars(consulta.order_by(KitEstoque.nome)).all()


def criar_kit(db: Session, dados: KitEstoqueIn, usuario_id: Optional[int], perfil: Optional[str]) -> KitEstoque:
    kit = KitEstoque(
        nome=dados.nome.strip(),
        descricao=dados.descricao,
        tipo_consulta_id=dados.tipo_consulta_id,
        procedimento=dados.procedimento,
        unidade_id=dados.unidade_id,
    )
    db.add(kit)
    db.flush()
    for item in dados.itens:
        db.add(
            KitItem(
                kit_id=kit.id,
                produto_id=item.produto_id,
                quantidade=item.quantidade,
                unidade_medida=item.unidade_medida,
            )
        )
    db.flush()
    _auditar(
        db,
        acao="estoque.kit.criar",
        entidade="kit",
        entidade_id=kit.id,
        unidade_id=dados.unidade_id,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"nome": kit.nome, "itens": len(dados.itens)},
    )
    return kit


# ============================================================================
# Requisições de compra
# ==========================================================================


def criar_requisicao(
    db: Session, dados: RequisicaoCompraIn, usuario_id: int, perfil: Optional[str]
) -> RequisicaoCompra:
    _obter_unidade(db, dados.unidade_id)
    requisicao = RequisicaoCompra(
        unidade_id=dados.unidade_id,
        responsavel_id=usuario_id,
        justificativa=dados.justificativa.strip(),
        prioridade=dados.prioridade,
        status=enums.StatusRequisicao.RASCUNHO,
    )
    db.add(requisicao)
    db.flush()
    for item in dados.itens:
        _obter_produto(db, item.produto_id)
        db.add(
            RequisicaoItem(
                requisicao_id=requisicao.id,
                produto_id=item.produto_id,
                quantidade=item.quantidade,
                observacoes=item.observacoes,
            )
        )
    db.flush()
    _auditar(
        db,
        acao="estoque.requisicao.criar",
        entidade="requisicao",
        entidade_id=requisicao.id,
        unidade_id=dados.unidade_id,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"prioridade": dados.prioridade, "itens": len(dados.itens)},
    )
    return requisicao


def listar_requisicoes(db: Session, unidade_id: Optional[int] = None, status: Optional[str] = None):
    consulta = select(RequisicaoCompra)
    if unidade_id is not None:
        consulta = consulta.where(RequisicaoCompra.unidade_id == unidade_id)
    if status:
        consulta = consulta.where(RequisicaoCompra.status == status)
    return db.scalars(consulta.order_by(RequisicaoCompra.criado_em.desc())).all()


def aprovar_requisicao(
    db: Session, requisicao_id: int, usuario_id: int, perfil: Optional[str]
) -> RequisicaoCompra:
    requisicao = db.get(RequisicaoCompra, requisicao_id)
    if requisicao is None:
        raise NaoEncontrado("Requisição não encontrada.")
    if requisicao.status != enums.StatusRequisicao.EM_APROVACAO:
        raise RegraViolada("Somente requisições em aprovação podem ser aprovadas.")
    requisicao.status = enums.StatusRequisicao.APROVADA
    requisicao.atualizado_em = agora_utc()
    db.flush()
    _auditar(
        db,
        acao=enums.ACAO_REQUISICAO_APROVAR,
        entidade="requisicao",
        entidade_id=requisicao.id,
        unidade_id=requisicao.unidade_id,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"status": requisicao.status},
    )
    return requisicao


def rejeitar_requisicao(
    db: Session, requisicao_id: int, usuario_id: int, perfil: Optional[str]
) -> RequisicaoCompra:
    requisicao = db.get(RequisicaoCompra, requisicao_id)
    if requisicao is None:
        raise NaoEncontrado("Requisição não encontrada.")
    if requisicao.status != enums.StatusRequisicao.EM_APROVACAO:
        raise RegraViolada("Somente requisições em aprovação podem ser rejeitadas.")
    requisicao.status = enums.StatusRequisicao.REJEITADA
    requisicao.atualizado_em = agora_utc()
    db.flush()
    _auditar(
        db,
        acao=enums.ACAO_REQUISICAO_REJEITAR,
        entidade="requisicao",
        entidade_id=requisicao.id,
        unidade_id=requisicao.unidade_id,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"status": requisicao.status},
    )
    return requisicao


# ============================================================================
# Pedidos de compra
# ==========================================================================


def criar_pedido(
    db: Session, dados: PedidoCompraIn, usuario_id: int, perfil: Optional[str]
) -> PedidoCompra:
    _obter_unidade(db, dados.unidade_destino_id)
    fornecedor = db.get(FornecedorEstoque, dados.fornecedor_id)
    if fornecedor is None:
        raise NaoEncontrado("Fornecedor não encontrado.")
    subtotal = 0
    pedido = PedidoCompra(
        fornecedor_id=dados.fornecedor_id,
        unidade_destino_id=dados.unidade_destino_id,
        responsavel_id=usuario_id,
        desconto_centavos=dados.desconto_centavos,
        frete_centavos=dados.frete_centavos,
        condicoes_pagamento=dados.condicoes_pagamento,
        prazo_previsto=dados.prazo_previsto,
        status=enums.StatusPedido.RASCUNHO,
        subtotal_centavos=0,
        total_centavos=0,
    )
    db.add(pedido)
    db.flush()
    for item in dados.itens:
        _obter_produto(db, item.produto_id)
        db.add(
            PedidoItem(
                pedido_id=pedido.id,
                produto_id=item.produto_id,
                quantidade_pedida=item.quantidade_pedida,
                quantidade_recebida=0,
                preco_unitario_centavos=item.preco_unitario_centavos,
                desconto_centavos=item.desconto_centavos,
            )
        )
        subtotal += item.quantidade_pedida * item.preco_unitario_centavos - item.desconto_centavos
    pedido.subtotal_centavos = subtotal
    pedido.total_centavos = subtotal - pedido.desconto_centavos + pedido.frete_centavos
    db.flush()
    _auditar(
        db,
        acao=enums.ACAO_COMPRA_CRIAR,
        entidade="pedido_compra",
        entidade_id=pedido.id,
        unidade_id=dados.unidade_destino_id,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={
            "fornecedor_id": dados.fornecedor_id,
            "total_centavos": pedido.total_centavos,
            "itens": len(dados.itens),
        },
    )
    return pedido


def listar_pedidos(db: Session, unidade_id: Optional[int] = None, status: Optional[str] = None):
    consulta = select(PedidoCompra)
    if unidade_id is not None:
        consulta = consulta.where(PedidoCompra.unidade_destino_id == unidade_id)
    if status:
        consulta = consulta.where(PedidoCompra.status == status)
    return db.scalars(consulta.order_by(PedidoCompra.criado_em.desc())).all()


# ============================================================================
# Recebimento de compras
# ==========================================================================


def receber_compra(
    db: Session, dados: RecebimentoCompraIn, usuario_id: int, perfil: Optional[str]
) -> RecebimentoCompra:
    """Recebe um pedido (integral ou parcialmente), cria lotes e movimentações de entrada.

    Idempotente: um pedido só pode ter um recebimento confirmado por itens; repetir
    não duplica lançamentos graças ao controle de quantidade_recebida nos itens do pedido.
    """
    pedido = db.get(PedidoCompra, dados.pedido_id)
    if pedido is None:
        raise NaoEncontrado("Pedido não encontrado.")
    if pedido.status == enums.StatusPedido.RECEBIDO:
        raise RegraViolada("Este pedido já foi recebido integralmente.")
    if pedido.status == enums.StatusPedido.CANCELADO:
        raise RegraViolada("Pedido cancelado não pode ser recebido.")

    recebimento = RecebimentoCompra(
        pedido_id=dados.pedido_id,
        responsavel_id=usuario_id,
        documento_fiscal_referencia=dados.documento_fiscal_referencia,
        observacoes=dados.observacoes,
    )
    db.add(recebimento)
    db.flush()

    total_recebido_centavos = 0
    for item_dados in dados.itens:
        pedido_item = db.get(PedidoItem, item_dados.pedido_item_id)
        if pedido_item is None or pedido_item.pedido_id != pedido.id:
            raise NaoEncontrado("Item do pedido não encontrado.")
        limite = pedido_item.quantidade_pedida - pedido_item.quantidade_recebida
        if item_dados.quantidade_recebida > limite:
            raise RegraViolada(
                f"Quantidade recebida ({item_dados.quantidade_recebida}) excede o pendente ({limite}) para o item {pedido_item.produto_id}."
            )
        lote_id = None
        if item_dados.lote_id is None:
            # cria lote automaticamente a partir do número/data informados
            if not item_dados.numero_lote:
                raise RegraViolada("Informe o número do lote para produtos de entrada.")
            lote = LoteEstoque(
                produto_id=pedido_item.produto_id,
                fornecedor_id=pedido.fornecedor_id,
                numero_lote=item_dados.numero_lote,
                data_validade=item_dados.data_validade,
                quantidade_recebida=item_dados.quantidade_recebida,
                quantidade_atual=item_dados.quantidade_recebida,
                unidade_id=pedido.unidade_destino_id,
                documento_origem=dados.documento_fiscal_referencia or "pedido_compra",
                responsavel_recebimento_id=usuario_id,
                status=enums.StatusLote.ATIVO,
            )
            db.add(lote)
            db.flush()
            lote_id = lote.id
        else:
            lote = obter_lote(db, item_dados.lote_id)
            if lote.produto_id != pedido_item.produto_id:
                raise RegraViolada("O lote não corresponde ao produto do item do pedido.")

        recebimento_item = RecebimentoItem(
            recebimento_id=recebimento.id,
            pedido_item_id=pedido_item.id,
            quantidade_recebida=item_dados.quantidade_recebida,
            lote_id=lote_id,
            numero_lote=item_dados.numero_lote,
            data_validade=item_dados.data_validade,
            custo_unitario_centavos=item_dados.custo_unitario_centavos,
            status=item_dados.status,
        )
        db.add(recebimento_item)
        db.flush()

        # atualiza quantidade recebida do item do pedido
        pedido_item.quantidade_recebida += item_dados.quantidade_recebida

        # movimentação de entrada + saldo do produto/lote
        custo_total = item_dados.quantidade_recebida * item_dados.custo_unitario_centavos
        total_recebido_centavos += custo_total
        registrar_movimentacao(
            db,
            produto_id=pedido_item.produto_id,
            unidade_id=pedido.unidade_destino_id,
            tipo=enums.TipoMovimentacao.ENTRADA_COMPRA,
            quantidade=item_dados.quantidade_recebida,
            lote_id=lote_id,
            local_id=None,
            custo_unitario_centavos=item_dados.custo_unitario_centavos,
            custo_total_centavos=custo_total,
            documento_referencia=dados.documento_fiscal_referencia or str(pedido.id),
            motivo="recebimento_compra",
            operacao_origem="recebimento_compra",
            chave_idempotencia=f"recebimento_item_{recebimento_item.id}",
            usuario_id=usuario_id,
        )
        if lote_id is not None:
            # atualiza quantidade_atual do lote já refletida no saldo_lote por registrar_movimentacao
            lote_obj = db.get(LoteEstoque, lote_id)
            if lote_obj is not None:
                lote_obj.quantidade_atual = (
                    db.scalar(
                        select(SaldoLote.quantidade).where(
                            SaldoLote.lote_id == lote_id,
                            SaldoLote.unidade_id == pedido.unidade_destino_id,
                        )
                    )
                    or 0
                )

    # atualiza status do pedido
    todos_recebidos = all(
        item.quantidade_recebida >= item.quantidade_pedida for item in pedido.itens
    )
    qualquer_recebido = any(item.quantidade_recebida > 0 for item in pedido.itens)
    if todos_recebidos:
        pedido.status = enums.StatusPedido.RECEBIDO
    elif qualquer_recebido:
        pedido.status = enums.StatusPedido.PARCIALMENTE_RECEBIDO
    pedido.atualizado_em = agora_utc()

    _auditar(
        db,
        acao=enums.ACAO_COMPRA_RECEBER,
        entidade="recebimento",
        entidade_id=recebimento.id,
        unidade_id=pedido.unidade_destino_id,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={
            "pedido_id": pedido.id,
            "total_recebido_centavos": total_recebido_centavos,
            "itens": len(dados.itens),
        },
    )
    db.flush()
    return recebimento


# ============================================================================
# Transferências
# ==========================================================================


def criar_transferencia(
    db: Session, dados: TransferenciaEstoqueIn, usuario_id: int, perfil: Optional[str]
) -> TransferenciaEstoque:
    _obter_unidade(db, dados.unidade_origem_id)
    _obter_unidade(db, dados.unidade_destino_id)
    if dados.unidade_origem_id == dados.unidade_destino_id:
        raise RegraViolada("Unidade de origem e destino devem ser diferentes.")
    transferencia = TransferenciaEstoque(
        unidade_origem_id=dados.unidade_origem_id,
        unidade_destino_id=dados.unidade_destino_id,
        solicitante_id=usuario_id,
        status=enums.StatusTransferencia.SOLICITADA,
    )
    db.add(transferencia)
    db.flush()
    for item in dados.itens:
        _obter_produto(db, item.produto_id)
        db.add(
            TransferenciaItem(
                transferencia_id=transferencia.id,
                produto_id=item.produto_id,
                lote_id=item.lote_id,
                numero_lote=item.numero_lote or "",
                data_validade=item.data_validade,
                quantidade=item.quantidade,
            )
        )
    db.flush()
    _auditar(
        db,
        acao=enums.ACAO_TRANSFERENCIA_CRIAR,
        entidade="transferencia",
        entidade_id=transferencia.id,
        unidade_id=dados.unidade_origem_id,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={
            "unidade_origem_id": dados.unidade_origem_id,
            "unidade_destino_id": dados.unidade_destino_id,
            "itens": len(dados.itens),
        },
    )
    return transferencia


# ============================================================================
# Inventário físico
# ==========================================================================


def abrir_inventario(
    db: Session, dados: InventarioFisicoIn, usuario_id: int, perfil: Optional[str]
) -> InventarioFisico:
    _obter_unidade(db, dados.unidade_id)
    ja_aberto = db.scalar(
        select(InventarioFisico.id).where(
            InventarioFisico.unidade_id == dados.unidade_id,
            InventarioFisico.status == enums.StatusInventario.ABERTO,
        )
    )
    if ja_aberto:
        raise Conflito("Já existe um inventário aberto para esta unidade.")
    inventario = InventarioFisico(
        unidade_id=dados.unidade_id,
        responsavel_id=usuario_id,
        status=enums.StatusInventario.ABERTO,
        data_inicio=date.today(),
        observacoes=dados.observacoes,
    )
    db.add(inventario)
    db.flush()
    for item in dados.itens if hasattr(dados, "itens") else []:
        _obter_produto(db, item.produto_id)
        db.add(
            InventarioItem(
                inventario_id=inventario.id,
                produto_id=item.produto_id,
                lote_id=item.lote_id,
                quantidade_contada=item.quantidade_contada,
            )
        )
    db.flush()
    _auditar(
        db,
        acao=enums.ACAO_INVENTARIO_ABRIR,
        entidade="inventario",
        entidade_id=inventario.id,
        unidade_id=dados.unidade_id,
        usuario_id=usuario_id,
        perfil=perfil,
        detalhes={"data_inicio": inventario.data_inicio.isoformat()},
    )
    return inventario


# ============================================================================
# Indicadores / relatórios
# ==========================================================================


def indicadores(
    db: Session,
    unidade_id: Optional[int] = None,
    data_inicio: Optional[date] = None,
    data_fim: Optional[date] = None,
) -> dict:
    filtros = []
    if unidade_id is not None:
        filtros.append(MovimentacaoEstoque.unidade_id == unidade_id)
    if data_inicio is not None:
        filtros.append(MovimentacaoEstoque.criado_em >= data_inicio)
    if data_fim is not None:
        filtros.append(MovimentacaoEstoque.criado_em < data_fim)
    base = select(MovimentacaoEstoque)
    if filtros:
        base = base.where(*filtros)

    compras = db.scalar(
        select(func.coalesce(func.sum(MovimentacaoEstoque.custo_total_centavos), 0)).where(
            MovimentacaoEstoque.tipo == enums.TipoMovimentacao.ENTRADA_COMPRA, *filtros
        )
    )
    consumo = db.scalar(
        select(func.coalesce(func.sum(MovimentacaoEstoque.custo_total_centavos), 0)).where(
            MovimentacaoEstoque.tipo == enums.TipoMovimentacao.SAIDA_CONSUMO, *filtros
        )
    )
    perdas = db.scalar(
        select(func.coalesce(func.sum(MovimentacaoEstoque.custo_total_centavos), 0)).where(
            MovimentacaoEstoque.tipo == enums.TipoMovimentacao.SAIDA_PERDA, *filtros
        )
    )

    produtos_ativos = db.scalar(select(func.count(ProdutoEstoque.id)).where(ProdutoEstoque.ativo.is_(True)))
    abaixo_minimo = db.scalar(
        select(func.count(SaldoProduto.id)).join(ProdutoEstoque).where(
            SaldoProduto.saldo_disponivel < ProdutoEstoque.estoque_minimo,
            ProdutoEstoque.ativo.is_(True),
        )
    )

    return {
        "compras_periodo_centavos": compras or 0,
        "consumo_periodo_centavos": consumo or 0,
        "perdas_periodo_centavos": perdas or 0,
        "produtos_ativos": produtos_ativos or 0,
        "produtos_abaixo_minimo": abaixo_minimo or 0,
    }
