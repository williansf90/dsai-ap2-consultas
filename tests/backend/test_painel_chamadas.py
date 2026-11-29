"""Spec: painel de chamadas — senha no check-in, registro de chamadas e consulta do painel."""
import threading
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.auditoria.models import RegistroAuditoria
from app.atendimento.models import recepcao_unidade
from app.core.db import SessionLocal
from app.core.tempo import Relogio
from app.main import app
from app.painel.models import ChamadaPainel, SenhaAtendimento
from app.salas.models import Sala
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


def vincular_recepcao(db, usuario, unidade):
    db.execute(recepcao_unidade.insert().values(usuario_id=usuario.id, unidade_id=unidade.id))
    db.commit()


@pytest.fixture
def c(db):
    """Dia da consulta, 08:00. Profissional com usuário atende na Unidade Centro (1 sala)."""
    Relogio.atual = local(f"{SEG} 08:00")
    centro = criar_unidade(db)
    esp = criar_especialidade(db, tipos=(("Consulta", 30, 25000),))
    prof_usuario = criar_usuario(db, "profissional", nome="Dr. João Souza")
    prof = criar_profissional(db, especialidades=[esp], unidades=[centro], usuario=prof_usuario)
    criar_faixa(db, prof, centro, 0)
    sala = Sala(unidade_id=centro.id, nome="Consultório 1", codigo="C1", tipo="consultorio")
    db.add(sala)
    db.commit()
    paciente = criar_usuario(db, nome="Maria Paciente")
    consulta = criar_consulta(db, paciente, prof, centro, esp.tipos[0], local(f"{SEG} 09:00"))
    consulta.sala_id = sala.id
    db.commit()
    return {"prof": prof, "prof_usuario": prof_usuario, "centro": centro, "sala": sala,
            "paciente": paciente, "recepcao": criar_usuario(db, "recepcao"),
            "admin": criar_usuario(db, "admin"), "consulta": consulta, "esp": esp}


def check_in(client, consulta_id, usuario):
    return client.post(f"/api/consultas/{consulta_id}/check-in", headers=auth(usuario))


def chamar(client, consulta_id, usuario):
    return client.post(f"/api/consultas/{consulta_id}/chamar", headers=auth(usuario))


def painel(client, c, usuario, unidade_id=None, data=None):
    params = f"unidade_id={unidade_id or c['centro'].id}"
    if data:
        params += f"&data={data}"
    return client.get(f"/api/painel-chamadas?{params}", headers=auth(usuario))


def confirmar_e_chamar(client, c):
    """Check-in pela recepção + chamada pelo profissional; retorna a consulta atualizada."""
    assert check_in(client, c["consulta"].id, c["recepcao"]).status_code == 200
    r = chamar(client, c["consulta"].id, c["prof_usuario"])
    assert r.status_code == 200, r.text
    return r.json()


# ---------- senha de atendimento (RN1) ----------

def test_check_in_gera_senha_e_aparece_em_minhas_consultas(client, db, c):
    Relogio.atual = local(f"{SEG} 08:30")
    r = check_in(client, c["consulta"].id, c["paciente"])
    assert r.status_code == 200, r.text
    assert r.json()["senha_atendimento"] == "001"
    senha = db.query(SenhaAtendimento).one()
    assert (senha.unidade_id, senha.dia.isoformat(), senha.senha) == (c["centro"].id, SEG, "001")
    r = client.get("/api/consultas/minhas", headers=auth(c["paciente"]))
    assert r.json()["proximas"][0]["senha_atendimento"] == "001"


def test_senha_unica_por_unidade_e_dia_e_reinicia_no_dia_seguinte(client, db, c):
    Relogio.atual = local(f"{SEG} 09:30")  # janela de check-in das consultas 09:00 e 10:00
    outra = criar_consulta(db, criar_usuario(db, nome="Outro Paciente"), c["prof"], c["centro"],
                           c["esp"].tipos[0], local(f"{SEG} 10:00"))
    assert check_in(client, c["consulta"].id, c["recepcao"]).status_code == 200
    assert check_in(client, outra.id, c["recepcao"]).status_code == 200
    assert db.query(SenhaAtendimento).count() == 2
    assert {s.senha for s in db.query(SenhaAtendimento)} == {"001", "002"}
    # outra unidade tem sequência própria
    unidade2 = criar_unidade(db, nome="Unidade Leste")
    la = criar_consulta(db, criar_usuario(db, nome="Paciente Leste"), c["prof"], unidade2,
                        c["esp"].tipos[0], local(f"{SEG} 10:30"))
    assert check_in(client, la.id, c["recepcao"]).status_code == 200
    assert db.query(SenhaAtendimento).filter_by(consulta_id=la.id).one().senha == "001"
    # no dia seguinte a sequência da unidade reinicia
    Relogio.atual = local("2026-10-13 08:00")
    amanha = criar_consulta(db, criar_usuario(db, nome="Paciente Amanhã"), c["prof"], c["centro"],
                            c["esp"].tipos[0], local("2026-10-13 09:00"))
    assert check_in(client, amanha.id, c["recepcao"]).status_code == 200
    assert db.query(SenhaAtendimento).filter_by(consulta_id=amanha.id).one().senha == "001"


def test_check_ins_simultaneos_geram_senhas_diferentes(db, c):
    Relogio.atual = local(f"{SEG} 09:30")  # janela de check-in das consultas 09:00 e 10:00
    outra = criar_consulta(db, criar_usuario(db, nome="Outro Paciente"), c["prof"], c["centro"],
                           c["esp"].tipos[0], local(f"{SEG} 10:00"))
    ids = [c["consulta"].id, outra.id]
    barreira = threading.Barrier(2)
    respostas = []

    def tentar(consulta_id):
        cliente = TestClient(app)
        barreira.wait()
        r = check_in(cliente, consulta_id, c["recepcao"])
        respostas.append(r.status_code)

    threads = [threading.Thread(target=tentar, args=(i,)) for i in ids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert respostas == [200, 200]
    assert {s.senha for s in db.query(SenhaAtendimento)} == {"001", "002"}


def test_senha_nao_aparece_para_quem_nao_e_o_paciente(client, db, c):
    vincular_recepcao(db, c["recepcao"], c["centro"])
    assert check_in(client, c["consulta"].id, c["recepcao"]).status_code == 200
    # a recepção vê a consulta na fila, mas sem a senha (só o painel expõe senhas)
    r = client.get(f"/api/fila?unidade_id={c['centro'].id}&data={SEG}", headers=auth(c["recepcao"]))
    assert r.status_code == 200
    assert r.json()[0]["senha_atendimento"] is None
    r = client.get(f"/api/consultas/{c['consulta'].id}", headers=auth(c["recepcao"]))
    assert r.json()["senha_atendimento"] is None


# ---------- registro de chamadas (RN2) ----------

def test_chamar_registra_chamada_com_senha_sala_e_auditoria(client, db, c):
    confirmar_e_chamar(client, c)
    chamada = db.query(ChamadaPainel).one()
    assert chamada.consulta_id == c["consulta"].id
    assert chamada.unidade_id == c["centro"].id
    assert chamada.sala_id == c["sala"].id
    assert chamada.senha == "001"
    assert chamada.chamado_por_id == c["prof_usuario"].id
    registro = db.query(RegistroAuditoria).filter_by(acao="consulta.chamar").one()
    assert registro.unidade_id == c["centro"].id
    assert registro.detalhes["senha"] == "001" and registro.detalhes["sala_id"] == c["sala"].id


def test_chamar_sem_senha_previa_gera_no_momento_da_chamada(client, db, c):
    # consulta legada: confirmada sem senha (check-in anterior à funcionalidade)
    from app.agendamento.models import Consulta

    db.query(Consulta).filter_by(id=c["consulta"].id).update({"status": "confirmada"})
    db.commit()
    r = chamar(client, c["consulta"].id, c["prof_usuario"])
    assert r.status_code == 200
    assert db.query(ChamadaPainel).one().senha == "001"
    assert db.query(SenhaAtendimento).count() == 1  # RN2.3: gerada na chamada


def test_chamadas_repetidas_preservam_historico_e_painel_mostra_a_mais_recente(client, db, c):
    confirmar_e_chamar(client, c)
    # segunda chamada (histórico direto, ex.: reimportação) não apaga a primeira
    db.add(ChamadaPainel(consulta_id=c["consulta"].id, unidade_id=c["centro"].id,
                         sala_id=c["sala"].id, senha="001", chamado_por_id=c["prof_usuario"].id,
                         chamado_em=local(f"{SEG} 10:30")))
    db.commit()
    assert db.query(ChamadaPainel).count() == 2  # RN2.2: histórico preservado
    r = painel(client, c, c["admin"])
    assert len(r.json()) == 1  # RN3.3: uma por consulta
    assert r.json()[0]["senha"] == "001"


def test_painel_retorna_senha_sala_horario_e_situacao_sem_dados_pessoais(client, c):
    consulta = confirmar_e_chamar(client, c)
    r = painel(client, c, c["admin"])
    assert r.status_code == 200, r.text
    item = r.json()[0]
    assert set(item) == {"senha", "sala", "chamado_em", "status"}  # RN3.2: só isso
    assert item["senha"] == "001"
    assert item["sala"] == {"nome": "Consultório 1", "codigo": "C1"}
    assert item["status"] == "em_atendimento"
    assert "Maria" not in r.text  # nenhum dado pessoal
    assert consulta["profissional"]["nome"] not in r.text


def test_consulta_finalizada_some_do_painel(client, c):
    confirmar_e_chamar(client, c)
    r = client.post(f"/api/consultas/{c['consulta'].id}/finalizar", json={"anotacao": "Atendida."},
                    headers=auth(c["prof_usuario"]))
    assert r.status_code == 200
    assert painel(client, c, c["admin"]).json() == []  # RN3.1


def test_painel_filtra_por_data_e_unidade(client, db, c):
    confirmar_e_chamar(client, c)
    assert painel(client, c, c["admin"], data="2026-10-13").json() == []  # outro dia
    unidade2 = criar_unidade(db, nome="Unidade Leste")
    r = painel(client, c, c["admin"], unidade_id=unidade2.id)
    assert r.status_code == 200 and r.json() == []  # unidade sem chamadas


# ---------- segurança (RN4) ----------

def test_recepcao_sem_vinculo_e_perfis_bloqueados(client, c):
    assert painel(client, c, c["recepcao"]).status_code == 403  # sem vínculo
    assert painel(client, c, c["prof_usuario"]).status_code == 403  # profissional
    assert painel(client, c, c["paciente"]).status_code == 403  # paciente


def test_recepcao_vinculada_ve_so_a_propria_unidade(client, db, c):
    vincular_recepcao(db, c["recepcao"], c["centro"])
    confirmar_e_chamar(client, c)
    assert painel(client, c, c["recepcao"]).status_code == 200
    unidade2 = criar_unidade(db, nome="Unidade Leste")
    assert painel(client, c, c["recepcao"], unidade_id=unidade2.id).status_code == 403
    assert painel(client, c, c["admin"], unidade_id=unidade2.id).status_code == 200  # admin: todas
