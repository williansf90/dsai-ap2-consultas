"""Regras de avaliação e reputação. A média é calculada no banco (round half away from zero)."""
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agendamento.models import Consulta
from app.agendamento.service import obter_consulta
from app.auth.models import Usuario
from app.avaliacoes.models import Avaliacao
from app.avaliacoes.schemas import AvaliacaoIn
from app.clinicas.models import Profissional
from app.core.erros import Conflito, NaoEncontrado, RegraViolada
from app.core.paginacao import paginar

AUTOR_PUBLICO = "Paciente verificado"
POR_PAGINA = 10
MAX_COMENTARIO = 1000


# ---------- reputação ----------

def reputacao(db: Session, profissional_id: int) -> tuple[float | None, int]:
    """(nota_media com 1 casa, total) das avaliações do profissional; null/0 se não houver."""
    media, total = db.execute(
        select(func.round(func.avg(Avaliacao.nota), 1), func.count(Avaliacao.id))
        .join(Consulta, Consulta.id == Avaliacao.consulta_id)
        .where(Consulta.profissional_id == profissional_id)
    ).one()
    return (float(media) if media is not None else None, total or 0)


def reputacoes(db: Session, profissional_ids: list[int]) -> dict[int, tuple[float | None, int]]:
    """Reputação em lote (uma consulta só) para a listagem da busca — sem N+1."""
    if not profissional_ids:
        return {}
    linhas = db.execute(
        select(
            Consulta.profissional_id,
            func.round(func.avg(Avaliacao.nota), 1),
            func.count(Avaliacao.id),
        )
        .join(Avaliacao, Avaliacao.consulta_id == Consulta.id)
        .where(Consulta.profissional_id.in_(profissional_ids))
        .group_by(Consulta.profissional_id)
    ).all()
    return {
        profissional_id: (float(media) if media is not None else None, total or 0)
        for profissional_id, media, total in linhas
    }


# ---------- avaliação da consulta ----------

def _normalizar_comentario(comentario: str | None) -> str | None:
    texto = (comentario or "").strip()
    return texto or None


def criar(db: Session, consulta_id: int, paciente: Usuario, dados: AvaliacaoIn) -> Avaliacao:
    consulta = obter_consulta(db, consulta_id, paciente)  # 404 para consulta alheia/inexistente
    if consulta.status != "realizada":
        raise RegraViolada("Somente consultas concluídas podem ser avaliadas.")
    if db.scalar(select(Avaliacao.id).where(Avaliacao.consulta_id == consulta.id)):
        raise Conflito("Esta consulta já foi avaliada.")
    avaliacao = Avaliacao(
        consulta_id=consulta.id,
        nota=dados.nota,
        comentario=_normalizar_comentario(dados.comentario),
    )
    db.add(avaliacao)
    try:
        db.commit()
    except IntegrityError as exc:  # corrida: outra avaliação entrou antes do commit
        db.rollback()
        raise Conflito("Esta consulta já foi avaliada.") from exc
    return avaliacao


def da_consulta(db: Session, consulta_id: int, paciente: Usuario) -> Avaliacao:
    consulta = obter_consulta(db, consulta_id, paciente)
    avaliacao = db.scalar(select(Avaliacao).where(Avaliacao.consulta_id == consulta.id))
    if avaliacao is None:
        raise NaoEncontrado("Esta consulta ainda não foi avaliada.")
    return avaliacao


# ---------- listagens ----------

def _profissional_publico(db: Session, profissional_id: int) -> Profissional:
    profissional = db.get(Profissional, profissional_id)
    if profissional is None or not profissional.ativo:
        raise NaoEncontrado("Profissional não encontrado.")
    return profissional


def publicas(db: Session, profissional_id: int, pagina: int, por_pagina: int = POR_PAGINA) -> dict:
    _profissional_publico(db, profissional_id)
    base = (
        select(Avaliacao)
        .join(Consulta, Consulta.id == Avaliacao.consulta_id)
        .where(Consulta.profissional_id == profissional_id)
        .order_by(Avaliacao.criado_em.desc(), Avaliacao.id.desc())
    )
    dados = paginar(db, base, pagina, por_pagina)
    dados["itens"] = [
        {
            "id": a.id,
            "nota": a.nota,
            "comentario": a.comentario,
            "criado_em": a.criado_em,
            "autor": AUTOR_PUBLICO,
        }
        for a in dados["itens"]
    ]
    return dados


def minhas(db: Session, usuario: Usuario, pagina: int, por_pagina: int = POR_PAGINA) -> dict:
    """Avaliações recebidas pelo profissional autenticado (média, total e lista paginada)."""
    profissional = db.scalar(select(Profissional).where(Profissional.usuario_id == usuario.id))
    if profissional is None:
        raise NaoEncontrado("Seu usuário não está ligado a um cadastro de profissional.")
    media, total = reputacao(db, profissional.id)
    base = (
        select(Avaliacao)
        .join(Consulta, Consulta.id == Avaliacao.consulta_id)
        .where(Consulta.profissional_id == profissional.id)
        .order_by(Avaliacao.criado_em.desc(), Avaliacao.id.desc())
    )
    dados = paginar(db, base, pagina, por_pagina)
    dados["itens"] = [
        {
            "id": a.id,
            "nota": a.nota,
            "comentario": a.comentario,
            "criado_em": a.criado_em,
            "consulta_inicio": a.consulta.inicio,
        }
        for a in dados["itens"]
    ]
    return {"nota_media": media, "total_avaliacoes": total, **dados}
