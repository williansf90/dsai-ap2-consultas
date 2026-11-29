"""Lembretes automáticos de consulta (SPEC/2026-11-28-lembretes-e-confirmacao.md).

Rotina por comando (`python -m app.lembretes`), apropriada para Render Cron. O lembrete é
sempre calculado a partir de `consulta.inicio` no momento da execução; a unique
(consulta_id, tipo) garante uma única notificação mesmo com execuções concorrentes.
"""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.agendamento.models import Consulta
from app.core.tempo import agora_utc
from app.lembretes.models import LembreteConsulta
from app.notificacoes.service import criar

# janelas de tolerância (RL1): "24 h antes" = faltam entre 23 h e 25 h; "2 h antes" = entre 1 h 45 e 2 h 15
JANELAS = {
    "24h": (timedelta(hours=23), timedelta(hours=25)),
    "2h": (timedelta(hours=1, minutes=45), timedelta(hours=2, minutes=15)),
}

STATUS_LEMBRAVEIS = ("marcada", "confirmada")


def processar(db: Session) -> int:
    """Envia lembretes devidos e retorna quantos foram criados. Commit ao final (RL6)."""
    agora = agora_utc()
    enviados = 0
    for tipo, (minimo, maximo) in JANELAS.items():
        consultas = db.scalars(
            select(Consulta).where(
                Consulta.status.in_(STATUS_LEMBRAVEIS),
                Consulta.inicio > agora + minimo,
                Consulta.inicio <= agora + maximo,
            )
        ).all()
        for consulta in consultas:
            # RL4: a unique (consulta_id, tipo) decide; só quem inseriu a linha notifica.
            # `RETURNING` distingue a inserção do conflito (psycopg3 não informa rowcount aqui).
            inserido = db.scalar(
                pg_insert(LembreteConsulta)
                .values(consulta_id=consulta.id, tipo=tipo)
                .on_conflict_do_nothing(index_elements=["consulta_id", "tipo"])
                .returning(LembreteConsulta.id)
            )
            if inserido is not None:
                criar(db, consulta.paciente_id, "lembrete_consulta", consulta.id, variaveis={
                    "profissional": consulta.profissional.nome,
                    "tipo_consulta": consulta.tipo_consulta.nome,
                    "unidade": consulta.unidade.nome,
                    "data_hora": consulta.inicio,
                })
                enviados += 1
    db.commit()
    return enviados
