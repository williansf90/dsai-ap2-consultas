"""Rotas REST do módulo de estoque, compras e insumos clínicos."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session

from app.estoque import service
from app.estoque.enums import (
    StatusInventario,
    StatusItemRecebimento,
    StatusLote,
    StatusPedido,
    StatusRequisicao,
    StatusTransferencia,
    TipoMovimentacao,
)
from app.estoque.models import LocalArmazenamento
from app.estoque.schemas import (
    AjusteEstoqueIn,
    CategoriaEstoqueIn,
    CategoriaEstoqueOut,
    FornecedorEstoqueEdicao,
    FornecedorEstoqueIn,
    FornecedorEstoqueOut,
    InventarioFisicoIn,
    InventarioFisicoOut,
    InventarioItemIn,
    KitEstoqueIn,
    KitEstoqueOut,
    LocalArmazenamentoIn,
    LocalArmazenamentoOut,
    MovimentacaoEstoqueOut,
    PedidoCompraIn,
    PedidoCompraOut,
    ProdutoEstoqueEdicao,
    ProdutoEstoqueIn,
    ProdutoEstoqueOut,
    RecebimentoCompraIn,
    RecebimentoCompraOut,
    RequisicaoCompraIn,
    RequisicaoCompraOut,
    SaldoLoteOut,
    SaldoProdutoOut,
    TransferenciaEstoqueIn,
    TransferenciaEstoqueOut,
)
from app.core.db import get_db
from app.core.paginacao import Pagina, paginar
from app.core.erros import NaoEncontrado
from app.core.seguranca import exige_perfil, usuario_atual
from app.clinicas.models import Unidade
from app.auth.models import Usuario

router = APIRouter(tags=["estoque"])
so_admin = exige_perfil("admin")
equipe = exige_perfil("admin", "recepcao", "profissional")


def _pagina(db: Session, consulta, pagina: int, por_pagina: int = 50):
    return paginar(db, consulta, pagina, por_pagina)


# ============================================================================
# Usuário logado (helper para injetar id/perfil no service)
# ==========================================================================


def _contexto(usuario: Usuario):
    return usuario.id, usuario.perfil


# ============================================================================
# Categorias
# ==========================================================================


@router.get("/estoque/categorias", response_model=list[CategoriaEstoqueOut], dependencies=[Depends(equipe)])
def listar_categorias(
    q: Optional[str] = None,
    ordem: str = Query("nome"),
    db: Session = Depends(get_db),
):
    return service.listar_categorias(db, q=q, ordem=ordem)


@router.post(
    "/estoque/categorias",
    response_model=CategoriaEstoqueOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(so_admin)],
)
def criar_categoria(
    dados: CategoriaEstoqueIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.criar_categoria(db, dados, usuario_id, perfil)


@router.patch(
    "/estoque/categorias/{categoria_id}",
    response_model=CategoriaEstoqueOut,
    dependencies=[Depends(so_admin)],
)
def editar_categoria(
    categoria_id: int,
    dados: CategoriaEstoqueIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.editar_categoria(db, categoria_id, dados, usuario_id, perfil)


# ============================================================================
# Produtos
# ==========================================================================


@router.get("/estoque/produtos", response_model=list[ProdutoEstoqueOut], dependencies=[Depends(equipe)])
def listar_produtos(
    q: Optional[str] = None,
    ordem: str = Query("nome"),
    db: Session = Depends(get_db),
):
    return service.listar_produtos(db, q=q, ordem=ordem)


@router.post(
    "/estoque/produtos",
    response_model=ProdutoEstoqueOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(so_admin)],
)
def criar_produto(
    dados: ProdutoEstoqueIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.criar_produto(db, dados, usuario_id, perfil)


@router.get("/estoque/produtos/{produto_id}", response_model=ProdutoEstoqueOut, dependencies=[Depends(equipe)])
def obter_produto(produto_id: int, db: Session = Depends(get_db)):
    produto = service.obter_produto(db, produto_id)
    if produto is None:
        raise NaoEncontrado("Produto não encontrado.")
    return produto


@router.patch("/estoque/produtos/{produto_id}", response_model=ProdutoEstoqueOut, dependencies=[Depends(so_admin)])
def editar_produto(
    produto_id: int,
    dados: ProdutoEstoqueEdicao,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.editar_produto(db, produto_id, dados, usuario_id, perfil)


@router.post("/estoque/produtos/{produto_id}/desativar", response_model=ProdutoEstoqueOut, dependencies=[Depends(so_admin)])
def desativar_produto(
    produto_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.desativar_produto(db, produto_id, usuario_id, perfil)


# ============================================================================
# Fornecedores
# ==========================================================================


@router.get("/estoque/fornecedores", response_model=list[FornecedorEstoqueOut], dependencies=[Depends(equipe)])
def listar_fornecedores(
    q: Optional[str] = None,
    ordem: str = Query("nome"),
    db: Session = Depends(get_db),
):
    return service.listar_fornecedores(db, q=q, ordem=ordem)


@router.post(
    "/estoque/fornecedores",
    response_model=FornecedorEstoqueOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(so_admin)],
)
def criar_fornecedor(
    dados: FornecedorEstoqueIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.criar_fornecedor(db, dados, usuario_id, perfil)


@router.patch(
    "/estoque/fornecedores/{fornecedor_id}",
    response_model=FornecedorEstoqueOut,
    dependencies=[Depends(so_admin)],
)
def editar_fornecedor(
    fornecedor_id: int,
    dados: FornecedorEstoqueEdicao,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.editar_fornecedor(db, fornecedor_id, dados, usuario_id, perfil)


# ============================================================================
# Locais de armazenamento
# ==========================================================================


@router.get(
    "/estoque/unidades/{unidade_id}/locais",
    response_model=list[LocalArmazenamentoOut],
    dependencies=[Depends(equipe)],
)
def listar_locais(unidade_id: int, db: Session = Depends(get_db)):
    return service.listar_locais(db, unidade_id)


@router.post(
    "/estoque/locais",
    response_model=LocalArmazenamentoOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(so_admin)],
)
def criar_local(
    dados: LocalArmazenamentoIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    return service.criar_local(db, dados)


# ============================================================================
# Saldos
# ==========================================================================


@router.get(
    "/estoque/saldos/produto",
    response_model=list[SaldoProdutoOut],
    dependencies=[Depends(equipe)],
)
def saldos_produto(
    unidade_id: Optional[int] = None,
    produto_id: Optional[int] = None,
    abaixo_minimo: bool = False,
    db: Session = Depends(get_db),
):
    return service.listar_saldos_produto(
        db, unidade_id=unidade_id, produto_id=produto_id, abaixo_minimo=abaixo_minimo
    )


@router.get(
    "/estoque/saldos/lote",
    response_model=list[SaldoLoteOut],
    dependencies=[Depends(equipe)],
)
def saldos_lote(
    lote_id: Optional[int] = None,
    unidade_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    return service.listar_saldos_lote(db, lote_id=lote_id, unidade_id=unidade_id)


# ============================================================================
# Lotes
# ==========================================================================


@router.get("/estoque/lotes", dependencies=[Depends(equipe)])
def listar_lotes(
    produto_id: Optional[int] = None,
    unidade_id: Optional[int] = None,
    apenas_ativos: bool = False,
    db: Session = Depends(get_db),
):
    return service.listar_lotes(
        db, produto_id=produto_id, unidade_id=unidade_id, apenas_ativos=apenas_ativos
    )


@router.get("/estoque/lotes/{lote_id}", dependencies=[Depends(equipe)])
def obter_lote(lote_id: int, db: Session = Depends(get_db)):
    return service.obter_lote(db, lote_id)


@router.post("/estoque/lotes/{lote_id}/bloquear", dependencies=[Depends(so_admin)])
def bloquear_lote(
    lote_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.bloquear_lote(db, lote_id, usuario_id, perfil)


@router.post("/estoque/lotes/{lote_id}/desbloquear", dependencies=[Depends(so_admin)])
def desbloquear_lote(
    lote_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.desbloquear_lote(db, lote_id, usuario_id, perfil)


@router.post("/estoque/lotes/{lote_id}/quarentena", dependencies=[Depends(so_admin)])
def quarentena_lote(
    lote_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.colocar_quarentena(db, lote_id, usuario_id, perfil)


# ============================================================================
# Movimentações
# ==========================================================================


@router.get(
    "/estoque/movimentacoes", response_model=list[MovimentacaoEstoqueOut], dependencies=[Depends(equipe)]
)
def listar_movimentacoes(
    produto_id: Optional[int] = None,
    lote_id: Optional[int] = None,
    unidade_id: Optional[int] = None,
    tipo: Optional[str] = None,
    data_inicio: Optional[date] = None,
    data_fim: Optional[date] = None,
    db: Session = Depends(get_db),
):
    return service.listar_movimentacoes(
        db,
        produto_id=produto_id,
        lote_id=lote_id,
        unidade_id=unidade_id,
        tipo=tipo,
        data_inicio=data_inicio,
        data_fim=data_fim,
    )


@router.post(
    "/estoque/movimentacoes",
    response_model=MovimentacaoEstoqueOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(so_admin)],
)
def registrar_movimentacao(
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
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.registrar_movimentacao(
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
        usuario_id=usuario_id,
        perfil=perfil,
    )


@router.post(
    "/estoque/consumo", response_model=list[MovimentacaoEstoqueOut], dependencies=[Depends(so_admin)]
)
def consumo_fefo(
    produto_id: int,
    unidade_id: int,
    quantidade: int,
    local_id: Optional[int] = None,
    documento_referencia: str = "",
    motivo: str = "",
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.consumo_fefo(
        db,
        produto_id=produto_id,
        unidade_id=unidade_id,
        quantidade=quantidade,
        local_id=local_id,
        documento_referencia=documento_referencia,
        motivo=motivo,
        usuario_id=usuario_id,
        perfil=perfil,
    )


@router.post(
    "/estoque/reservar",
    response_model=MovimentacaoEstoqueOut,
    dependencies=[Depends(so_admin)],
)
def reservar_estoque(
    produto_id: int,
    unidade_id: int,
    quantidade: int,
    lote_id: Optional[int] = None,
    local_id: Optional[int] = None,
    motivo: str = "",
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.reservar(
        db,
        produto_id=produto_id,
        unidade_id=unidade_id,
        quantidade=quantidade,
        lote_id=lote_id,
        local_id=local_id,
        motivo=motivo,
        usuario_id=usuario_id,
        perfil=perfil,
    )


@router.post(
    "/estoque/liberar-reserva",
    response_model=MovimentacaoEstoqueOut,
    dependencies=[Depends(so_admin)],
)
def liberar_reserva(
    produto_id: int,
    unidade_id: int,
    quantidade: int,
    lote_id: Optional[int] = None,
    local_id: Optional[int] = None,
    motivo: str = "",
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.liberar_reserva(
        db,
        produto_id=produto_id,
        unidade_id=unidade_id,
        quantidade=quantidade,
        lote_id=lote_id,
        local_id=local_id,
        motivo=motivo,
        usuario_id=usuario_id,
        perfil=perfil,
    )


@router.post(
    "/estoque/ajuste",
    response_model=MovimentacaoEstoqueOut,
    dependencies=[Depends(so_admin)],
)
def ajuste_estoque(
    dados: AjusteEstoqueIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    if dados.tipo not in (TipoMovimentacao.AJUSTE_POSITIVO, TipoMovimentacao.AJUSTE_NEGATIVO):
        from app.core.erros import RegraViolada

        raise RegraViolada("Tipo de ajuste deve ser ajuste_positivo ou ajuste_negativo.")
    tipo = (
        TipoMovimentacao.AJUSTE_POSITIVO
        if dados.tipo == TipoMovimentacao.AJUSTE_POSITIVO
        else TipoMovimentacao.AJUSTE_NEGATIVO
    )
    return service.registrar_movimentacao(
        db,
        produto_id=dados.produto_id,
        unidade_id=dados.unidade_id,
        tipo=tipo,
        quantidade=dados.quantidade,
        lote_id=dados.lote_id,
        motivo=dados.motivo,
        observacoes=dados.observacoes,
        usuario_id=usuario_id,
        perfil=perfil,
    )


# ============================================================================
# Requisições de compra
# ==========================================================================


@router.get(
    "/estoque/requisicoes", response_model=list[RequisicaoCompraOut], dependencies=[Depends(equipe)]
)
def listar_requisicoes(
    unidade_id: Optional[int] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return service.listar_requisicoes(db, unidade_id=unidade_id, status=status)


@router.post(
    "/estoque/requisicoes",
    response_model=RequisicaoCompraOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(equipe)],
)
def criar_requisicao(
    dados: RequisicaoCompraIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.criar_requisicao(db, dados, usuario_id, perfil)


@router.post(
    "/estoque/requisicoes/{requisicao_id}/aprovar",
    response_model=RequisicaoCompraOut,
    dependencies=[Depends(so_admin)],
)
def aprovar_requisicao(
    requisicao_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.aprovar_requisicao(db, requisicao_id, usuario_id, perfil)


@router.post(
    "/estoque/requisicoes/{requisicao_id}/rejeitar",
    response_model=RequisicaoCompraOut,
    dependencies=[Depends(so_admin)],
)
def rejeitar_requisicao(
    requisicao_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.rejeitar_requisicao(db, requisicao_id, usuario_id, perfil)


# ============================================================================
# Pedidos de compra
# ==========================================================================


@router.get(
    "/estoque/pedidos", response_model=list[PedidoCompraOut], dependencies=[Depends(equipe)]
)
def listar_pedidos(
    unidade_id: Optional[int] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return service.listar_pedidos(db, unidade_id=unidade_id, status=status)


@router.post(
    "/estoque/pedidos",
    response_model=PedidoCompraOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(so_admin)],
)
def criar_pedido(
    dados: PedidoCompraIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.criar_pedido(db, dados, usuario_id, perfil)


# ============================================================================
# Recebimento de compras
# ==========================================================================


@router.post(
    "/estoque/recebimentos",
    response_model=RecebimentoCompraOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(so_admin)],
)
def receber_compra(
    dados: RecebimentoCompraIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.receber_compra(db, dados, usuario_id, perfil)


# ============================================================================
# Kits
# ==========================================================================


@router.get("/estoque/kits", response_model=list[KitEstoqueOut], dependencies=[Depends(equipe)])
def listar_kits(
    unidade_id: Optional[int] = None,
    apenas_ativos: bool = False,
    db: Session = Depends(get_db),
):
    return service.listar_kits(db, unidade_id=unidade_id, apenas_ativos=apenas_ativos)


@router.post(
    "/estoque/kits",
    response_model=KitEstoqueOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(so_admin)],
)
def criar_kit(
    dados: KitEstoqueIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.criar_kit(db, dados, usuario_id, perfil)


# ============================================================================
# Transferências (básico)
# ==========================================================================


@router.post(
    "/estoque/transferencias",
    response_model=TransferenciaEstoqueOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(so_admin)],
)
def criar_transferencia(
    dados: TransferenciaEstoqueIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.criar_transferencia(db, dados, usuario_id, perfil)


# ============================================================================
# Inventário (básico)
# ==========================================================================


@router.post(
    "/estoque/inventarios",
    response_model=InventarioFisicoOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(so_admin)],
)
def abrir_inventario(
    dados: InventarioFisicoIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    usuario_id, perfil = _contexto(usuario)
    return service.abrir_inventario(db, dados, usuario_id, perfil)


# ============================================================================
# Relatórios / indicadores (básico)
# ==========================================================================


@router.get("/estoque/relatorios/indicadores", dependencies=[Depends(equipe)])
def indicadores_estoque(
    unidade_id: Optional[int] = None,
    data_inicio: Optional[date] = None,
    data_fim: Optional[date] = None,
    db: Session = Depends(get_db),
):
    return service.indicadores(db, unidade_id=unidade_id, data_inicio=data_inicio, data_fim=data_fim)
