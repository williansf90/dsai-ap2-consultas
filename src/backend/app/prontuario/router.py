"""Prontuário eletrônico: rotas somente leitura, exclusivas do profissional autenticado."""
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.seguranca import exige_perfil
from app.prontuario import service
from app.prontuario.schemas import AtendimentoDetalhe, ProntuarioPagina

router = APIRouter(tags=["prontuario"])
so_profissional = exige_perfil("profissional")


@router.get("/prontuario/pacientes/{paciente_id}", response_model=ProntuarioPagina)
def historico(
    paciente_id: int,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    pagina: int = 1,
    por_pagina: int = service.POR_PAGINA_PRONTUARIO,
    usuario=Depends(so_profissional),
    db: Session = Depends(get_db),
):
    """Histórico do paciente, do mais recente para o mais antigo; sem conteúdo de anotações.

    Paciente, recepção e admin recebem 403; sem autenticação, 401. O profissional é
    identificado exclusivamente pela sessão.
    """
    return service.historico(
        db, usuario, paciente_id,
        data_inicio=data_inicio, data_fim=data_fim, pagina=pagina, por_pagina=por_pagina,
    )


@router.get("/prontuario/pacientes/{paciente_id}/consultas/{consulta_id}", response_model=AtendimentoDetalhe)
def detalhe(
    paciente_id: int,
    consulta_id: int,
    usuario=Depends(so_profissional),
    db: Session = Depends(get_db),
):
    """Detalhe do atendimento com a anotação, sob a política de visibilidade existente.

    Consulta de outro paciente: 404. Sem autorização para a anotação (autor ou mesma
    especialidade): 403.
    """
    return service.detalhe(db, usuario, paciente_id, consulta_id)
