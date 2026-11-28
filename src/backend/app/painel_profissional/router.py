"""Painel do profissional: somente o profissional autenticado, somente seus dados."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.seguranca import exige_perfil
from app.painel_profissional import service
from app.painel_profissional.schemas import PainelOut

router = APIRouter(tags=["painel-profissional"])
so_profissional = exige_perfil("profissional")


@router.get("/painel-profissional", response_model=PainelOut)
def painel(usuario=Depends(so_profissional), db: Session = Depends(get_db)):
    """Indicadores dos últimos 30 dias, evolução diária e avaliações recentes.

    O profissional é identificado pela sessão autenticada; não há parâmetro para
    escolher outro profissional. Admin, recepção e paciente não têm acesso.
    """
    return service.painel(db, usuario)
