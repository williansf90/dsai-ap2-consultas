"""Spec: lista de espera inteligente — inscrições, ofertas, FIFO, concorrência, reaper e permissões."""
from datetime import date, timedelta
from threading import Barrier, Thread

import pytest
from sqlalchemy.exc import IntegrityError

from app.agendamento import service as agendamento_service
from app.agendamento.models import Consulta, HistoricoStatus
from app.atendimento.models import recepcao_unidade
from app.auth.models import Usuario
from app.core.db import SessionLocal
from app.core.erros import Conflito, RegraViolada
from app.core.seguranca import hash_senha
from app.core.tempo import Relogio, agora_utc
from app.espera import service
from app.espera.models import InscricaoEspera, OfertaVaga
from app.notificacoes.models import Notificacao
from app.seed import popular
from apoio import (
    SENHA,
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
    """Agora = seg 12/10 08:00. Dr. João (Cardiologia, Consulta 30min) atende na Unidade Centro."""
    Relogio.atual = local(f"{SEG} 08:00")
    centro = criar_unidade(db)
    esp = criar_especialidade(db, "Cardiologia", (("Consulta", 30, 25000),))
    prof_usuario = criar_usuario(db, "profissional", nome="Dr. João Souza")
    prof = criar_profissional(db, especialidades=[esp], unidades=[centro], usuario=prof_usuario)
    for dia in range(6):  # segunda a sábado: cobre as consultas de teste (10-14 é quarta)
        criar_faixa(db, prof, centro, dia, "08:00", "18:00")
    paciente = criar_usuario(db, nome="Maria Paciente")
    recepcao = criar_usuario(db, "recepcao")
    db.execute(recepcao_unidade.insert().values(usuario_id=recepcao.id, unidade_id=centro.id))
    db.commit()
    return {"centro": centro, "esp": esp, "tipo": esp.tipos[0], "prof": prof,
            "prof_usuario": prof_usuario, "paciente": paciente, "recepcao": recepcao}


def criar_inscricao(client, paciente, esp, tipo=None, prof=None, unidade=None, inicio=SEG, fim="2026-10-18", periodo="manha"):
    corpo = {"especialidade_id": esp.id, "data_inicio": inicio, "data_fim": fim}
    if tipo is not None:
        corpo["tipo_consulta_id"] = tipo.id
    if prof is not None:
        corpo["profissional_id"] = prof.id
    if unidade is not None:
        corpo["unidade_id"] = unidade.id
    if periodo is not None:
        corpo["periodo"] = periodo
    return client.post("/api/espera/inscricoes", json=corpo, headers=auth(paciente))


def consulta_futura(db, c, paciente, inicio="2026-10-14 09:00"):
    return criar_consulta(db, paciente, c["prof"], c["centro"], c["tipo"], local(inicio))


# ---------- inscrições ----------

def test_paciente_cria_inscricao_e_lista_somente_as_suas(client, db, c):
    r = criar_inscricao(client, c["paciente"], c["esp"])
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "ativa" and r.json()["especialidade"]["nome"] == "Cardiologia"
    outro = criar_usuario(db, nome="Outro Paciente")
    assert client.get("/api/espera/inscricoes", headers=auth(outro)).json() == []
    corpo = client.get("/api/espera/inscricoes", headers=auth(c["paciente"])).json()
    assert [i["id"] for i in corpo] == [r.json()["id"]]


def test_inscricao_duplicada_e_bloqueada(client, c):
    assert criar_inscricao(client, c["paciente"], c["esp"]).status_code == 201
    r = criar_inscricao(client, c["paciente"], c["esp"])
    assert r.status_code == 409
    assert "já existe" in r.json()["detail"].lower() or "Já existe" in r.json()["detail"]


def test_inscricoes_com_profissionais_diferentes_sao_permitidas(client, db, c):
    outro_prof = criar_profissional(db, nome="Dra. Outra", especialidades=[c["esp"]], unidades=[c["centro"]])
    assert criar_inscricao(client, c["paciente"], c["esp"], prof=c["prof"]).status_code == 201
    assert criar_inscricao(client, c["paciente"], c["esp"], prof=outro_prof).status_code == 201


def test_banco_recusa_inscricao_duplicada_mesmos_criterios(client, db, c):
    criar_inscricao(client, c["paciente"], c["esp"])
    db.add(InscricaoEspera(paciente_id=c["paciente"].id, especialidade_id=c["esp"].id,
                           data_inicio=SEG, data_fim="2026-10-18", periodo="manha", status="ativa"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_limite_de_cinco_inscricoes_ativas(client, c):
    for fim in range(5):
        r = criar_inscricao(client, c["paciente"], c["esp"], inicio=f"2026-10-{13 + fim}", fim=f"2026-10-{18 + fim}")
        assert r.status_code == 201, r.text
    r = criar_inscricao(client, c["paciente"], c["esp"], inicio="2026-10-20", fim="2026-10-25")
    assert r.status_code == 422
    assert "5" in r.json()["detail"]
    inscricao_id = client.get("/api/espera/inscricoes", headers=auth(c["paciente"])).json()[-1]["id"]
    assert client.post(f"/api/espera/inscricoes/{inscricao_id}/cancelar", headers=auth(c["paciente"])).status_code == 204
    assert criar_inscricao(client, c["paciente"], c["esp"], inicio="2026-10-20", fim="2026-10-25").status_code == 201


def test_validacao_de_relacionamentos_e_datas(client, db, c):
    outra_esp = criar_especialidade(db, "Pediatria", (("Consulta", 30, 20000),))
    assert criar_inscricao(client, c["paciente"], c["esp"], tipo=outra_esp.tipos[0]).status_code == 422
    outro_prof = criar_profissional(db, nome="Dra. Pediatra", especialidades=[outra_esp], unidades=[c["centro"]])
    assert criar_inscricao(client, c["paciente"], c["esp"], prof=outro_prof).status_code == 422
    r = client.post("/api/espera/inscricoes", json={
        "especialidade_id": c["esp"].id, "data_inicio": SEG, "data_fim": "2026-10-18", "unidade_id": 999999,
    }, headers=auth(c["paciente"]))
    assert r.status_code == 404
    assert criar_inscricao(client, c["paciente"], c["esp"], inicio="2026-10-18", fim="2026-10-13").status_code == 422
    r = client.post("/api/espera/inscricoes", json={
        "especialidade_id": c["esp"].id, "data_inicio": SEG, "data_fim": "2026-10-18", "periodo": "madrugada",
    }, headers=auth(c["paciente"]))
    assert r.status_code == 422


def test_paciente_cancela_a_propria_inscricao(client, db, c):
    inscricao_id = criar_inscricao(client, c["paciente"], c["esp"]).json()["id"]
    outro = criar_usuario(db, nome="Outro Paciente")
    r = client.post(f"/api/espera/inscricoes/{inscricao_id}/cancelar", headers=auth(outro))
    assert r.status_code == 404
    assert client.post(f"/api/espera/inscricoes/{inscricao_id}/cancelar", headers=auth(c["paciente"])).status_code == 204
    corpo = client.get("/api/espera/inscricoes", headers=auth(c["paciente"])).json()
    assert corpo[0]["status"] == "cancelada"
    assert client.post(f"/api/espera/inscricoes/{inscricao_id}/cancelar", headers=auth(c["paciente"])).status_code == 422


# ---------- liberação de vaga e matching ----------

def _oferta_unica(db):
    return db.query(OfertaVaga).one()


def test_cancelamento_gera_oferta_com_notificacao_e_prazo(client, db, c):
    criar_inscricao(client, c["paciente"], c["esp"], periodo=None)
    consulta = consulta_futura(db, c, criar_usuario(db, nome="Dono da Consulta"))
    r = client.post(f"/api/consultas/{consulta.id}/cancelar", headers=auth(consulta.paciente))
    assert r.status_code == 200, r.text
    oferta = _oferta_unica(db)
    assert oferta.status == "pendente"
    assert oferta.inicio == consulta.inicio and oferta.consulta_origem_id == consulta.id
    agora = agora_utc()
    assert oferta.expira_em == min(agora + service.PRAZO_PADRAO, consulta.inicio - service.ANTECEDENCIA_ACEITE)
    notificacao = db.query(Notificacao).filter_by(tipo="oportunidade_vaga").one()
    assert notificacao.usuario_id == c["paciente"].id
    assert notificacao.oferta_id == oferta.id and notificacao.consulta_id == consulta.id
    assert "Dr. João Souza" in notificacao.texto and "Unidade Centro" in notificacao.texto
    assert "não fica reservado" in notificacao.texto


def test_remarcacao_gera_oferta_do_horario_antigo(client, db, c):
    criar_inscricao(client, c["paciente"], c["esp"], periodo=None)
    paciente = criar_usuario(db, nome="Dono da Consulta")
    consulta = consulta_futura(db, c, paciente)
    r = client.post(f"/api/consultas/{consulta.id}/remarcar",
                    json={"inicio": "2026-10-14T13:00:00-03:00"}, headers=auth(paciente))
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "marcada"
    assert r.json()["inicio"] != consulta.inicio.isoformat()
    oferta = _oferta_unica(db)
    assert oferta.status == "pendente"
    assert oferta.inicio == consulta.inicio  # horário antigo


def test_fifo_escolhe_a_inscricao_mais_antiga(client, db, c):
    primeiro = criar_usuario(db, nome="Primeiro Paciente")
    segundo = criar_usuario(db, nome="Segundo Paciente")
    criar_inscricao(client, primeiro, c["esp"], periodo=None)
    criar_inscricao(client, segundo, c["esp"], periodo=None)
    consulta = consulta_futura(db, c, criar_usuario(db, nome="Dono da Consulta"))
    client.post(f"/api/consultas/{consulta.id}/cancelar", headers=auth(consulta.paciente))
    oferta = _oferta_unica(db)
    assert oferta.inscricao.paciente_id == primeiro.id


def test_inscricoes_incompativeis_nao_recebem_oferta(client, db, c):
    """Cada paciente tem uma inscrição que NÃO bate com a vaga (especialidade, profissional,
    unidade, janela ou período) — nenhuma oferta pode ser criada."""
    outra_esp = criar_especialidade(db, "Pediatria", (("Consulta", 30, 20000),))
    outro_prof = criar_profissional(db, nome="Dra. Outra", especialidades=[c["esp"]], unidades=[c["centro"]])
    norte = criar_unidade(db, nome="Unidade Norte")
    pacientes = [criar_usuario(db, nome=f"Incompatível {i}") for i in range(5)]
    criar_inscricao(client, pacientes[0], outra_esp, periodo=None)  # especialidade diferente
    criar_inscricao(client, pacientes[1], c["esp"], prof=outro_prof, periodo=None)  # profissional diferente
    criar_inscricao(client, pacientes[2], c["esp"], unidade=norte, periodo=None)  # unidade diferente
    criar_inscricao(client, pacientes[3], c["esp"], inicio="2026-10-20", fim="2026-10-25", periodo=None)  # janela fora
    criar_inscricao(client, pacientes[4], c["esp"], periodo="noite")  # vaga às 09:00 é manhã
    consulta = consulta_futura(db, c, criar_usuario(db, nome="Dono da Consulta"))
    client.post(f"/api/consultas/{consulta.id}/cancelar", headers=auth(consulta.paciente))
    assert db.query(OfertaVaga).count() == 0


def test_inscricoes_canceladas_e_expiradas_nao_recebem_oferta(client, db, c):
    cancelada_usuario = criar_usuario(db, nome="Cancelado Paciente")
    expirada_usuario = criar_usuario(db, nome="Expirado Paciente")
    cancelada = criar_inscricao(client, cancelada_usuario, c["esp"], periodo=None).json()
    expirada = criar_inscricao(client, expirada_usuario, c["esp"], inicio="2026-10-01", fim="2026-10-02", periodo=None).json()
    client.post(f"/api/espera/inscricoes/{cancelada['id']}/cancelar", headers=auth(cancelada_usuario))
    service.processar(db)  # expira a inscrição com data_fim no passado
    consulta = consulta_futura(db, c, criar_usuario(db, nome="Dono da Consulta"))
    client.post(f"/api/consultas/{consulta.id}/cancelar", headers=auth(consulta.paciente))
    assert db.query(OfertaVaga).count() == 0
    db.refresh(db.get(InscricaoEspera, expirada["id"]))
    assert db.get(InscricaoEspera, expirada["id"]).status == "expirada"


def test_vaga_com_menos_de_duas_horas_nao_gera_oferta(client, db, c):
    criar_inscricao(client, c["paciente"], c["esp"], periodo=None)
    consulta = consulta_futura(db, c, criar_usuario(db, nome="Dono da Consulta"), inicio=f"{SEG} 09:00")
    r = client.post(f"/api/consultas/{consulta.id}/cancelar", headers=auth(c["recepcao"]))
    assert r.status_code == 200
    assert db.query(OfertaVaga).count() == 0


# ---------- aceite ----------

def _preparar_oferta(client, db, c):
    criar_inscricao(client, c["paciente"], c["esp"], periodo=None)
    consulta = consulta_futura(db, c, criar_usuario(db, nome="Dono da Consulta"))
    client.post(f"/api/consultas/{consulta.id}/cancelar", headers=auth(consulta.paciente))
    return _oferta_unica(db)


def test_aceitar_cria_consulta_e_marca_oferta_aceita(client, db, c):
    oferta = _preparar_oferta(client, db, c)
    r = client.post(f"/api/espera/ofertas/{oferta.id}/aceitar", headers=auth(c["paciente"]))
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "marcada"
    assert r.json()["profissional"]["id"] == c["prof"].id
    db.refresh(oferta)
    assert oferta.status == "aceita"
    assert oferta.consulta_criada_id == r.json()["id"]
    assert oferta.respondida_em is not None
    assert db.query(Notificacao).filter_by(tipo="consulta_marcada", usuario_id=c["paciente"].id).count() == 1
    minhas = client.get("/api/consultas/minhas", headers=auth(c["paciente"])).json()
    assert minhas["proximas"][0]["id"] == r.json()["id"]


def test_aceite_de_oferta_alheia_e_bloqueado(client, db, c):
    oferta = _preparar_oferta(client, db, c)
    outro = criar_usuario(db, nome="Outro Paciente")
    assert client.post(f"/api/espera/ofertas/{oferta.id}/aceitar", headers=auth(outro)).status_code == 404


def test_aceite_duplicado_e_bloqueado(client, db, c):
    oferta = _preparar_oferta(client, db, c)
    assert client.post(f"/api/espera/ofertas/{oferta.id}/aceitar", headers=auth(c["paciente"])).status_code == 201
    r = client.post(f"/api/espera/ofertas/{oferta.id}/aceitar", headers=auth(c["paciente"]))
    assert r.status_code == 422
    assert db.query(Consulta).filter_by(profissional_id=c["prof"].id, status="marcada").count() == 1


def test_aceitar_vaga_ocupada_por_terceiro_marca_indisponivel(client, db, c):
    oferta = _preparar_oferta(client, db, c)
    terceiro = criar_usuario(db, nome="Terceiro Paciente")
    r = client.post("/api/consultas", json={
        "profissional_id": c["prof"].id, "unidade_id": c["centro"].id, "tipo_consulta_id": c["tipo"].id,
        "inicio": oferta.inicio.isoformat(), "forma_pagamento": "particular",
    }, headers=auth(terceiro))
    assert r.status_code == 201, r.text
    db.refresh(oferta)
    assert oferta.status == "indisponivel"  # invalidada na mesma transação do agendamento público
    r = client.post(f"/api/espera/ofertas/{oferta.id}/aceitar", headers=auth(c["paciente"]))
    assert r.status_code == 409
    db.refresh(oferta)
    assert oferta.status == "indisponivel"
    assert db.query(Consulta).filter_by(profissional_id=c["prof"].id, status="marcada").count() == 1


def test_agendamento_publico_nao_invalida_a_oferta_que_esta_sendo_consumida(client, db, c):
    oferta = _preparar_oferta(client, db, c)
    assert client.post(f"/api/espera/ofertas/{oferta.id}/aceitar", headers=auth(c["paciente"])).status_code == 201
    db.refresh(oferta)
    assert oferta.status == "aceita"  # não virou indisponivel


def test_duas_aceitacoes_simultaneas_so_uma_vence(client, db, c):
    oferta = _preparar_oferta(client, db, c)
    oferta_id, paciente_id = oferta.id, c["paciente"].id
    barreira = Barrier(2)
    resultados = []

    def aceitar():
        with SessionLocal() as sessao:
            paciente = sessao.get(Usuario, paciente_id)
            barreira.wait()
            try:
                service.aceitar(sessao, oferta_id, paciente)
                resultados.append("ok")
            except (RegraViolada, Conflito):
                sessao.rollback()
                resultados.append("conflito")

    threads = [Thread(target=aceitar) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(resultados) == ["conflito", "ok"]
    db.refresh(oferta)
    assert oferta.status == "aceita"
    assert db.query(Consulta).filter_by(profissional_id=c["prof"].id, status="marcada").count() == 1


def test_duas_ofertas_sobrepostas_simultaneas_so_uma_pendente(client, db, c):
    p1 = criar_usuario(db, nome="Espera Um")
    p2 = criar_usuario(db, nome="Espera Dois")
    criar_inscricao(client, p1, c["esp"], periodo=None)
    criar_inscricao(client, p2, c["esp"], periodo=None)
    c1 = consulta_futura(db, c, p1, inicio="2026-10-14 09:00")
    c2 = consulta_futura(db, c, p2, inicio="2026-10-14 09:15")  # sobrepõe 09:00–09:30
    barreira = Barrier(2)
    resultados = []

    def cancelar(consulta_id, usuario_id):
        with SessionLocal() as sessao:
            usuario = sessao.get(Usuario, usuario_id)
            consulta = sessao.get(Consulta, consulta_id)
            barreira.wait()
            try:
                agendamento_service.cancelar(sessao, consulta, usuario)
                resultados.append("ok")
            except Exception:
                sessao.rollback()
                resultados.append("erro")

    threads = [Thread(target=cancelar, args=(c1.id, p1.id)), Thread(target=cancelar, args=(c2.id, p2.id))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(resultados) == ["ok", "ok"]
    pendentes = db.query(OfertaVaga).filter_by(status="pendente").all()
    assert len(pendentes) == 1  # só uma vaga sobreposta convidada por vez
    assert db.query(Notificacao).filter_by(tipo="oportunidade_vaga").count() == 1


# ---------- recusa, expiração e reaper ----------

def test_recusar_marca_e_avanca_para_o_proximo(client, db, c):
    primeiro = criar_usuario(db, nome="Primeiro Paciente")
    segundo = criar_usuario(db, nome="Segundo Paciente")
    criar_inscricao(client, primeiro, c["esp"], periodo=None)
    criar_inscricao(client, segundo, c["esp"], periodo=None)
    consulta = consulta_futura(db, c, criar_usuario(db, nome="Dono da Consulta"))
    client.post(f"/api/consultas/{consulta.id}/cancelar", headers=auth(consulta.paciente))
    oferta_primeiro = db.query(OfertaVaga).filter_by(status="pendente").one()
    assert oferta_primeiro.inscricao.paciente_id == primeiro.id
    r = client.post(f"/api/espera/ofertas/{oferta_primeiro.id}/recusar", headers=auth(primeiro))
    assert r.status_code == 204, r.text
    db.refresh(oferta_primeiro)
    assert oferta_primeiro.status == "recusada" and oferta_primeiro.respondida_em is not None
    oferta_segundo = db.query(OfertaVaga).filter_by(status="pendente").one()
    assert oferta_segundo.inscricao.paciente_id == segundo.id
    assert db.query(Notificacao).filter_by(tipo="oportunidade_vaga").count() == 2


def test_expiracao_avanca_para_o_proximo_e_reaper_e_idempotente(client, db, c):
    primeiro = criar_usuario(db, nome="Primeiro Paciente")
    segundo = criar_usuario(db, nome="Segundo Paciente")
    criar_inscricao(client, primeiro, c["esp"], periodo=None)
    criar_inscricao(client, segundo, c["esp"], periodo=None)
    consulta = consulta_futura(db, c, criar_usuario(db, nome="Dono da Consulta"))
    client.post(f"/api/consultas/{consulta.id}/cancelar", headers=auth(consulta.paciente))
    oferta = db.query(OfertaVaga).filter_by(status="pendente").one()
    oferta.expira_em = local("2026-10-11 08:00")  # já vencida, antes da persistência
    db.commit()
    primeira = service.processar(db)
    assert primeira["ofertas_processadas"] == 1
    db.refresh(oferta)
    assert oferta.status == "expirada"
    pendente = db.query(OfertaVaga).filter_by(status="pendente").one()
    assert pendente.inscricao.paciente_id == segundo.id
    segunda = service.processar(db)
    assert segunda["ofertas_processadas"] == 0  # idempotente


def test_listar_ofertas_dispara_o_reaper(client, db, c):
    criar_inscricao(client, c["paciente"], c["esp"], periodo=None)
    consulta = consulta_futura(db, c, criar_usuario(db, nome="Dono da Consulta"))
    client.post(f"/api/consultas/{consulta.id}/cancelar", headers=auth(consulta.paciente))
    oferta = db.query(OfertaVaga).filter_by(status="pendente").one()
    oferta.expira_em = local("2026-10-11 08:00")
    db.commit()
    corpo = client.get("/api/espera/ofertas", headers=auth(c["paciente"])).json()
    assert corpo["itens"][0]["status"] == "expirada"


def test_aceitar_oferta_expirada_devolve_422(client, db, c):
    oferta = _preparar_oferta(client, db, c)
    oferta.expira_em = local("2026-10-11 08:00")
    db.commit()
    r = client.post(f"/api/espera/ofertas/{oferta.id}/aceitar", headers=auth(c["paciente"]))
    assert r.status_code == 422
    db.refresh(oferta)
    assert oferta.status == "expirada"


def test_oferta_de_inscricao_cancelada_nao_pode_ser_aceita(client, db, c):
    criar_inscricao(client, c["paciente"], c["esp"], periodo=None)
    consulta = consulta_futura(db, c, criar_usuario(db, nome="Dono da Consulta"))
    client.post(f"/api/consultas/{consulta.id}/cancelar", headers=auth(consulta.paciente))
    oferta = db.query(OfertaVaga).filter_by(status="pendente").one()
    inscricao_id = oferta.inscricao_id
    client.post(f"/api/espera/inscricoes/{inscricao_id}/cancelar", headers=auth(c["paciente"]))
    r = client.post(f"/api/espera/ofertas/{oferta.id}/aceitar", headers=auth(c["paciente"]))
    assert r.status_code == 422
    db.refresh(oferta)
    assert oferta.status == "indisponivel"


# ---------- correções da auditoria (2026-11-17): M1/M2 — concorrência e ofertas vencidas ----------

def _correr_em_par(funcoes) -> list[str]:
    """Roda duas operações simultâneas, cada uma em sessão própria; registra 'ok',
    'conflito' (erro controlado de domínio) ou 'erro' (qualquer outra exceção)."""
    barreira = Barrier(len(funcoes))
    resultados = []

    def alvo(funcao):
        with SessionLocal() as sessao:
            barreira.wait()
            try:
                funcao(sessao)
                resultados.append("ok")
            except (RegraViolada, Conflito):
                sessao.rollback()
                resultados.append("conflito")
            except Exception:
                sessao.rollback()
                resultados.append("erro")

    threads = [Thread(target=alvo, args=(f,)) for f in funcoes]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return resultados


def test_cancelar_versus_remarcar_simultaneos_so_um_vence(client, db, c):
    """M1 — Teste A: sem deadlock; um vence, o perdedor recebe conflito controlado."""
    criar_inscricao(client, c["paciente"], c["esp"], periodo=None)
    paciente = criar_usuario(db, nome="Dono da Consulta")
    consulta = consulta_futura(db, c, paciente)
    consulta_id, paciente_id = consulta.id, paciente.id
    novo_inicio = local("2026-10-14 13:00")

    def cancelar_par(sessao):
        usuario = sessao.get(Usuario, paciente_id)
        alvo = sessao.get(Consulta, consulta_id)
        agendamento_service.cancelar(sessao, alvo, usuario)

    def remarcar_par(sessao):
        usuario = sessao.get(Usuario, paciente_id)
        alvo = sessao.get(Consulta, consulta_id)
        agendamento_service.remarcar(sessao, alvo, usuario, novo_inicio, None)

    resultados = _correr_em_par([cancelar_par, remarcar_par])
    assert "erro" not in resultados  # nenhum DeadlockDetected/HTTP 500
    assert sorted(resultados) == ["conflito", "ok"]
    antiga = db.get(Consulta, consulta_id)
    db.refresh(antiga)
    assert antiga.status == "cancelada_paciente"
    novas = db.query(Consulta).filter_by(consulta_origem_id=consulta_id).all()
    assert len(novas) in (0, 1)  # só a remarcação vencedora pode ter criado a nova
    if novas:  # a remarcação venceu
        assert novas[0].inicio == novo_inicio
    # o horário antigo não tem consulta ativa; no máximo uma oferta válida para a vaga
    assert db.query(Consulta).filter_by(profissional_id=c["prof"].id, inicio=consulta.inicio,
                                        status="marcada").count() == 0
    pendentes = db.query(OfertaVaga).filter_by(profissional_id=c["prof"].id,
                                               inicio=consulta.inicio, status="pendente").all()
    assert len(pendentes) <= 1
    assert db.query(Notificacao).filter_by(tipo="oportunidade_vaga").count() == len(pendentes)
    # histórico da consulta antiga: exatamente uma transição de cancelamento
    assert db.query(HistoricoStatus).filter_by(consulta_id=consulta_id).count() == 1


def test_remarcar_versus_remarcar_simultaneos_so_uma_vence(client, db, c):
    """M1 — Teste B: duas remarcações simultâneas; uma vence, nenhuma consulta duplicada."""
    criar_inscricao(client, c["paciente"], c["esp"], periodo=None)
    paciente = criar_usuario(db, nome="Dono da Consulta")
    consulta = consulta_futura(db, c, paciente)
    consulta_id, paciente_id = consulta.id, paciente.id

    def remarcar_para(inicio):
        def funcao(sessao):
            usuario = sessao.get(Usuario, paciente_id)
            alvo = sessao.get(Consulta, consulta_id)
            agendamento_service.remarcar(sessao, alvo, usuario, inicio, None)
        return funcao

    resultados = _correr_em_par([remarcar_para(local("2026-10-14 13:00")),
                                 remarcar_para(local("2026-10-14 14:00"))])
    assert "erro" not in resultados  # nenhum IntegrityError inesperado
    assert sorted(resultados) == ["conflito", "ok"]
    antiga = db.get(Consulta, consulta_id)
    db.refresh(antiga)
    assert antiga.status == "cancelada_paciente"
    novas = db.query(Consulta).filter_by(consulta_origem_id=consulta_id).all()
    assert len(novas) == 1  # nenhuma consulta duplicada
    assert novas[0].remarcacoes == 1
    assert db.query(HistoricoStatus).filter_by(consulta_id=consulta_id).count() == 1
    assert db.query(OfertaVaga).filter_by(status="pendente").count() == 1


def test_cancelamento_concorrente_duplicado_so_um_vence(client, db, c):
    """M1 — Teste D: dois cancelamentos simultâneos; uma transição, uma oferta, uma notificação."""
    criar_inscricao(client, c["paciente"], c["esp"], periodo=None)
    paciente = criar_usuario(db, nome="Dono da Consulta")
    consulta = consulta_futura(db, c, paciente)
    consulta_id, paciente_id = consulta.id, paciente.id

    def cancelar_par(sessao):
        usuario = sessao.get(Usuario, paciente_id)
        alvo = sessao.get(Consulta, consulta_id)
        agendamento_service.cancelar(sessao, alvo, usuario)

    resultados = _correr_em_par([cancelar_par, cancelar_par])
    assert "erro" not in resultados
    assert sorted(resultados) == ["conflito", "ok"]
    antiga = db.get(Consulta, consulta_id)
    db.refresh(antiga)
    assert antiga.status == "cancelada_paciente"
    assert db.query(HistoricoStatus).filter_by(consulta_id=consulta_id).count() == 1
    assert db.query(OfertaVaga).filter_by(status="pendente").count() == 1
    assert db.query(Notificacao).filter_by(tipo="oportunidade_vaga").count() == 1


def test_oferta_vencida_fora_do_lote_do_reaper_e_processada_direcionada(client, db, c):
    """M2 — Teste C: a oferta conflitante vencida (id 61) fica além do lote de 50 do reaper;
    o cancelamento a expira direcionadamente e cria a nova oferta sem violar o índice único."""
    primeiro = criar_usuario(db, nome="Primeiro Espera")
    segundo = criar_usuario(db, nome="Segundo Espera")
    criar_inscricao(client, primeiro, c["esp"], periodo=None)
    inscricao_segundo = criar_inscricao(client, segundo, c["esp"], periodo=None).json()
    consulta = consulta_futura(db, c, criar_usuario(db, nome="Dono da Consulta"))
    # 60 ofertas vencidas de outro profissional ocupam os 60 primeiros ids; o reaper
    # (LIMITE_REAPER = 50) nunca alcança a conflitante (id 61) do profissional testado
    outra_esp = criar_especialidade(db, "Pediatria", (("Consulta", 30, 20000),))
    prof_outro = criar_profissional(db, nome="Dr. Outro", especialidades=[c["esp"]], unidades=[c["centro"]])
    vencido_em = local("2026-10-11 08:00")
    for i in range(60):
        preenchedor = Usuario(
            nome=f"Preenchedor {i:02d}", email=f"preenchedor{i:02d}@teste.com",
            data_nascimento=date(1990, 1, 1), telefone="91999990000",
            senha_hash=hash_senha(SENHA), perfil="paciente",
        )
        db.add(preenchedor)
        db.flush()
        inscricao = InscricaoEspera(
            paciente_id=preenchedor.id, especialidade_id=outra_esp.id,
            data_inicio=SEG, data_fim="2026-10-18", periodo=None, status="ativa",
        )
        db.add(inscricao)
        db.flush()
        inicio = local(f"2026-10-13 {8 + i // 12:02d}:{5 * (i % 12):02d}")
        fim = inicio + timedelta(minutes=30)
        origem = Consulta(
            paciente_id=preenchedor.id, profissional_id=prof_outro.id, unidade_id=c["centro"].id,
            tipo_consulta_id=c["tipo"].id, inicio=inicio, fim=fim,
            status="marcada", preco_centavos=25000, criado_por_id=preenchedor.id,
        )
        db.add(origem)
        db.flush()
        db.add(OfertaVaga(
            inscricao_id=inscricao.id, consulta_origem_id=origem.id,
            profissional_id=prof_outro.id, unidade_id=c["centro"].id, tipo_consulta_id=c["tipo"].id,
            inicio=inicio, fim=fim, status="pendente", expira_em=vencido_em,
        ))
    # oferta conflitante do profissional testado: pendente vencida no mesmo início da vaga
    db.add(OfertaVaga(
        inscricao_id=inscricao_segundo["id"], consulta_origem_id=consulta.id,
        profissional_id=c["prof"].id, unidade_id=c["centro"].id, tipo_consulta_id=c["tipo"].id,
        inicio=consulta.inicio, fim=consulta.fim, status="pendente", expira_em=vencido_em,
    ))
    db.commit()
    r = client.post(f"/api/consultas/{consulta.id}/cancelar", headers=auth(consulta.paciente))
    assert r.status_code == 200, r.text  # sem violação de unicidade e sem HTTP 500
    conflitante = db.query(OfertaVaga).filter_by(consulta_origem_id=consulta.id, status="expirada").one()
    db.refresh(conflitante)
    assert conflitante.respondida_em is not None  # processada pelo mecanismo direcionado
    pendente = db.query(OfertaVaga).filter_by(profissional_id=c["prof"].id, status="pendente").one()
    assert pendente.inicio == consulta.inicio
    assert pendente.inscricao.paciente_id == primeiro.id  # FIFO preservado


def test_conflito_de_oferta_em_savepoint_nao_derruba_a_transacao(client, db, c):
    """M2: criação de oferta em savepoint — duplicidade esperada preserva as escritas da
    transação maior, sem duplicata e sem notificação duplicada."""
    inscricao_id = criar_inscricao(client, c["paciente"], c["esp"], periodo=None).json()["id"]
    consulta = consulta_futura(db, c, criar_usuario(db, nome="Dono da Consulta"))
    outra = criar_inscricao(client, criar_usuario(db, nome="Espera Existente"), c["esp"], periodo=None).json()
    db.add(OfertaVaga(
        inscricao_id=outra["id"], consulta_origem_id=consulta.id,
        profissional_id=c["prof"].id, unidade_id=c["centro"].id, tipo_consulta_id=c["tipo"].id,
        inicio=consulta.inicio, fim=consulta.fim, status="pendente",
        expira_em=local("2026-10-13 08:00"),
    ))
    db.commit()
    alvo = db.get(Consulta, consulta.id)
    alvo.status = "cancelada_paciente"  # escrita pendente da transação maior
    resultado = service._criar_oferta_isolada(db, db.get(InscricaoEspera, inscricao_id), consulta)
    assert resultado is service.VAGA_JA_OFERTADA  # já existe pendente para o mesmo início
    db.commit()  # a transação maior conclui preservando a escrita
    assert db.get(Consulta, consulta.id).status == "cancelada_paciente"
    assert db.query(OfertaVaga).count() == 1  # nenhuma duplicata criada
    assert db.query(Notificacao).filter_by(tipo="oportunidade_vaga").count() == 0


def test_remarcacao_nao_duplica_oferta_equivalente_existente(client, db, c):
    """M2 — Teste E: com oferta pendente válida para o horário antigo, a remarcação segue
    consistente (antiga cancelada, nova criada) sem duplicar oferta nem notificação."""
    criar_inscricao(client, c["paciente"], c["esp"], periodo=None)
    paciente = criar_usuario(db, nome="Dono da Consulta")
    consulta = consulta_futura(db, c, paciente)
    existente = criar_inscricao(client, criar_usuario(db, nome="Espera Existente"), c["esp"], periodo=None).json()
    db.add(OfertaVaga(
        inscricao_id=existente["id"], consulta_origem_id=consulta.id,
        profissional_id=c["prof"].id, unidade_id=c["centro"].id, tipo_consulta_id=c["tipo"].id,
        inicio=consulta.inicio, fim=consulta.fim, status="pendente",
        expira_em=local("2026-10-13 08:00"),
    ))
    db.commit()
    r = client.post(f"/api/consultas/{consulta.id}/remarcar",
                    json={"inicio": "2026-10-14T13:00:00-03:00"}, headers=auth(paciente))
    assert r.status_code == 201, r.text
    antiga = db.get(Consulta, consulta.id)
    db.refresh(antiga)
    assert antiga.status == "cancelada_paciente"
    assert db.query(Consulta).filter_by(consulta_origem_id=consulta.id).count() == 1
    assert db.query(OfertaVaga).count() == 1  # a oferta equivalente já existia
    assert db.query(Notificacao).filter_by(tipo="oportunidade_vaga").count() == 0


# ---------- permissões do painel ----------

def test_recepcao_acessa_apenas_sua_unidade_e_admin_todas(client, db, c):
    norte = criar_unidade(db, nome="Unidade Norte")
    outro_paciente = criar_usuario(db, nome="Inscrito Paciente")
    criar_inscricao(client, outro_paciente, c["esp"])
    admin = criar_usuario(db, "admin")
    # recepção vinculada ao centro
    r = client.get(f"/api/espera/unidades/{c['centro'].id}/inscricoes", headers=auth(c["recepcao"]))
    assert r.status_code == 200 and r.json()["total"] == 1
    assert r.json()["itens"][0]["paciente"]["nome"] == "Inscrito Paciente"
    r = client.get(f"/api/espera/unidades/{norte.id}/inscricoes", headers=auth(c["recepcao"]))
    assert r.status_code == 403
    # admin acessa todas
    assert client.get(f"/api/espera/unidades/{norte.id}/inscricoes", headers=auth(admin)).status_code == 200
    # paciente e profissional não acessam
    assert client.get(f"/api/espera/unidades/{c['centro'].id}/inscricoes", headers=auth(c["paciente"])).status_code == 403
    assert client.get(f"/api/espera/unidades/{c['centro'].id}/inscricoes", headers=auth(c["prof_usuario"])).status_code == 403


def test_painel_filtra_e_pagina(client, db, c):
    for i in range(12):
        paciente = criar_usuario(db, nome=f"Paciente Fila {i:02d}")
        assert criar_inscricao(client, paciente, c["esp"], inicio="2026-10-14", fim="2026-10-14").status_code == 201
    p1 = client.get(f"/api/espera/unidades/{c['centro'].id}/inscricoes", headers=auth(c["recepcao"])).json()
    p2 = client.get(f"/api/espera/unidades/{c['centro'].id}/inscricoes",
                    params={"pagina": 2}, headers=auth(c["recepcao"])).json()
    assert (len(p1["itens"]), len(p2["itens"]), p1["total"], p1["paginas"]) == (10, 2, 12, 2)
    ativas = client.get(f"/api/espera/unidades/{c['centro'].id}/inscricoes",
                        params={"status_inscricao": "ativa"}, headers=auth(c["recepcao"])).json()
    assert ativas["total"] == 12
    canceladas = client.get(f"/api/espera/unidades/{c['centro'].id}/inscricoes",
                            params={"status_inscricao": "cancelada"}, headers=auth(c["recepcao"])).json()
    assert canceladas["total"] == 0


# ---------- seed e constraints do banco ----------

def test_seed_nao_cria_ofertas_nem_notificacoes_de_espera(client, db):
    assert popular(db) is True
    assert db.query(OfertaVaga).count() == 0
    assert db.query(Notificacao).filter_by(tipo="oportunidade_vaga").count() == 0


@pytest.mark.parametrize("campo", [
    {"status": "sei_la"},
    {"periodo": "madrugada"},
])
def test_banco_recusa_status_e_periodo_invalidos_de_inscricao(db, c, campo):
    base = {"paciente_id": c["paciente"].id, "especialidade_id": c["esp"].id,
            "data_inicio": SEG, "data_fim": "2026-10-18", "status": "ativa"}
    db.add(InscricaoEspera(**{**base, **campo}))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_banco_recusa_datas_invertidas_de_inscricao(db, c):
    db.add(InscricaoEspera(paciente_id=c["paciente"].id, especialidade_id=c["esp"].id,
                           data_inicio="2026-10-18", data_fim=SEG, status="ativa"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_banco_recusa_oferta_duplicada_por_inscricao_e_vaga(client, db, c):
    oferta = _preparar_oferta(client, db, c)
    duplicada = OfertaVaga(
        inscricao_id=oferta.inscricao_id, consulta_origem_id=oferta.consulta_origem_id,
        profissional_id=c["prof"].id, unidade_id=c["centro"].id, tipo_consulta_id=c["tipo"].id,
        inicio=local("2026-10-15 09:00"), fim=local("2026-10-15 09:30"),
        status="pendente", expira_em=local("2026-10-13 08:00"),
    )
    db.add(duplicada)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_banco_recusa_duas_pendentes_no_mesmo_inicio_do_mesmo_profissional(client, db, c):
    oferta = _preparar_oferta(client, db, c)
    outra_inscricao = criar_inscricao(client, criar_usuario(db, nome="Outro Espera"), c["esp"], periodo=None).json()
    outra_consulta = consulta_futura(db, c, criar_usuario(db, nome="Outro Dono"), inicio="2026-10-15 09:00")
    db.add(OfertaVaga(
        inscricao_id=outra_inscricao["id"], consulta_origem_id=outra_consulta.id,
        profissional_id=c["prof"].id, unidade_id=c["centro"].id, tipo_consulta_id=c["tipo"].id,
        inicio=oferta.inicio, fim=oferta.fim, status="pendente", expira_em=oferta.expira_em,
    ))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
