from datetime import date

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.agendamento.schemas import ConsultaOut
from app.core.db import get_db
from app.core.seguranca import exige_perfil
from app.espera import service
from app.espera.schemas import (
    InscricaoIn,
    InscricaoOut,
    OpcoesEspera,
    PaginaInscricoesPainel,
    PaginaOfertas,
)

router = APIRouter(tags=["espera"])
so_paciente = exige_perfil("paciente")
equipe = exige_perfil("recepcao", "admin")


# ---------- paciente ----------

@router.post("/espera/inscricoes", response_model=InscricaoOut, status_code=status.HTTP_201_CREATED)
def criar_inscricao(dados: InscricaoIn, paciente=Depends(so_paciente), db: Session = Depends(get_db)):
    return service.criar_inscricao(db, paciente, dados)


@router.get("/espera/inscricoes", response_model=list[InscricaoOut])
def minhas_inscricoes(paciente=Depends(so_paciente), db: Session = Depends(get_db)):
    return service.minhas_inscricoes(db, paciente)


@router.post("/espera/inscricoes/{inscricao_id}/cancelar", status_code=status.HTTP_204_NO_CONTENT)
def cancelar_inscricao(inscricao_id: int, paciente=Depends(so_paciente), db: Session = Depends(get_db)):
    service.cancelar_inscricao(db, inscricao_id, paciente)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/espera/opcoes", response_model=OpcoesEspera)
def opcoes(_=Depends(so_paciente), db: Session = Depends(get_db)):
    return service.opcoes(db)


@router.get("/espera/ofertas", response_model=PaginaOfertas)
def minhas_ofertas(
    status_oferta: str | None = None,
    pagina: int = 1,
    por_pagina: int = service.POR_PAGINA,
    paciente=Depends(so_paciente),
    db: Session = Depends(get_db),
):
    return service.minhas_ofertas(db, paciente, status_oferta, pagina, por_pagina)


@router.post("/espera/ofertas/{oferta_id}/aceitar", response_model=ConsultaOut, status_code=status.HTTP_201_CREATED)
def aceitar_oferta(oferta_id: int, paciente=Depends(so_paciente), db: Session = Depends(get_db)):
    return service.aceitar(db, oferta_id, paciente)


@router.post("/espera/ofertas/{oferta_id}/recusar", status_code=status.HTTP_204_NO_CONTENT)
def recusar_oferta(oferta_id: int, paciente=Depends(so_paciente), db: Session = Depends(get_db)):
    service.recusar(db, oferta_id, paciente)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- recepção / admin ----------

@router.get("/espera/unidades/{unidade_id}/inscricoes", response_model=PaginaInscricoesPainel)
def painel_inscricoes(
    unidade_id: int,
    status_inscricao: str | None = None,
    especialidade_id: int | None = None,
    profissional_id: int | None = None,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    pagina: int = 1,
    por_pagina: int = service.POR_PAGINA,
    usuario=Depends(equipe),
    db: Session = Depends(get_db),
):
    filtros = {
        "status": status_inscricao,
        "especialidade_id": especialidade_id,
        "profissional_id": profissional_id,
        "data_inicio": data_inicio,
        "data_fim": data_fim,
    }
    return service.painel_inscricoes(db, usuario, unidade_id, filtros, pagina, por_pagina)


@router.get("/espera/unidades/{unidade_id}/ofertas", response_model=PaginaOfertas)
def painel_ofertas(
    unidade_id: int,
    status_oferta: str | None = None,
    especialidade_id: int | None = None,
    profissional_id: int | None = None,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    pagina: int = 1,
    por_pagina: int = service.POR_PAGINA,
    usuario=Depends(equipe),
    db: Session = Depends(get_db),
):
    filtros = {
        "status": status_oferta,
        "especialidade_id": especialidade_id,
        "profissional_id": profissional_id,
        "data_inicio": data_inicio,
        "data_fim": data_fim,
    }
    return service.painel_ofertas(db, usuario, unidade_id, filtros, pagina, por_pagina)
