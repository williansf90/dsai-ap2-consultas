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
    paciente = criar_usuario(db, nome="Maria Paciente")
    recepcao = criar_usuario(db, "recepcao", nome="Recepção Teste")
    from app.atendimento.models import recepcao_unidade

    db.execute(
        recepcao_unidade.insert().values(usuario_id=recepcao.id, unidade_id=centro.id)
    )
    db.commit()
    return {
        "prof": prof,
        "centro": centro,
        "tipo": esp.tipos[0],
        "paciente": paciente,
        "recepcao": recepcao,
    }


def payload(c, inicio="2026-10-12 09:00", **extra):
    return {
        "paciente_id": c["paciente"].id,
        "profissional_id": c["prof"].id,
        "unidade_id": c["centro"].id,
        "tipo_consulta_id": c["tipo"].id,
        "data_inicial": "2026-10-12",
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
        horario="10:00", data_inicial="2026-10-09",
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
    criar_serie(client, c, periodicidade="diaria", quantidade_sessoes=2, horario="10:00")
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

        from app.core.tempo import FUSO_LOCAL

        inicio_local = datetime.fromisoformat(oc["inicio"]).astimezone(FUSO_LOCAL)
        assert inicio_local.hour == 10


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


# ---------- edição de ocorrência individual - conflitos ----------

def test_editar_ocorrencia_sem_conflito(client, db, c):
    """Edição para horário livre deve ser permitida."""
    r = criar_serie(client, c)
    ocorrencia_id = r.json()["ocorrencias"][0]["id"]
    novo_inicio = local("2026-10-19 10:00")
    r = client.patch(
        f"/api/recorrencia/ocorrencias/{ocorrencia_id}",
        json={"inicio": novo_inicio.isoformat()},
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "marcada"


def test_editar_ocorrencia_conflito_outra_ocorrencia(client, db, c):
    """Edição para horário de outra ocorrência da série deve falhar com 409."""
    r = criar_serie(client, c)
    ocorrencia_id = r.json()["ocorrencias"][0]["id"]
    novo_inicio = local("2026-10-19 09:00")
    r = client.patch(
        f"/api/recorrencia/ocorrencias/{ocorrencia_id}",
        json={"inicio": novo_inicio.isoformat()},
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 409, r.text


def test_editar_ocorrencia_conflito_outra_consulta(client, db, c):
    """Edição para horário ocupado por consulta de outro paciente deve falhar com 409."""
    r = criar_serie(client, c)
    ocorrencia_id = r.json()["ocorrencias"][0]["id"]
    outro_paciente = criar_usuario(db, nome="Outro Paciente")
    criar_consulta(
        db, outro_paciente, c["prof"], c["centro"], c["tipo"],
        local("2026-10-12 10:00"),
    )
    novo_inicio = local("2026-10-12 10:00")
    r = client.patch(
        f"/api/recorrencia/ocorrencias/{ocorrencia_id}",
        json={"inicio": novo_inicio.isoformat()},
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 409, r.text


def test_editar_ocorrencia_sobreposicao_parcial(client, db, c):
    """Sobreposição parcial de intervalos deve ser detectada como conflito."""
    r = criar_serie(client, c)
    ocorrencia_id = r.json()["ocorrencias"][0]["id"]
    criar_consulta(
        db, c["paciente"], c["prof"], c["centro"], c["tipo"],
        local("2026-10-12 09:20"),
    )
    novo_inicio = local("2026-10-12 09:10")
    novo_fim = local("2026-10-12 09:40")
    r = client.patch(
        f"/api/recorrencia/ocorrencias/{ocorrencia_id}",
        json={"inicio": novo_inicio.isoformat(), "fim": novo_fim.isoformat()},
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 409, r.text


def test_editar_ocorrencia_mesmo_horario_sucesso(client, db, c):
    """Edição mantendo o mesmo horário deve ser permitida (sem auto-conflito)."""
    r = criar_serie(client, c)
    ocorrencia_id = r.json()["ocorrencias"][0]["id"]
    mesmo_inicio = local("2026-10-12 09:00")
    r = client.patch(
        f"/api/recorrencia/ocorrencias/{ocorrencia_id}",
        json={"inicio": mesmo_inicio.isoformat()},
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 200, r.text


def test_editar_ocorrencia_conflito_rollback(client, db, c):
    """Conflito na edição deve fazer rollback (nenhuma mudança persistida)."""
    r = criar_serie(client, c)
    ocorrencia_id = r.json()["ocorrencias"][0]["id"]
    inicio_original = r.json()["ocorrencias"][0]["inicio"]
    # Ocupar o horário alvo com outra ocorrência da própria série (10/19 09:00).
    novo_inicio = local("2026-10-19 09:00")
    r = client.patch(
        f"/api/recorrencia/ocorrencias/{ocorrencia_id}",
        json={"inicio": novo_inicio.isoformat()},
        headers=auth(c["recepcao"]),
    )
    assert r.status_code == 409
    from app.agendamento.models import Consulta
    from datetime import datetime

    consulta = db.get(Consulta, ocorrencia_id)
    assert consulta.inicio == datetime.fromisoformat(inicio_original.replace("Z", "+00:00"))


# ---------- histórico de status ----------

def test_historico_status_por_consulta(client, db, c):
    """Cada consulta da série deve ter seu próprio registro de HistoricoStatus."""
    from app.agendamento.models import HistoricoStatus
    r = criar_serie(client, c)
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert len(corpo["ocorrencias"]) == 3
    for oc in corpo["ocorrencias"]:
        hist = db.query(HistoricoStatus).filter(HistoricoStatus.consulta_id == oc["id"]).first()
        assert hist is not None
        assert hist.para_status == "marcada"
        assert hist.de_status is None


def test_criar_serie_com_conflito_sem_historico_orfao(client, db, c):
    """Conflito na criação não deve deixar registros de HistoricoStatus."""
    from app.agendamento.models import HistoricoStatus, SerieRecorrente
    criar_consulta(
        db, c["paciente"], c["prof"], c["centro"], c["tipo"],
        local("2026-10-12 09:00"),
    )
    r = criar_serie(client, c)
    assert r.status_code == 409
    assert db.query(SerieRecorrente).count() == 0
    assert db.query(HistoricoStatus).count() == 0


# ---------- forma de pagamento ----------

def test_forma_pagamento_particular(client, db, c):
    """Consultas de série por padrão são particulares."""
    r = criar_serie(client, c)
    assert r.status_code == 201, r.text
    corpo = r.json()
    for oc in corpo["ocorrencias"]:
        assert oc["forma_pagamento"] == "particular"
        assert oc["carteirinha_id"] is None


def _criar_carteirinha_teste(db, paciente, unidade, profissional):
    """Cria convênio, plano e carteirinha para teste de pagamento por convenio."""
    from app.convenios.models import Convenio, PlanoConvenio, Carteirinha
    from app.convenios.models import convenio_unidade, profissional_convenio
    from datetime import date

    convenio = Convenio(
        nome="Convênio Teste", nome_busca="convenio-teste", codigo_ans="123456", ativo=True,
    )
    db.add(convenio)
    db.flush()

    plano = PlanoConvenio(
        convenio_id=convenio.id, nome="Plano Básico", nome_busca="plano-basico", ativo=True,
    )
    db.add(plano)
    db.flush()

    carteirinha = Carteirinha(
        paciente_id=paciente.id, convenio_id=convenio.id, plano_id=plano.id,
        numero="123456", validade=date(2027, 12, 31), ativa=True,
    )
    db.add(carteirinha)
    db.flush()

    db.execute(convenio_unidade.insert().values(convenio_id=convenio.id, unidade_id=unidade.id))
    db.execute(profissional_convenio.insert().values(profissional_id=profissional.id, convenio_id=convenio.id))
    db.commit()

    return carteirinha


def test_forma_pagamento_convenio(client, db, c):
    """Consultas de série podem ser por convênio quando carteirinha é válida."""
    carteirinha = _criar_carteirinha_teste(db, c["paciente"], c["centro"], c["prof"])
    r = criar_serie(
        client, c,
        forma_pagamento="convenio",
        carteirinha_id=carteirinha.id,
    )
    assert r.status_code == 201, r.text
    corpo = r.json()
    for oc in corpo["ocorrencias"]:
        assert oc["forma_pagamento"] == "convenio"
        assert oc["carteirinha_id"] == carteirinha.id
