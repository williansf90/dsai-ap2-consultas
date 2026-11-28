"""Painel do profissional autenticado: indicadores dos últimos 30 dias, evolução
diária das realizadas e avaliações recentes. Tudo derivado da sessão (nunca de um
profissional_id da requisição); agregações no banco, sem N+1 e sem dados de pacientes.
"""
from datetime import date, datetime, time, timedelta

from sqlalchemy import Date, cast, func, literal_column, select
from sqlalchemy.orm import Session

from app.agendamento.models import Consulta
from app.auth.models import Usuario
from app.avaliacoes.models import Avaliacao
from app.clinicas.models import Profissional
from app.core.erros import NaoEncontrado
from app.core.tempo import FUSO_LOCAL, agora_utc

DIAS = 30
MAX_AVALIACOES = 5


def _profissional_autenticado(db: Session, usuario: Usuario) -> Profissional:
    profissional = db.scalar(select(Profissional).where(Profissional.usuario_id == usuario.id))
    if profissional is None:
        raise NaoEncontrado("Seu usuário não está ligado a um cadastro de profissional.")
    return profissional


def _periodo() -> tuple[datetime, datetime]:
    """Últimos 30 dias civis: [00:00 de hoje-29, 00:00 de amanhã) no fuso local."""
    hoje = agora_utc().astimezone(FUSO_LOCAL).date()
    inicio = datetime.combine(hoje - timedelta(days=DIAS - 1), time.min, FUSO_LOCAL)
    fim = datetime.combine(hoje, time.min, FUSO_LOCAL) + timedelta(days=1)
    return inicio, fim


def _dia_local(coluna, deslocamento_min: int) -> date:
    """Dia civil no fuso da aplicação. O deslocamento vem do ZoneInfo em Python
    (o PostgreSQL embutido dos testes não tem tzdata para `timezone(nome, ...)`;
    o projeto já adota UTC-3 fixo para America/Sao_Paulo)."""
    return cast(coluna + literal_column(f"make_interval(mins => {deslocamento_min})"), Date)


def _taxa(parte: int, todo: int) -> float | None:
    return round(parte * 100 / todo, 1) if todo else None


def painel(db: Session, usuario: Usuario) -> dict:
    profissional = _profissional_autenticado(db, usuario)
    inicio, fim = _periodo()

    # 1) indicadores por status (uma agregação)
    linhas = db.execute(
        select(Consulta.status, func.count())
        .where(
            Consulta.profissional_id == profissional.id,
            Consulta.inicio >= inicio,
            Consulta.inicio < fim,
        )
        .group_by(Consulta.status)
    ).all()
    por_status = dict(linhas)
    total = sum(por_status.values())
    realizadas = por_status.get("realizada", 0)
    canceladas = por_status.get("cancelada_paciente", 0) + por_status.get("cancelada_clinica", 0)
    faltas = por_status.get("faltou", 0)

    # 2) evolução diária das realizadas (uma agregação; GROUP BY pelo alias, como
    # em relatorios, porque o PostgreSQL não casa a expressão parametrizada)
    deslocamento_min = int(inicio.utcoffset().total_seconds() // 60)
    dia = _dia_local(Consulta.inicio, deslocamento_min).label("dia")
    por_dia = dict(db.execute(
        select(dia, func.count())
        .where(
            Consulta.profissional_id == profissional.id,
            Consulta.status == "realizada",
            Consulta.inicio >= inicio,
            Consulta.inicio < fim,
        )
        .group_by("dia")
    ).all())
    dias = []
    dia_atual = inicio.astimezone(FUSO_LOCAL).date()
    for _ in range(DIAS):
        dias.append({"data": dia_atual, "realizadas": por_dia.get(dia_atual, 0)})
        dia_atual += timedelta(days=1)

    # 3) nota média e quantidade de avaliações dos últimos 30 dias (uma agregação)
    media, total_avaliacoes = db.execute(
        select(func.round(func.avg(Avaliacao.nota), 1), func.count(Avaliacao.id))
        .join(Consulta, Consulta.id == Avaliacao.consulta_id)
        .where(
            Consulta.profissional_id == profissional.id,
            Avaliacao.criado_em >= inicio,
            Avaliacao.criado_em < fim,
        )
    ).one()

    # 4) avaliações recentes (até 5, anônimas — nada de paciente ou consulta)
    recentes = db.scalars(
        select(Avaliacao)
        .join(Consulta, Consulta.id == Avaliacao.consulta_id)
        .where(Consulta.profissional_id == profissional.id)
        .order_by(Avaliacao.criado_em.desc(), Avaliacao.id.desc())
        .limit(MAX_AVALIACOES)
    ).all()

    return {
        "nome": profissional.nome,
        "indicadores": {
            "total": total,
            "realizadas": realizadas,
            "canceladas": canceladas,
            "faltas": faltas,
            "taxa_comparecimento": _taxa(realizadas, realizadas + faltas),
            "nota_media": float(media) if media is not None else None,
            "total_avaliacoes": total_avaliacoes or 0,
        },
        "por_dia": dias,
        "avaliacoes_recentes": [
            {"id": a.id, "nota": a.nota, "comentario": a.comentario, "criado_em": a.criado_em}
            for a in recentes
        ],
    }
