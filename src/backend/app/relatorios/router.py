"""Endpoints de relatórios e indicadores de gestão (admin e recepção)."""
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.seguranca import exige_perfil
from app.relatorios import service
from app.relatorios.schemas import FinanceiroOut, ProfissionalRef, RelatorioOut

router = APIRouter(tags=["relatorios"])
gestao = exige_perfil("admin", "recepcao")


@router.get("/relatorios/indicadores", response_model=RelatorioOut)
def indicadores(
    data_inicio: date,
    data_fim: date,
    unidade_id: int | None = None,
    profissional_id: int | None = None,
    usuario=Depends(gestao),
    db: Session = Depends(get_db),
):
    """Indicadores do período, evolução diária e resumo por profissional.

    Admin: todas as unidades (ou uma específica). Recepção: apenas unidades vinculadas.
    """
    return service.indicadores(db, usuario, data_inicio, data_fim, unidade_id, profissional_id)


@router.get("/relatorios/profissionais", response_model=list[ProfissionalRef])
def profissionais(
    unidade_id: int | None = None,
    usuario=Depends(gestao),
    db: Session = Depends(get_db),
):
    """Profissionais ativos para o filtro; com unidade, só os vinculados a ela."""
    return service.profissionais_disponiveis(db, usuario, unidade_id)


@router.get("/relatorios/financeiro", response_model=FinanceiroOut)
def financeiro(
    data_inicio: date,
    data_fim: date,
    unidade_id: int | None = None,
    profissional_id: int | None = None,
    usuario=Depends(gestao),
    db: Session = Depends(get_db),
):
    """Painel de caixa do período: recebido, pendente, estornado e agrupamentos.

    Admin: todas as unidades (ou uma). Recepção: apenas unidades vinculadas (unidade obrigatória).
    """
    return service.financeiro(db, usuario, data_inicio, data_fim, unidade_id, profissional_id)
