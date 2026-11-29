"""Lembretes automáticos e confirmação de presença (SPEC/2026-11-28-lembretes-e-confirmacao.md)."""
import threading
from datetime import datetime, timedelta

import pytest

from app.agendamento.models import Consulta
from app.core.db import SessionLocal
from app.core.tempo import Relogio
from app.lembretes.models import LembreteConsulta
from app.lembretes.service import processar
from app.notificacoes.models import Notificacao
from apoio import (
    auth,
    criar_consulta,
    criar_especialidade,
    criar_faixa,
    criar_profissional,
    criar_unidade,
    criar_usuario,
    local,
)

SEG = "2026-10-12"


@pytest.fixture
def c(db):
    Relogio.atual = local("2026-10-05 08:00")
    centro = criar_unidade(db)
    esp = criar_especialidade(db, tipos=(("Consulta", 30, 25000),))
    prof_usuario = criar_usuario(db, "profissional", nome="Dr. João Souza")
    prof = criar_profissional(db, especialidades=[esp], unidades=[centro], usuario=prof_usuario)
    criar_faixa(db, prof, centro, 0)
    return {"centro": centro, "tipo": esp.tipos[0], "prof": prof, "prof_usuario": prof_usuario,
            "paciente": criar_usuario(db, nome="Maria Paciente"),
            "outro": criar_usuario(db, nome="Outro Paciente"),
            "recepcao": criar_usuario(db, "recepcao", nome="Rosa Recepção"),
            "admin": criar_usuario(db, "admin", nome="Ana Admin")}


def pedido(c, inicio, **extra):
    return {"profissional_id": c["prof"].id, "unidade_id": c["centro"].id, "tipo_consulta_id": c["tipo"].id,
            "inicio": local(inicio).isoformat(), **extra}


def marcar(client, c, inicio, usuario=None, **extra):
    return client.post("/api/consultas", json=pedido(c, inicio, **extra), headers=auth(usuario or c["paciente"]))


def lembretes(db):
    return db.query(Notificacao).filter(Notificacao.tipo == "lembrete_consulta").all()


def confirmar(client, consulta_id, usuario):
    return client.post(f"/api/consultas/{consulta_id}/confirmar", headers=auth(usuario))


# ---------- rotina de lembretes ----------

def test_lembrete_24h_gera_notificacao_sem_dados_clinicos(db, c):
    Relogio.atual = local("2026-10-10 08:00")
    consulta = criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"], Relogio.atual + timedelta(hours=24))
    assert processar(db) == 1
    enviadas = lembretes(db)
    assert len(enviadas) == 1
    assert enviadas[0].consulta_id == consulta.id and enviadas[0].usuario_id == c["paciente"].id
    assert "Dr. João Souza" in enviadas[0].texto and "11/10/2026 às 08:00" in enviadas[0].texto
    assert "anotação" not in enviadas[0].texto  # sem informação clínica
    assert db.query(LembreteConsulta).one().tipo == "24h"


def test_lembrete_2h_gera_notificacao(db, c):
    Relogio.atual = local("2026-10-10 08:00")
    criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"], Relogio.atual + timedelta(hours=2))
    assert processar(db) == 1
    assert db.query(LembreteConsulta).one().tipo == "2h"


def test_fora_das_janelas_nao_envia(db, c):
    Relogio.atual = local("2026-10-10 08:00")
    for delta in (timedelta(hours=22), timedelta(hours=25, minutes=30),
                  timedelta(hours=1, minutes=30), timedelta(hours=3)):
        criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"], Relogio.atual + delta)
    assert processar(db) == 0
    assert db.query(LembreteConsulta).count() == 0


def test_limites_das_janelas(client, db, c):
    Relogio.atual = local("2026-10-10 08:00")
    casos = [  # (delta, deve enviar)
        (timedelta(hours=23), False), (timedelta(hours=23, minutes=1), True),
        (timedelta(hours=25), True), (timedelta(hours=25, minutes=1), False),
        (timedelta(hours=1, minutes=45), False), (timedelta(hours=1, minutes=46), True),
        (timedelta(hours=2, minutes=15), True), (timedelta(hours=2, minutes=16), False),
    ]
    for delta, _ in casos:
        criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"], Relogio.atual + delta)
    assert processar(db) == 4  # só os quatro dentro das janelas


def test_nao_duplica_em_execucoes_repetidas(db, c):
    Relogio.atual = local("2026-10-10 08:00")
    criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"], Relogio.atual + timedelta(hours=24))
    assert processar(db) == 1
    assert processar(db) == 0
    assert len(lembretes(db)) == 1


def test_execucoes_concorrentes_geram_uma_notificacao(db, c):
    Relogio.atual = local("2026-10-10 08:00")
    criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"], Relogio.atual + timedelta(hours=24))
    erros = []

    def rotina():
        try:
            with SessionLocal() as sessao:
                processar(sessao)
        except Exception as exc:  # pragma: no cover
            erros.append(exc)

    fios = [threading.Thread(target=rotina) for _ in range(4)]
    for fio in fios:
        fio.start()
    for fio in fios:
        fio.join()
    assert erros == []
    assert len(lembretes(db)) == 1
    assert db.query(LembreteConsulta).count() == 1


def test_estados_finalizados_nao_recebem_lembrete(db, c):
    Relogio.atual = local("2026-10-10 08:00")
    inicio = Relogio.atual + timedelta(hours=24)
    for status in ("cancelada_paciente", "cancelada_clinica", "realizada", "faltou"):
        criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"], inicio, status=status)
    assert processar(db) == 0


def test_confirmada_recebe_lembrete(db, c):
    Relogio.atual = local("2026-10-10 08:00")
    criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"],
                   Relogio.atual + timedelta(hours=2), status="confirmada")
    assert processar(db) == 1


def test_remarcacao_nao_envia_lembrete_da_data_antiga(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00")
    antiga_id = r.json()["id"]
    r = client.post(f"/api/consultas/{antiga_id}/remarcar", json={
        "inicio": local(f"{SEG} 10:00").isoformat(), "unidade_id": c["centro"].id,
    }, headers=auth(c["paciente"]))
    assert r.status_code == 201, r.text
    nova_id = r.json()["id"]
    # na janela da data antiga (25 h antes): nada — a consulta antiga está cancelada
    Relogio.atual = local("2026-10-11 08:00")
    assert processar(db) == 0
    # na janela da data nova (25 h antes): lembrete da nova consulta
    Relogio.atual = local("2026-10-11 09:00")
    assert processar(db) == 1
    assert lembretes(db)[0].consulta_id == nova_id


# ---------- confirmação de presença ----------

def test_paciente_confirma_a_propria_consulta(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00")
    consulta_id = r.json()["id"]
    r = confirmar(client, consulta_id, c["paciente"])
    assert r.status_code == 200, r.text
    assert r.json()["confirmacao_em"] is not None and r.json()["status"] == "marcada"  # sem novo status
    assert db.get(Consulta, consulta_id).confirmacao_em is not None


def test_confirmar_consulta_de_outro_paciente_404(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00")
    assert confirmar(client, r.json()["id"], c["outro"]).status_code == 404


def test_estados_nao_confirmaveis_devolvem_422(client, db, c):
    Relogio.atual = local("2026-10-05 08:00")
    for i, status in enumerate(("cancelada_paciente", "realizada", "faltou", "confirmada", "em_atendimento")):
        consulta = criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"],
                                  local(f"{SEG} {9 + i // 2:02d}:{30 * (i % 2):02d}"), status=status)
        r = confirmar(client, consulta.id, c["paciente"])
        assert r.status_code == 422, status


def test_confirmacao_e_idempotente(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00")
    consulta_id = r.json()["id"]
    primeira = confirmar(client, consulta_id, c["paciente"])
    segunda = confirmar(client, consulta_id, c["paciente"])
    assert primeira.status_code == segunda.status_code == 200
    # mesmo instante (a segunda leitura vem do banco com outro fuso)
    assert datetime.fromisoformat(primeira.json()["confirmacao_em"]) == datetime.fromisoformat(
        segunda.json()["confirmacao_em"]
    )
    assert db.query(Consulta).count() == 1


def test_confirmar_exige_perfil_paciente(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00")
    consulta_id = r.json()["id"]
    for usuario in (c["recepcao"], c["prof_usuario"], c["admin"]):
        assert confirmar(client, consulta_id, usuario).status_code == 403
    assert client.post(f"/api/consultas/{consulta_id}/confirmar").status_code == 401


def test_remarcacao_nasce_sem_confirmacao(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00")
    antiga_id = r.json()["id"]
    assert confirmar(client, antiga_id, c["paciente"]).status_code == 200
    r = client.post(f"/api/consultas/{antiga_id}/remarcar", json={
        "inicio": local(f"{SEG} 10:00").isoformat(), "unidade_id": c["centro"].id,
    }, headers=auth(c["paciente"]))
    assert r.status_code == 201, r.text
    assert r.json()["confirmacao_em"] is None  # a nova consulta exige nova confirmação
