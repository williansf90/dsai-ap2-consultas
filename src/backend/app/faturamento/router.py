"""Rotas REST do módulo de faturamento de convênios (TISS)."""

from datetime import date, datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auditoria.service import registrar as registrar_auditoria
from app.auth.models import Usuario
from app.core.db import get_db
from app.core.paginacao import Pagina, paginar
from app.core.seguranca import exige_perfil, usuario_atual
from app.faturamento import service
from app.faturamento.schemas import (
    AutorizacaoEdicao,
    AutorizacaoIn,
    AutorizacaoOut,
    GlosaEdicao,
    GlosaIn,
    GlosaOut,
    GuiaEdicao,
    GuiaIn,
    GuiaOut,
    ImportacaoHistoricoOut,
    ItemGuiaIn,
    LoteEdicao,
    LoteIn,
    LoteOut,
    RecursoAnexoOut,
    RecursoEdicao,
    RecursoIn,
    RecursoOut,
    RecebimentoEdicao,
    RecebimentoIn,
    RecebimentoOut,
    TabelaHonorarioEdicao,
    TabelaHonorarioIn,
    TabelaHonorarioOut,
)
from app.faturamento.service import (
    _existe_autorizacao,
    _existe_glosa,
    _existe_guia,
    _existe_lote,
    _existe_recurso,
    _existe_recebimento,
    _existe_tabela,
)

router = APIRouter(tags=["faturamento"])
so_admin = exige_perfil("admin")
equipe = exige_perfil("recepcao", "admin")
qualquer_autenticado = Depends(usuario_atual)

POR_PAGINA = 20


# ============================================================================
# Tabelas de honorários
# ============================================================================

@router.get(
    "/faturamento/tabelas-honorario",
    response_model=Pagina[TabelaHonorarioOut],
    dependencies=[qualquer_autenticado],
)
def listar_tabelas_honorario(
    pagina: int = 1,
    convenio_id: int | None = None,
    plano_id: int | None = None,
    ativo: bool | None = None,
    usuario: Usuario = Depends(usuario_atual),
    db: Session = Depends(get_db),
):
    return service.listar_tabelas_honorario(
        db, pagina, POR_PAGINA, convenio_id=convenio_id, plano_id=plano_id, ativo=ativo, usuario=usuario
    )


@router.post(
    "/faturamento/tabelas-honorario",
    response_model=TabelaHonorarioOut,
    status_code=status.HTTP_201_CREATED,
)
def criar_tabela_honorario(
    dados: TabelaHonorarioIn,
    usuario: Usuario = Depends(so_admin),
    db: Session = Depends(get_db),
):
    return service.criar_tabela_honorario(db, dados, usuario)


@router.patch(
    "/faturamento/tabelas-honorario/{tabela_id}",
    response_model=TabelaHonorarioOut,
)
def editar_tabela_honorario(
    tabela_id: int,
    dados: TabelaHonorarioEdicao,
    usuario: Usuario = Depends(so_admin),
    db: Session = Depends(get_db),
):
    return service.editar_tabela_honorario(db, tabela_id, dados, usuario)


# ============================================================================
# Catálogo TUSS (somente leitura)
# ============================================================================

@router.get(
    "/faturamento/catalogo-tuss",
    response_model=Pagina[object],
    dependencies=[qualquer_autenticado],
)
def listar_catalogo_tuss(
    pagina: int = 1,
    codigo_tuss: str | None = None,
    grupo: str | None = None,
    subgrupo: str | None = None,
    status: str | None = None,
    versao_origem: str | None = None,
    db: Session = Depends(get_db),
):
    return service.listar_catalogo_tuss(
        db, pagina, POR_PAGINA,
        codigo_tuss=codigo_tuss, grupo=grupo, subgrupo=subgrupo,
        status=status, versao_origem=versao_origem,
    )


# ============================================================================
# Autorizações
# ============================================================================

@router.get(
    "/faturamento/autorizacoes",
    response_model=Pagina[AutorizacaoOut],
    dependencies=[qualquer_autenticado],
)
def listar_autorizacoes(
    pagina: int = 1,
    convenio_id: int | None = None,
    status: str | None = None,
    paciente_id: int | None = None,
    usuario: Usuario = Depends(usuario_atual),
    db: Session = Depends(get_db),
):
    return service.listar_autorizacoes(
        db, pagina, POR_PAGINA,
        convenio_id=convenio_id, status=status, paciente_id=paciente_id, usuario=usuario,
    )


@router.post(
    "/faturamento/autorizacoes",
    response_model=AutorizacaoOut,
    status_code=status.HTTP_201_CREATED,
)
def criar_autorizacao(
    dados: AutorizacaoIn,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.criar_autorizacao(db, dados, usuario)


@router.patch(
    "/faturamento/autorizacoes/{autorizacao_id}",
    response_model=AutorizacaoOut,
)
def editar_autorizacao(
    autorizacao_id: int,
    dados: AutorizacaoEdicao,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.editar_autorizacao(db, autorizacao_id, dados, usuario)


@router.post(
    "/faturamento/autorizacoes/{autorizacao_id}/cancelar",
    response_model=AutorizacaoOut,
)
def cancelar_autorizacao(
    autorizacao_id: int,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.cancelar_autorizacao(db, autorizacao_id, usuario)


# ============================================================================
# Guias
# ============================================================================

@router.get(
    "/faturamento/guias",
    response_model=Pagina[GuiaOut],
    dependencies=[qualquer_autenticado],
)
def listar_guias(
    pagina: int = 1,
    convenio_id: int | None = None,
    tipo_guia: str | None = None,
    situacao: str | None = None,
    paciente_id: int | None = None,
    usuario: Usuario = Depends(usuario_atual),
    db: Session = Depends(get_db),
):
    return service.listar_guias(
        db, pagina, POR_PAGINA,
        convenio_id=convenio_id, tipo_guia=tipo_guia, situacao=situacao, paciente_id=paciente_id, usuario=usuario,
    )


@router.post(
    "/faturamento/guias",
    response_model=GuiaOut,
    status_code=status.HTTP_201_CREATED,
)
def criar_guia(
    dados: GuiaIn,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.criar_guia(db, dados, usuario)


@router.patch(
    "/faturamento/guias/{guia_id}",
    response_model=GuiaOut,
)
def editar_guia(
    guia_id: int,
    dados: GuiaEdicao,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.editar_guia(db, guia_id, dados, usuario)


@router.post(
    "/faturamento/guias/{guia_id}/cancelar",
    response_model=GuiaOut,
)
def cancelar_guia(
    guia_id: int,
    motivo: str | None = Query(default=None, max_length=2000),
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.cancelar_guia(db, guia_id, usuario, motivo=motivo)


# ============================================================================
# Lotes
# ============================================================================

@router.get(
    "/faturamento/lotes",
    response_model=Pagina[LoteOut],
    dependencies=[qualquer_autenticado],
)
def listar_lotes(
    pagina: int = 1,
    convenio_id: int | None = None,
    status: str | None = None,
    competencia: str | None = None,
    usuario: Usuario = Depends(usuario_atual),
    db: Session = Depends(get_db),
):
    return service.listar_lotes(
        db, pagina, POR_PAGINA,
        convenio_id=convenio_id, status=status, competencia=competencia, usuario=usuario,
    )


@router.post(
    "/faturamento/lotes",
    response_model=LoteOut,
    status_code=status.HTTP_201_CREATED,
)
def criar_lote(
    dados: LoteIn,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.criar_lote(db, dados, usuario)


@router.patch(
    "/faturamento/lotes/{lote_id}",
    response_model=LoteOut,
)
def editar_lote(
    lote_id: int,
    dados: LoteEdicao,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.editar_lote(db, lote_id, dados, usuario)


@router.post(
    "/faturamento/lotes/{lote_id}/fechar",
    response_model=LoteOut,
)
def fechar_lote(lote_id: int, usuario: Usuario = Depends(equipe), db: Session = Depends(get_db)):
    return service.fechar_lote(db, lote_id, usuario)


@router.post(
    "/faturamento/lotes/{lote_id}/reabrir",
    response_model=LoteOut,
)
def reabrir_lote(lote_id: int, usuario: Usuario = Depends(equipe), db: Session = Depends(get_db)):
    return service.reabrir_lote(db, lote_id, usuario)


@router.post(
    "/faturamento/lotes/{lote_id}/guias/{guia_id}",
    response_model=object,
    status_code=status.HTTP_201_CREATED,
)
def associar_guia_ao_lote(
    lote_id: int,
    guia_id: int,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.associar_guia_ao_lote(db, lote_id, guia_id, usuario)


# ============================================================================
# Glosas
# ============================================================================

@router.get(
    "/faturamento/glosas",
    response_model=Pagina[GlosaOut],
    dependencies=[qualquer_autenticado],
)
def listar_glosas(
    pagina: int = 1,
    guia_id: int | None = None,
    lote_id: int | None = None,
    status: str | None = None,
    usuario: Usuario = Depends(usuario_atual),
    db: Session = Depends(get_db),
):
    return service.listar_glosas(
        db, pagina, POR_PAGINA,
        guia_id=guia_id, lote_id=lote_id, status=status, usuario=usuario,
    )


@router.post(
    "/faturamento/glosas",
    response_model=GlosaOut,
    status_code=status.HTTP_201_CREATED,
)
def criar_glosa(
    dados: GlosaIn,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.criar_glosa(db, dados, usuario)


@router.patch(
    "/faturamento/glosas/{glosa_id}",
    response_model=GlosaOut,
)
def editar_glosa(
    glosa_id: int,
    dados: GlosaEdicao,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.editar_glosa(db, glosa_id, dados, usuario)


# ============================================================================
# Recursos
# ============================================================================

@router.get(
    "/faturamento/recursos",
    response_model=Pagina[RecursoOut],
    dependencies=[qualquer_autenticado],
)
def listar_recursos(
    pagina: int = 1,
    glosa_id: int | None = None,
    guia_id: int | None = None,
    status: str | None = None,
    usuario: Usuario = Depends(usuario_atual),
    db: Session = Depends(get_db),
):
    return service.listar_recursos(
        db, pagina, POR_PAGINA,
        glosa_id=glosa_id, guia_id=guia_id, status=status, usuario=usuario,
    )


@router.post(
    "/faturamento/recursos",
    response_model=RecursoOut,
    status_code=status.HTTP_201_CREATED,
)
def criar_recurso(
    dados: RecursoIn,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.criar_recurso(db, dados, usuario)


@router.patch(
    "/faturamento/recursos/{recurso_id}",
    response_model=RecursoOut,
)
def editar_recurso(
    recurso_id: int,
    dados: RecursoEdicao,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.editar_recurso(db, recurso_id, dados, usuario)


# ============================================================================
# Recebimentos
# ============================================================================

@router.get(
    "/faturamento/recebimentos",
    response_model=Pagina[RecebimentoOut],
    dependencies=[qualquer_autenticado],
)
def listar_recebimentos(
    pagina: int = 1,
    lote_id: int | None = None,
    status: str | None = None,
    usuario: Usuario = Depends(usuario_atual),
    db: Session = Depends(get_db),
):
    return service.listar_recebimentos(
        db, pagina, POR_PAGINA,
        lote_id=lote_id, status=status, usuario=usuario,
    )


@router.post(
    "/faturamento/recebimentos",
    response_model=RecebimentoOut,
    status_code=status.HTTP_201_CREATED,
)
def criar_recebimento(
    dados: RecebimentoIn,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.criar_recebimento(db, dados, usuario)


@router.patch(
    "/faturamento/recebimentos/{recebimento_id}",
    response_model=RecebimentoOut,
)
def editar_recebimento(
    recebimento_id: int,
    dados: RecebimentoEdicao,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.editar_recebimento(db, recebimento_id, dados, usuario)


# ============================================================================
# Importações
# ============================================================================

@router.post(
    "/faturamento/importacoes",
    response_model=ImportacaoHistoricoOut,
    status_code=status.HTTP_201_CREATED,
)
def registrar_importacao(
    tipo_arquivo: str = Query(..., description="Tipo do arquivo: retorno_tiss, demonstrativo, xml_guia"),
    nome_arquivo: str = Query(..., min_length=1, max_length=200),
    unidade_id: int | None = None,
    hash_arquivo: str | None = Query(default=None, max_length=128),
    versao_layout: str | None = Query(default=None, max_length=20),
    protocolo: str | None = Query(default=None, max_length=100),
    status: str = "processado",
    registros_processados: int = 0,
    registros_rejeitados: int = 0,
    erros: str | None = None,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    return service.criar_importacao_historico(
        db,
        tipo_arquivo=tipo_arquivo,
        nome_arquivo=nome_arquivo,
        usuario=usuario,
        unidade_id=unidade_id,
        hash_arquivo=hash_arquivo,
        versao_layout=versao_layout,
        protocolo=protocolo,
        status=status,
        registros_processados=registros_processados,
        registros_rejeitados=registros_rejeitados,
        erros=erros,
    )
