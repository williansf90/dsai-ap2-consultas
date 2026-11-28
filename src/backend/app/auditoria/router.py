"""Consulta da trilha de auditoria (admin e recepção). Somente leitura: sem rotas de escrita."""
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auditoria import service
from app.auditoria.schemas import AuditoriaOut, UsuarioResponsavelRef
from app.core.db import get_db
from app.core.paginacao import Pagina
from app.core.seguranca import exige_perfil

router = APIRouter(tags=["auditoria"])
gestao = exige_perfil("admin", "recepcao")


@router.get("/auditoria", response_model=Pagina[AuditoriaOut])
def listar_registros(
    data_inicio: date,
    data_fim: date,
    usuario_id: int | None = None,
    acao: str | None = None,
    unidade_id: int | None = None,
    entidade: str | None = None,
    pagina: int = 1,
    por_pagina: int = service.POR_PAGINA_AUDITORIA,
    usuario=Depends(gestao),
    db: Session = Depends(get_db),
):
    """Trilha de auditoria, do registro mais recente para o mais antigo.

    Admin: todas as unidades. Recepção: somente as unidades vinculadas.
    """
    return service.consultar(
        db,
        usuario,
        data_inicio=data_inicio,
        data_fim=data_fim,
        usuario_id=usuario_id,
        acao=acao,
        unidade_id=unidade_id,
        entidade=entidade,
        pagina=pagina,
        por_pagina=por_pagina,
    )


@router.get("/auditoria/usuarios", response_model=list[UsuarioResponsavelRef])
def responsaveis(usuario=Depends(gestao), db: Session = Depends(get_db)):
    """Usuários ativos de admin/recepção para o filtro de responsável."""
    return service.usuarios_responsaveis(db)
