from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.avaliacoes import service
from app.avaliacoes.schemas import (
    AvaliacaoIn,
    AvaliacaoOut,
    MinhasAvaliacoes,
    PaginaAvaliacoesPublicas,
)
from app.core.db import get_db
from app.core.seguranca import exige_perfil

router = APIRouter(tags=["avaliacoes"])
publico = APIRouter(prefix="/publico", tags=["publico"])
so_paciente = exige_perfil("paciente")


@router.post("/consultas/{consulta_id}/avaliacao", response_model=AvaliacaoOut, status_code=status.HTTP_201_CREATED)
def criar_avaliacao(consulta_id: int, dados: AvaliacaoIn, paciente=Depends(so_paciente), db: Session = Depends(get_db)):
    return service.criar(db, consulta_id, paciente, dados)


@router.get("/consultas/{consulta_id}/avaliacao", response_model=AvaliacaoOut)
def avaliacao_da_consulta(consulta_id: int, paciente=Depends(so_paciente), db: Session = Depends(get_db)):
    return service.da_consulta(db, consulta_id, paciente)


@router.get("/avaliacoes/minhas", response_model=MinhasAvaliacoes)
def minhas_avaliacoes(
    pagina: int = 1,
    por_pagina: int = service.POR_PAGINA,
    profissional=Depends(exige_perfil("profissional")),
    db: Session = Depends(get_db),
):
    return service.minhas(db, profissional, pagina, por_pagina)


@publico.get("/profissionais/{profissional_id}/avaliacoes", response_model=PaginaAvaliacoesPublicas)
def avaliacoes_publicas(
    profissional_id: int,
    pagina: int = 1,
    por_pagina: int = service.POR_PAGINA,
    db: Session = Depends(get_db),
):
    return service.publicas(db, profissional_id, pagina, por_pagina)
