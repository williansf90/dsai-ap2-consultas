"""Endpoints de agendamentos recorrentes (SPEC/2026-11-29-agendamentos-recorrentes.md).

Criação, listagem, edição e cancelamento de séries de consultas e ocorrências individuais.
Isolamento por unidade; apenas recepção e admin gerenciam séries.
"""
from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.paginacao import Pagina
from app.core.seguranca import exige_perfil, usuario_atual
from app.recorrencia import service
from app.recorrencia.schemas import (
    OcorrenciaEditar,
    SerieRecorrenteCreate,
    SerieRecorrenteList,
    SerieRecorrenteOut,
    SerieRecorrenteProximasUpdate,
    SerieRecorrenteUpdate,
)
from app.auth.models import Usuario

router = APIRouter(tags=["recorrencia"])
equipe = exige_perfil("recepcao", "admin")
qualquer_um = exige_perfil("paciente", "recepcao", "admin")


@router.post(
    "/series",
    response_model=SerieRecorrenteOut,
    status_code=status.HTTP_201_CREATED,
)
def criar_serie(
    dados: SerieRecorrenteCreate,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    """Cria uma série recorrente com todas as ocorrências (tudo ou nada)."""
    serie, _, _ = service.criar_serie(db, usuario, dados)
    return service.obter_serie(db, usuario, serie.id)


@router.get("/series", response_model=Pagina[SerieRecorrenteList])
def listar_series(
    paciente_id: int | None = Query(default=None),
    profissional_id: int | None = Query(default=None),
    unidade_id: int | None = Query(default=None),
    ativa: bool | None = Query(default=None),
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=100),
    usuario: Usuario = Depends(qualquer_um),
    db: Session = Depends(get_db),
):
    """Lista séries com filtros e paginação. Paciente vê apenas as suas próprias."""
    return service.listar_series(
        db,
        usuario,
        paciente_id=paciente_id,
        profissional_id=profissional_id,
        unidade_id=unidade_id,
        ativa=ativa,
        pagina=pagina,
        por_pagina=por_pagina,
    )


@router.get("/series/{serie_id}", response_model=SerieRecorrenteOut)
def obter_serie(
    serie_id: int,
    usuario: Usuario = Depends(qualquer_um),
    db: Session = Depends(get_db),
):
    """Detalhe de uma série com todas as suas ocorrências."""
    return service.obter_serie(db, usuario, serie_id)


@router.patch("/series/{serie_id}", response_model=SerieRecorrenteOut)
def editar_serie(
    serie_id: int,
    dados: SerieRecorrenteUpdate,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    """Edita a configuração da série; aplica apenas a ocorrências futuras não realizadas."""
    service.editar_serie(db, usuario, serie_id, dados)
    return service.obter_serie(db, usuario, serie_id)


@router.post("/series/{serie_id}/cancelar", response_model=SerieRecorrenteOut)
def cancelar_serie(
    serie_id: int,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    """Cancela todas as ocorrências futuras ativas da série."""
    service.cancelar_serie(db, usuario, serie_id)
    return service.obter_serie(db, usuario, serie_id)


@router.post("/series/{serie_id}/encerrar", response_model=SerieRecorrenteOut)
def encerrar_serie(
    serie_id: int,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    """Encerra a série (ativa = false) sem alterar consultas existentes."""
    service.encerrar_serie(db, usuario, serie_id)
    return service.obter_serie(db, usuario, serie_id)


@router.patch("/ocorrencias/{consulta_id}", response_model=dict)
def editar_ocorrencia(
    consulta_id: int,
    dados: OcorrenciaEditar,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    """Edita uma única ocorrência (não afeta a série nem outras ocorrências)."""
    consulta = service.editar_ocorrencia(db, usuario, consulta_id, dados)
    return {
        "id": consulta.id,
        "inicio": consulta.inicio,
        "fim": consulta.fim,
        "status": consulta.status,
        "serie_id": consulta.serie_id,
    }


@router.post("/ocorrencias/{consulta_id}/cancelar", response_model=dict)
def cancelar_ocorrencia(
    consulta_id: int,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    """Cancela uma única ocorrência de série."""
    consulta = service.cancelar_ocorrencia(db, usuario, consulta_id)
    return {
        "id": consulta.id,
        "inicio": consulta.inicio,
        "fim": consulta.fim,
        "status": consulta.status,
        "serie_id": consulta.serie_id,
    }


@router.patch(
    "/series/{serie_id}/proximas", response_model=dict
)
def editar_proximas(
    serie_id: int,
    dados: SerieRecorrenteProximasUpdate,
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    """Edita a partir de uma ocorrência específica até o fim da série."""
    return service.editar_proximas(db, usuario, serie_id, dados)


@router.post(
    "/series/{serie_id}/proximas/cancelar", response_model=dict
)
def cancelar_proximas(
    serie_id: int,
    consulta_id: int | None = Query(
        default=None, description="Ocorrência a partir da qual cancelar (padrão: a mais próxima futura)"
    ),
    usuario: Usuario = Depends(equipe),
    db: Session = Depends(get_db),
):
    """Cancela a ocorrência informada e todas as futuras ativas da série."""
    return service.cancelar_proximas(db, usuario, serie_id, consulta_id)
