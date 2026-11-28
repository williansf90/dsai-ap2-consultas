from datetime import date

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clinicas import service as clinicas
from app.convenios import service
from app.convenios.models import Convenio
from app.convenios.schemas import (
    AssociarProfissionalIn,
    AssociarUnidadeIn,
    CaixaOut,
    CarteirinhaEdicao,
    CarteirinhaIn,
    CarteirinhaOut,
    ConvenioEdicao,
    ConvenioIn,
    ConvenioOut,
    ConvenioResumo,
    PagamentoOut,
    PlanoEdicao,
    PlanoIn,
    PlanoOut,
)
from app.core.db import get_db
from app.core.paginacao import Pagina, paginar
from app.core.seguranca import exige_perfil, usuario_atual

router = APIRouter(tags=["convenios"])
so_admin = exige_perfil("admin")
equipe = exige_perfil("recepcao", "admin")
so_paciente = exige_perfil("paciente")


# ---------- convênios e planos ----------

@router.get("/convenios", response_model=Pagina[ConvenioResumo], dependencies=[Depends(usuario_atual)])
def listar_convenios(pagina: int = 1, q: str | None = None, ordem: str = "nome", db: Session = Depends(get_db)):
    consulta = clinicas.filtrar_e_ordenar(select(Convenio), Convenio, q, ordem)
    return paginar(db, consulta, pagina, clinicas.POR_PAGINA_ADMIN)


@router.get("/convenios/{convenio_id}", response_model=ConvenioOut, dependencies=[Depends(usuario_atual)])
def detalhar_convenio(convenio_id: int, db: Session = Depends(get_db)):
    return clinicas.obter(db, Convenio, convenio_id, "Convênio")


@router.post(
    "/convenios", response_model=ConvenioOut, status_code=status.HTTP_201_CREATED
)
def criar_convenio(dados: ConvenioIn, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.criar_convenio(db, dados, usuario)


@router.patch("/convenios/{convenio_id}", response_model=ConvenioOut)
def editar_convenio(convenio_id: int, dados: ConvenioEdicao, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.editar_convenio(db, convenio_id, dados, usuario)


@router.post(
    "/convenios/{convenio_id}/planos",
    response_model=PlanoOut,
    status_code=status.HTTP_201_CREATED,
)
def criar_plano(convenio_id: int, dados: PlanoIn, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.criar_plano(db, convenio_id, dados, usuario)


@router.patch("/planos/{plano_id}", response_model=PlanoOut)
def editar_plano(plano_id: int, dados: PlanoEdicao, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.editar_plano(db, plano_id, dados, usuario)


@router.post("/convenios/{convenio_id}/unidades", response_model=ConvenioOut)
def associar_unidade(convenio_id: int, dados: AssociarUnidadeIn, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    return service.associar_unidade(db, convenio_id, dados.unidade_id, usuario)


@router.delete(
    "/convenios/{convenio_id}/unidades/{unidade_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def desassociar_unidade(convenio_id: int, unidade_id: int, usuario=Depends(so_admin), db: Session = Depends(get_db)):
    service.desassociar_unidade(db, convenio_id, unidade_id, usuario)


@router.post("/convenios/{convenio_id}/profissionais", response_model=ConvenioOut)
def associar_profissional(
    convenio_id: int, dados: AssociarProfissionalIn, usuario=Depends(so_admin), db: Session = Depends(get_db)
):
    return service.associar_profissional(db, convenio_id, dados.profissional_id, usuario)


@router.delete(
    "/convenios/{convenio_id}/profissionais/{profissional_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def desassociar_profissional(
    convenio_id: int, profissional_id: int, usuario=Depends(so_admin), db: Session = Depends(get_db)
):
    service.desassociar_profissional(db, convenio_id, profissional_id, usuario)


# ---------- carteirinhas ----------

@router.get("/carteirinhas", response_model=list[CarteirinhaOut])
def minhas_carteirinhas(usuario=Depends(so_paciente), db: Session = Depends(get_db)):
    return service.carteirinhas_de(db, usuario.id)


@router.post("/carteirinhas", response_model=CarteirinhaOut, status_code=status.HTTP_201_CREATED)
def criar_carteirinha(dados: CarteirinhaIn, usuario=Depends(so_paciente), db: Session = Depends(get_db)):
    return service.criar_carteirinha(db, usuario, dados)


@router.patch("/carteirinhas/{carteirinha_id}", response_model=CarteirinhaOut)
def editar_carteirinha(
    carteirinha_id: int, dados: CarteirinhaEdicao, usuario=Depends(so_paciente), db: Session = Depends(get_db)
):
    return service.editar_carteirinha(db, usuario, carteirinha_id, dados)


@router.get("/pacientes/{paciente_id}/carteirinhas", response_model=list[CarteirinhaOut], dependencies=[Depends(equipe)])
def carteirinhas_do_paciente(paciente_id: int, db: Session = Depends(get_db)):
    return service.carteirinhas_de_paciente(db, paciente_id)


# ---------- pagamentos ----------

@router.get("/pagamentos/caixa", response_model=CaixaOut, dependencies=[Depends(equipe)])
def caixa(unidade_id: int, data: date, usuario=Depends(equipe), db: Session = Depends(get_db)):
    return service.caixa_do_dia(db, usuario, unidade_id, data)


@router.post("/pagamentos/{pagamento_id}/confirmar", response_model=PagamentoOut)
def confirmar(pagamento_id: int, usuario=Depends(equipe), db: Session = Depends(get_db)):
    return service.confirmar_pagamento(db, usuario, pagamento_id)
