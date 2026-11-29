"""Endpoints de repasses e comissões (SPEC/2026-11-28-repasses-profissionais.md).

Admin: regras, lista, resumo, liquidação e ajustes. Profissional: somente o próprio
extrato (id derivado do token). Recepção e paciente não acessam (403).
"""
from datetime import date

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.paginacao import Pagina
from app.core.seguranca import exige_perfil
from app.repasses import service
from app.repasses.schemas import (
    AjusteOut,
    ExtratoOut,
    RegraEdicao,
    RegraIn,
    RegraOut,
    RepasseDetalhe,
    RepasseItem,
    ResumoProfissionalRepasse,
)

router = APIRouter(tags=["repasses"])
so_admin = exige_perfil("admin")
so_profissional = exige_perfil("profissional")


# ---------- regras (admin) ----------

@router.get("/repasses/regras", response_model=list[RegraOut])
def regras(
    profissional_id: int | None = None,
    unidade_id: int | None = None,
    usuario=Depends(so_admin),
    db: Session = Depends(get_db),
):
    return service.regras(db, profissional_id, unidade_id)


@router.post("/repasses/regras", response_model=RegraOut, status_code=status.HTTP_201_CREATED)
def criar_regra(dados: RegraIn, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.criar_regra(db, usuario, dados)


@router.patch("/repasses/regras/{regra_id}", response_model=RegraOut)
def editar_regra(regra_id: int, dados: RegraEdicao, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.editar_regra(db, usuario, regra_id, dados)


# ---------- extrato do profissional (somente o próprio) ----------

@router.get("/repasses/minhas", response_model=list[RepasseItem])
def minhas(
    data_inicio: date,
    data_fim: date,
    usuario=Depends(so_profissional),
    db: Session = Depends(get_db),
):
    return service.minhas(db, usuario, data_inicio, data_fim)


@router.get("/repasses/minhas/resumo", response_model=ExtratoOut)
def resumo_profissional(usuario=Depends(so_profissional), db: Session = Depends(get_db)):
    return service.resumo_profissional(db, usuario)


@router.get("/repasses/minhas/{repasse_id}", response_model=RepasseDetalhe)
def detalhe_profissional(repasse_id: int, usuario=Depends(so_profissional), db: Session = Depends(get_db)):
    return service.detalhe_profissional(db, usuario, repasse_id)


# ---------- gestão (admin) ----------

@router.get("/repasses/resumo", response_model=list[ResumoProfissionalRepasse])
def resumo(
    data_inicio: date,
    data_fim: date,
    profissional_id: int | None = None,
    unidade_id: int | None = None,
    usuario=Depends(so_admin),
    db: Session = Depends(get_db),
):
    return service.resumo(db, usuario, data_inicio, data_fim, profissional_id, unidade_id)


@router.get("/repasses/ajustes", response_model=list[AjusteOut])
def ajustes(
    data_inicio: date,
    data_fim: date,
    profissional_id: int | None = None,
    situacao: str | None = None,
    usuario=Depends(so_admin),
    db: Session = Depends(get_db),
):
    return service.ajustes(db, usuario, data_inicio, data_fim, profissional_id, situacao)


@router.post("/repasses/ajustes/{ajuste_id}/compensar", response_model=AjusteOut)
def compensar(ajuste_id: int, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.compensar_ajuste(db, usuario, ajuste_id)


@router.get("/repasses", response_model=Pagina[RepasseItem])
def listar(
    data_inicio: date,
    data_fim: date,
    profissional_id: int | None = None,
    unidade_id: int | None = None,
    situacao: str | None = None,
    pagina: int = 1,
    por_pagina: int = service.POR_PAGINA,
    usuario=Depends(so_admin),
    db: Session = Depends(get_db),
):
    return service.listar(db, usuario, data_inicio, data_fim, profissional_id, unidade_id, situacao, pagina, por_pagina)


@router.get("/repasses/{repasse_id}", response_model=RepasseDetalhe)
def detalhe(repasse_id: int, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.detalhe(db, repasse_id)


@router.post("/repasses/{repasse_id}/liquidar", response_model=RepasseDetalhe)
def liquidar(repasse_id: int, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.liquidar(db, usuario, repasse_id)
