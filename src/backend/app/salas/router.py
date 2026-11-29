"""Endpoints de salas (SPEC/2026-11-28-gestao-de-salas-e-recursos.md).

Admin: cadastro, edição, desativação/reativação, listagem e ocupação. Recepção: listagem
e ocupação somente das unidades vinculadas. Profissional e paciente não acessam (403).
"""
from datetime import date

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.paginacao import Pagina
from app.core.seguranca import exige_perfil
from app.salas import service
from app.salas.schemas import OcupacaoItem, SalaEdicao, SalaIn, SalaOut

router = APIRouter(tags=["salas"])
so_admin = exige_perfil("admin")
equipe_salas = exige_perfil("admin", "recepcao")


# ---------- cadastro administrativo (admin) ----------

@router.post("/salas", response_model=SalaOut, status_code=status.HTTP_201_CREATED)
def criar(dados: SalaIn, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.criar(db, usuario, dados)


@router.patch("/salas/{sala_id}", response_model=SalaOut)
def editar(sala_id: int, dados: SalaEdicao, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.editar(db, usuario, sala_id, dados)


@router.post("/salas/{sala_id}/desativar", response_model=SalaOut)
def desativar(sala_id: int, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.desativar(db, usuario, sala_id)


@router.post("/salas/{sala_id}/reativar", response_model=SalaOut)
def reativar(sala_id: int, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.reativar(db, usuario, sala_id)


# ---------- consultas (admin e recepção vinculada) ----------

@router.get("/salas", response_model=Pagina[SalaOut])
def listar(
    unidade_id: int | None = None,
    tipo: str | None = None,
    q: str | None = None,
    ordem: str = "nome",
    pagina: int = 1,
    por_pagina: int = service.POR_PAGINA_SALAS,
    usuario=Depends(equipe_salas),
    db: Session = Depends(get_db),
):
    return service.listar(db, usuario, unidade_id=unidade_id, tipo=tipo, q=q, ordem=ordem,
                          pagina=pagina, por_pagina=por_pagina)


@router.get("/salas/ocupacao", response_model=list[OcupacaoItem])
def ocupacao(
    unidade_id: int,
    data: date,
    tipo: str | None = None,
    usuario=Depends(equipe_salas),
    db: Session = Depends(get_db),
):
    return service.ocupacao(db, usuario, unidade_id=unidade_id, data=data, tipo=tipo)
