"""Endpoints do painel de chamadas (SPEC/2026-11-28-painel-de-chamadas.md).

Admin: qualquer unidade. Recepção: somente as vinculadas. Profissional e paciente não
acessam (403).
"""
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.seguranca import exige_perfil
from app.painel import service
from app.painel.schemas import ChamadaPainelOut

router = APIRouter(tags=["painel-chamadas"])
equipe_painel = exige_perfil("admin", "recepcao")


@router.get("/painel-chamadas", response_model=list[ChamadaPainelOut])
def painel(
    unidade_id: int,
    data: date | None = None,
    usuario=Depends(equipe_painel),
    db: Session = Depends(get_db),
):
    return service.chamadas_recentes(db, usuario, unidade_id=unidade_id, data=data)
