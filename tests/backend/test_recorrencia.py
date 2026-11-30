"""Spec: agendamentos recorrentes — criação, edição, cancelamento de séries e ocorrências."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.recorrencia.models import SerieRecorrente
from app.core.tempo import Relogio
from app.main import app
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

SEG = "2026-10-12"  # segunda-feira


@pytest.fixture
def c(db):
    """Relógio fixo. Profissional atende seg-sex 08:00-18:00 na Unidade Centro."""
    Relogio.atual = local("2026-10-05 08:00")
    centro = criar_unidade(db, dias=(0, 1, 2, 3, 4))
    esp = criar_especialidade(db, tipos=(("Consulta", 30, 25000),))
    prof = criar_profissional(db, especialidades=[esp], unidades=[centro])
    for d in range(5):
        criar_faixa(db, prof, centro, dia_semana=d, inicio="08:00", fim="18:00")
    return {
        "prof": prof,
        "centro": centro,
        "tipo": esp.tipos[0],
        "paciente": criar_usuario(db, nome="Maria Paciente"),
        "recepcao": criar_usuario(db, "recepcao", nome="Recepção Teste"),
    }


def payload(c, inicio="2026-10-12 09:00", **extra):
    return {
        "paciente_id": c["paciente"].id,
        "profissional_id": c["prof"].id,
        "unidade_id": c["centro"].id,
        "tipo_consulta_id": c["tipo"].id,
        "horario": "09:00",
        "duracao_min": 30,
        "periodicidade": "semanal",
        "dias_semana": [0],
        "quantidade_sessoes": 3,
        **extra,
    }


def criar_serie(client, c, usuario=None, **extra):
    return client.post(
        "/api/recorrencia/series",
        json=payload(c, **extra),
        headers=auth(usuario or c["recepcao"]),
    )


# ---------- criação ----------

def test_criar_serie_semanal(client, db, c):
    r = criar_serie(client, c)
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["periodicidade"] == "semanal"
    assert corpo["ativa"] is True
    assert corpo["total_ocorrencias"] == 3
    assert len(corpo["ocorrencias"]) == 3
    # Todas as ocorrências são segundas-feiras
    for oc in corpo["ocorrencias"]:
        from datetime import datetime
        assert datetime.fromisoformat(oc["inicio"]).weekday() == 0


def test_criar_serie_diaria(client, db, c):
    r = criar_serie(client, c, periodicidade="diaria", dias_semana=None, quantidade_sessoes=3)
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["periodicidade"] == "diaria"
    assert len(corpo["ocorrencias"]) == 3


def test_criar_serie_quinzenal(client, db, c):
    r = criar_serie(client, c, periodicidade="quinzenal", quantidade_sessoes=2)
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["periodicidade"] == "quinzenal"
    assert len(corpo["ocorrencias"]) == 2


def test_criar_serie_mensal(client, db, c):
    r = criar_serie(
        client, c,
        periodicidade="mensal", dias_semana=None, quantidade_sessoes=3,
        horario="10:00", data_inicial="2026-10-31",
    )
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["periodicidade"] == "mensal"
    assert len(corpo["ocorrencias"]) == 3


def test_criar_serie_com_data_final(client, db, c):
    r = criar_serie(
        client, c,
        quantidade_sessoes=None, data_final="2026-10-26",
    )
    assert r.status_code == 201, r.text
    corpo = r.json()
    # Segundas: 12/10, 19/10, 26/10 → 3 ocorrências
    assert len(corpo["ocorrencias"]) == 3


def test_criar_serie_sem_encerramento_deve_falhar(client, c):
    r = criar_serie(client, c, quantidade_sessoes=None, data_final=None)
    assert r.status_code == 422


def test_criar_serie_semana_sem_dias_semana_deve_falhar(client, c):
    r = criar_serie(client, c, periodicidade="semanal", dias_semana=None)
    assert r.status_code == 422


# ---------- conflitos ----------

def test_criar_serie_com_conflito_nao_cria_nada(client, db, c):
    # Ocupar um dos horários da série
    criar_consulta(
        db, c["paciente"], c["prof"], c["centro"], c["tipo"],
        local("2026-10-12 09:00"),
    )
    r = criar_serie(client, c)
    assert r.status_code == 409, r.text
    corpo = r.json()
    assert "conflitos" in corpo["detail"] or "ocorrencias_conflitantes" in corpo.get("extra", {})
    # Nenhuma consulta da série foi criada
    assert db.query(SerieRecorrente).count() == 0


def test_criar_serie_feriado(client, db, c):
    from app.agenda.models import Feriado
    from datetime import date
    db.add(Feriado(data=date(2026, 10, 12), nome="Feriado Teste"))
    db.commit()
    r = criar_serie(client, c)
    assert r.status_code == 409, r.text


# ---------- listagem ----------

def test_listar_series(client, db, c):
    criar_serie(client, c)
    criar_serie(client, c, periodicidade="diaria", quantidade_sessoes=2)
    r = client.get("/api/recorrencia/series", headers=auth(c["recepcao"]))
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["total"] == 2
    assert len(corpo["itens"]) == 2


def test_listar_series_filtro_unidade(client, db, c):
    criar_serie(client, c)
    outra = criar_unidade(db, nome="Unidade Bairro")
    criar_serie(client, c, unidade_id=outra.id)
    r = client.get(
        f"/api/recorrencia/series?unidade_id={c['centro'].id}",
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 200
    assert r.json()["total"] == 1


def test_paciente_lista_somente_proprias_series(client, db, c):
    criar_serie(client, c)
    r = client.get("/api/recorrencia/series", headers=auth(c["paciente"]))
    assert r.status_code == 200
    assert r.json()["total"] == 1  # só a série do próprio paciente


# ---------- detalhe ----------

def test_detalhar_serie(client, db, c):
    r = criar_serie(client, c)
    serie_id = r.json()["id"]
    r = client.get(f"/api/recorrencia/series/{serie_id}", headers=auth(c["recepcao"]))
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["id"] == serie_id
    assert len(corpo["ocorrencias"]) == 3


# ---------- edição ----------

def test_editar_serie_muda_horario_futuro(client, db, c):
    r = criar_serie(client, c)
    serie_id = r.json()["id"]
    r = client.patch(
        f"/api/recorrencia/series/{serie_id}",
        json={"horario": "10:00"},
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 200, r.text
    corpo = r.json()
    for oc in corpo["ocorrencias"]:
        from datetime import datetime
        assert datetime.fromisoformat(oc["inicio"]).hour == 10


# ---------- cancelamento de série ----------

def test_cancelar_serie_cancela_futuras(client, db, c):
    r = criar_serie(client, c)
    serie_id = r.json()["id"]
    r = client.post(
        f"/api/recorrencia/series/{serie_id}/cancelar",
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 200, r.text
    # Todas as ocorrências futuras devem estar canceladas
    from app.agendamento.models import Consulta
    canceladas = db.query(Consulta).filter(
        Consulta.serie_id == serie_id, Consulta.status == "cancelada_clinica"
    ).count()
    assert canceladas == 3


# ---------- encerramento de série ----------

def test_encerrar_serie_desativa(client, db, c):
    r = criar_serie(client, c)
    serie_id = r.json()["id"]
    r = client.post(
        f"/api/recorrencia/series/{serie_id}/encerrar",
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["ativa"] is False


# ---------- edição de ocorrência individual ----------

def test_editar_ocorrencia_individual(client, db, c):
    r = criar_serie(client, c)
    serie_id = r.json()["id"]
    ocorrencia_id = r.json()["ocorrencias"][0]["id"]
    novo_inicio = local("2026-10-12 10:00")
    r = client.patch(
        f"/api/recorrencia/ocorrencias/{ocorrencia_id}",
        json={"inicio": novo_inicio.isoformat()},
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "marcada"


def test_cancelar_ocorrencia_individual(client, db, c):
    r = criar_serie(client, c)
    ocorrencia_id = r.json()["ocorrencias"][0]["id"]
    r = client.post(
        f"/api/recorrencia/ocorrencias/{ocorrencia_id}/cancelar",
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "cancelada_clinica"


# ---------- desta e próximas ----------

def test_editar_proximas(client, db, c):
    r = criar_serie(client, c)
    serie_id = r.json()["id"]
    primeira_id = r.json()["ocorrencias"][0]["id"]
    r = client.patch(
        f"/api/recorrencia/series/{serie_id}/proximas",
        json={"horario": "11:00", "partir_de_ocorrencia_id": primeira_id},
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 200, r.text
    assert r.json()["ocorrencias_atualizadas"] == 3


def test_cancelar_proximas(client, db, c):
    r = criar_serie(client, c)
    serie_id = r.json()["id"]
    primeira_id = r.json()["ocorrencias"][0]["id"]
    r = client.post(
        f"/api/recorrencia/series/{serie_id}/proximas/cancelar",
        params={"consulta_id": primeira_id},
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 200, r.text
    assert r.json()["ocorrencias_canceladas"] == 3


# ---------- autorização ----------

def test_paciente_nao_pode_criar_serie(client, c):
    r = criar_serie(client, c, usuario=c["paciente"])
    assert r.status_code == 403


def test_paciente_nao_pode_editar_serie(client, c):
    r = criar_serie(client, c)
    serie_id = r.json()["id"]
    r = client.patch(
        f"/api/recorrencia/series/{serie_id}",
        json={"observacao": "teste"},
        headers=auth(c["paciente"]),
    )
    assert r.status_code == 403
