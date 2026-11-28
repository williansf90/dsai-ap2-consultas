"""Trilha de auditoria: registro imutável na transação da operação e consulta isolada por unidade."""
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.atendimento.models import recepcao_unidade
from app.auditoria.models import RegistroAuditoria
from app.auth.models import Usuario
from app.core.erros import Proibido, RegraViolada
from app.core.paginacao import paginar
from app.core.tempo import FUSO_LOCAL

POR_PAGINA_AUDITORIA = 20
MAX_POR_PAGINA = 100
PERFIS_GESTAO = ("admin", "recepcao")


def registrar(
    db: Session,
    *,
    acao: str,
    entidade: str,
    entidade_id: int | None = None,
    unidade_id: int | None = None,
    usuario: Usuario | None = None,
    detalhes: dict | None = None,
) -> RegistroAuditoria:
    """Grava o registro na sessão atual, sem commit: persiste na transação da operação auditada.

    `usuario=None` identifica operação automática (responsável: sistema).
    """
    registro = RegistroAuditoria(
        usuario_id=usuario.id if usuario is not None else None,
        perfil=usuario.perfil if usuario is not None else "sistema",
        acao=acao,
        entidade=entidade,
        entidade_id=entidade_id,
        unidade_id=unidade_id,
        detalhes=detalhes or {},
    )
    db.add(registro)
    return registro


def _para_saida(registro: RegistroAuditoria) -> dict:
    return {
        "id": registro.id,
        "usuario_id": registro.usuario_id,
        "usuario_nome": registro.usuario.nome if registro.usuario is not None else None,
        "perfil": registro.perfil,
        "acao": registro.acao,
        "entidade": registro.entidade,
        "entidade_id": registro.entidade_id,
        "unidade_id": registro.unidade_id,
        "unidade_nome": registro.unidade.nome if registro.unidade is not None else None,
        "detalhes": registro.detalhes,
        "criado_em": registro.criado_em,
    }


def consultar(
    db: Session,
    usuario: Usuario,
    *,
    data_inicio: date,
    data_fim: date,
    usuario_id: int | None = None,
    acao: str | None = None,
    unidade_id: int | None = None,
    entidade: str | None = None,
    pagina: int = 1,
    por_pagina: int = POR_PAGINA_AUDITORIA,
) -> dict:
    """Registros do mais recente para o mais antigo, com filtros.

    Admin: todas as unidades. Recepção: somente as unidades vinculadas; filtrar por
    unidade não vinculada é rejeitado (403) — o cliente nunca autoriza o acesso.
    """
    if data_inicio > data_fim:
        raise RegraViolada("A data inicial deve ser anterior à data final.")
    por_pagina = max(1, min(por_pagina, MAX_POR_PAGINA))
    inicio = datetime.combine(data_inicio, time.min, FUSO_LOCAL)
    fim = datetime.combine(data_fim + timedelta(days=1), time.min, FUSO_LOCAL)
    consulta = (
        select(RegistroAuditoria)
        .where(RegistroAuditoria.criado_em >= inicio, RegistroAuditoria.criado_em < fim)
        .order_by(RegistroAuditoria.criado_em.desc(), RegistroAuditoria.id.desc())
    )
    if usuario.perfil != "admin":
        vinculadas = select(recepcao_unidade.c.unidade_id).where(recepcao_unidade.c.usuario_id == usuario.id)
        consulta = consulta.where(RegistroAuditoria.unidade_id.in_(vinculadas))
        if unidade_id is not None and db.scalar(
            select(recepcao_unidade.c.unidade_id).where(
                recepcao_unidade.c.usuario_id == usuario.id,
                recepcao_unidade.c.unidade_id == unidade_id,
            )
        ) is None:
            raise Proibido("Você não tem acesso à auditoria desta unidade.")
    if unidade_id is not None:
        consulta = consulta.where(RegistroAuditoria.unidade_id == unidade_id)
    if usuario_id is not None:
        consulta = consulta.where(RegistroAuditoria.usuario_id == usuario_id)
    if acao:
        consulta = consulta.where(RegistroAuditoria.acao == acao)
    if entidade:
        consulta = consulta.where(RegistroAuditoria.entidade == entidade)
    resultado = paginar(db, consulta, pagina, por_pagina)
    resultado["itens"] = [_para_saida(r) for r in resultado["itens"]]
    return resultado


def usuarios_responsaveis(db: Session) -> list[dict]:
    """Usuários ativos de admin/recepção para o filtro de responsável."""
    usuarios = db.scalars(
        select(Usuario)
        .where(Usuario.perfil.in_(PERFIS_GESTAO), Usuario.ativo.is_(True))
        .order_by(Usuario.nome)
    )
    return [{"id": u.id, "nome": u.nome} for u in usuarios]
