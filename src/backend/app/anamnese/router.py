"""Rotas da anamnese: escrita exclusiva do paciente; leitura e revisão do profissional."""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.anamnese import service
from app.anamnese.schemas import AnamneseCriarIn, AnamneseOut, RascunhoIn, VersaoOut
from app.core.db import get_db
from app.core.seguranca import exige_perfil

router = APIRouter(tags=["anamnese"])
paciente = exige_perfil("paciente")
profissional = exige_perfil("profissional")


@router.post("/anamneses", response_model=VersaoOut, status_code=status.HTTP_201_CREATED)
def criar(dados: AnamneseCriarIn, usuario=Depends(paciente), db: Session = Depends(get_db)):
    """Cria o rascunho da anamnese da consulta própria (409 se já existe; 404 de terceiro)."""
    return service._para_versao(service.criar(db, usuario, dados))


@router.get("/anamneses/consulta/{consulta_id}", response_model=AnamneseOut)
def obter(consulta_id: int, usuario=Depends(exige_perfil("paciente", "profissional")),
          db: Session = Depends(get_db)):
    """Paciente: todas as versões da própria anamnese. Profissional: somente submetidas."""
    return service.obter(db, usuario, consulta_id)


@router.put("/anamneses/{anamnese_id}", response_model=VersaoOut)
def editar(anamnese_id: int, dados: RascunhoIn, usuario=Depends(paciente), db: Session = Depends(get_db)):
    """Edita o rascunho do próprio paciente; versão submetida nunca é alterada."""
    return service._para_versao(service.editar_rascunho(db, usuario, anamnese_id, dados.respostas))


@router.post("/anamneses/{anamnese_id}/submeter", response_model=VersaoOut)
def submeter(anamnese_id: int, usuario=Depends(paciente), db: Session = Depends(get_db)):
    """Submete o rascunho (irreversível): congela as respostas declaradas."""
    return service._para_versao(service.submeter(db, usuario, anamnese_id))


@router.post("/anamneses/{anamnese_id}/versao", response_model=VersaoOut, status_code=status.HTTP_201_CREATED)
def nova_versao(anamnese_id: int, usuario=Depends(paciente), db: Session = Depends(get_db)):
    """Correção: nova versão (rascunho) a partir da submetida mais recente."""
    return service._para_versao(service.nova_versao(db, usuario, anamnese_id))


@router.post("/anamneses/{anamnese_id}/revisar", response_model=VersaoOut)
def revisar(anamnese_id: int, usuario=Depends(profissional), db: Session = Depends(get_db)):
    """Marca a versão submetida mais recente como revisada (só o responsável)."""
    return service._para_versao(service.revisar(db, usuario, anamnese_id))
