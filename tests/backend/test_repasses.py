"""Repasses e comissões dos profissionais (SPEC/2026-11-28-repasses-profissionais.md)."""
import json
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from app.agendamento.models import Consulta
from app.auditoria.models import RegistroAuditoria
from app.convenios.models import Pagamento
from app.core.tempo import Relogio, agora_utc
from app.repasses import service as repasses_service
from app.repasses.models import AjusteRepasse, RegraRepasse, Repasse
from apoio import (
    auth,
    criar_consulta,
    criar_especialidade,
    criar_profissional,
    criar_unidade,
    criar_usuario,
    local,
)

HOJE = date.today()
JANELA = {"data_inicio": (HOJE - timedelta(days=1)).isoformat(), "data_fim": (HOJE + timedelta(days=1)).isoformat()}
# janela do relógio controlado pela fixture (2026-10-05), usada nos testes de filtro com criado_em explícito
JANELA_OKT = {"data_inicio": "2026-10-01", "data_fim": "2026-10-31"}


@pytest.fixture
def c(db):
    Relogio.atual = local("2026-10-05 08:00")
    centro = criar_unidade(db)
    sul = criar_unidade(db, nome="Unidade Sul")
    esp = criar_especialidade(db, tipos=(("Consulta", 30, 25000),))
    prof_usuario = criar_usuario(db, "profissional", nome="Dr. João Souza")
    prof_a = criar_profissional(db, "Dr. João Souza", especialidades=[esp], unidades=[centro], usuario=prof_usuario)
    prof_b = criar_profissional(db, "Dra. Sul", especialidades=[esp], unidades=[sul])
    paciente = criar_usuario(db, nome="Maria Paciente")
    return {"centro": centro, "sul": sul, "tipo": esp.tipos[0], "prof_a": prof_a, "prof_b": prof_b,
            "prof_usuario": prof_usuario, "paciente": paciente,
            "admin": criar_usuario(db, "admin", nome="Ana Admin"),
            "recepcao": criar_usuario(db, "recepcao", nome="Rosa Recepção")}


def regra(client, c, **extra):
    dados = {"profissional_id": c["prof_a"].id, "unidade_id": c["centro"].id, "tipo": "percentual",
             "percentual": 30, "vigencia_inicio": "2026-10-01", "vigencia_fim": "2026-10-31", **extra}
    return client.post("/api/repasses/regras", json=dados, headers=auth(c["admin"]))


def consulta_com_pagamento(db, c, *, status="em_atendimento", forma_pagamento="particular",
                           inicio="2026-10-12 09:00", pagamento=("pago", "2026-10-10 08:00"),
                           preco=25000, profissional="prof_a", unidade="centro"):
    consulta = criar_consulta(db, c["paciente"], c[profissional], c[unidade], c["tipo"], local(inicio), status=status)
    consulta.forma_pagamento = forma_pagamento
    if status == "em_atendimento":
        consulta.atendimento_inicio = local(inicio)  # exigido pela auditoria da finalização
    db.commit()
    if pagamento is not None:
        situacao, pago_em = pagamento
        db.add(Pagamento(
            consulta_id=consulta.id, forma="pix", status=situacao, valor_centavos=preco,
            criado_em=local("2026-10-10 08:00"), pago_em=local(pago_em) if pago_em else None,
        ))
        db.commit()
    return consulta


def finalizar(client, c, consulta_id, anotacao="Atendimento realizado."):
    return client.post(f"/api/consultas/{consulta_id}/finalizar", json={"anotacao": anotacao},
                       headers=auth(c["prof_usuario"]))


def confirmar(client, c, pagamento_id, usuario=None):
    return client.post(f"/api/pagamentos/{pagamento_id}/confirmar", headers=auth(usuario or c["admin"]))


def repasses_do(db, consulta_id):
    return db.scalars(select(Repasse).where(Repasse.consulta_id == consulta_id)).all()


def auditoria(db, acao):
    return db.scalars(select(RegistroAuditoria).where(RegistroAuditoria.acao == acao)).all()


# ---------- regras: validações e permissões ----------

def test_admin_cria_regras_percentual_e_fixa(client, db, c):
    assert regra(client, c).status_code == 201
    fixa = regra(client, c, tipo="fixo", percentual=None, valor_fixo_centavos=8000,
                 vigencia_inicio="2026-11-01", vigencia_fim=None).json()
    assert fixa["tipo"] == "fixo" and fixa["valor_fixo_centavos"] == 8000 and fixa["percentual"] is None
    assert fixa["profissional_nome"] == "Dr. João Souza" and fixa["unidade_nome"] == "Unidade Centro"
    assert auditoria(db, "regra_repasse.criar")


def test_regra_valida_entradas_e_vigencias(client, db, c):
    assert regra(client, c, percentual=0).status_code == 422
    assert regra(client, c, percentual=101).status_code == 422
    assert regra(client, c, percentual=None).status_code == 422
    assert regra(client, c, percentual=30, valor_fixo_centavos=1000).status_code == 422
    assert regra(client, c, tipo="fixo", valor_fixo_centavos=0).status_code == 422
    assert regra(client, c, tipo="fixo", percentual=10).status_code == 422
    assert regra(client, c, vigencia_inicio="2026-10-31", vigencia_fim="2026-10-01").status_code == 422
    assert regra(client, c, profissional_id=9999).status_code == 404
    assert regra(client, c, unidade_id=9999).status_code == 404
    assert regra(client, c, tipo="percentual", percentual=30, valor_fixo_centavos=None).status_code == 201


def test_regra_rejeita_vigencia_sobreposta(client, db, c):
    assert regra(client, c).status_code == 201
    # mesma vigência: sobreposição total
    assert regra(client, c).status_code == 409
    # toca na borda final da existente
    assert regra(client, c, vigencia_inicio="2026-10-31").status_code == 409
    # toca na borda inicial da existente
    assert regra(client, c, vigencia_inicio="2026-09-15", vigencia_fim="2026-10-01").status_code == 409
    # contém a existente
    assert regra(client, c, vigencia_inicio="2026-09-01", vigencia_fim="2026-11-30").status_code == 409
    # depois do fim: sem conflito
    assert regra(client, c, vigencia_inicio="2026-11-01", vigencia_fim=None).status_code == 201


def test_regras_so_admin(client, c):
    dados = {"profissional_id": c["prof_a"].id, "unidade_id": c["centro"].id, "tipo": "percentual",
             "percentual": 30, "vigencia_inicio": "2026-10-01"}
    for usuario in (c["prof_usuario"], c["recepcao"], c["paciente"]):
        r = client.post("/api/repasses/regras", json=dados, headers=auth(usuario))
        assert r.status_code == 403
    assert client.post("/api/repasses/regras", json=dados).status_code == 401
    for usuario in (c["prof_usuario"], c["recepcao"], c["paciente"]):
        assert client.get("/api/repasses/regras", headers=auth(usuario)).status_code == 403


# ---------- geração automática ----------

def test_geracao_percentual_na_finalizacao(client, db, c):
    assert regra(client, c).status_code == 201
    consulta = consulta_com_pagamento(db, c)  # pagamento pago antes da finalização
    assert finalizar(client, c, consulta.id).status_code == 200
    repasses = repasses_do(db, consulta.id)
    assert len(repasses) == 1
    assert repasses[0].valor_repasse_centavos == 7500  # 30% de 25000
    assert repasses[0].valor_recebido_centavos == 25000
    assert repasses[0].tipo_aplicado == "percentual" and repasses[0].percentual_aplicado == 30
    registros = auditoria(db, "repasse.gerar")
    assert len(registros) == 1 and registros[0].perfil == "sistema"
    assert registros[0].unidade_id == c["centro"].id


def test_geracao_percentual_arredonda_e_fixo_limita_ao_recebido(client, db, c):
    assert regra(client, c, percentual=30).status_code == 201
    consulta = consulta_com_pagamento(db, c, preco=10003)
    assert finalizar(client, c, consulta.id).status_code == 200
    assert repasses_do(db, consulta.id)[0].valor_repasse_centavos == 3001  # (10003*30+50)//100
    # fixo menor que o recebido
    assert regra(client, c, profissional_id=c["prof_b"].id, unidade_id=c["sul"].id, tipo="fixo",
                 percentual=None, valor_fixo_centavos=8000).status_code == 201
    consulta2 = consulta_com_pagamento(db, c, profissional="prof_b", unidade="sul", inicio="2026-10-12 10:00",
                                       status="realizada")
    repasses_service.gerar_repasse_se_pago(db, consulta2)
    db.commit()
    assert repasses_do(db, consulta2.id)[0].valor_repasse_centavos == 8000
    # fixo maior que o recebido: limitado ao recebido
    assert regra(client, c, profissional_id=c["prof_b"].id, unidade_id=c["sul"].id, tipo="fixo",
                 percentual=None, valor_fixo_centavos=30000, vigencia_inicio="2026-11-01",
                 vigencia_fim=None).status_code == 201
    consulta3 = consulta_com_pagamento(db, c, profissional="prof_b", unidade="sul", inicio="2026-11-05 10:00",
                                       status="realizada")
    repasses_service.gerar_repasse_se_pago(db, consulta3)
    db.commit()
    assert repasses_do(db, consulta3.id)[0].valor_repasse_centavos == 25000


def test_geracao_na_confirmacao_do_pagamento_apos_finalizacao(client, db, c):
    assert regra(client, c).status_code == 201
    consulta = consulta_com_pagamento(db, c, status="realizada", pagamento=("pendente", None))
    # finalizada sem pagamento pago: nada é gerado na hora (já estava realizada antes do pagamento)
    repasses_service.gerar_repasse_se_pago(db, consulta)
    db.commit()
    assert repasses_do(db, consulta.id) == []
    # recepção/admin confirma o pagamento depois: repasse é gerado
    pagamento = db.scalar(select(Pagamento).where(Pagamento.consulta_id == consulta.id))
    assert confirmar(client, c, pagamento.id).status_code == 200
    assert len(repasses_do(db, consulta.id)) == 1


def test_geracao_idempotente(client, db, c):
    assert regra(client, c).status_code == 201
    consulta = consulta_com_pagamento(db, c, status="realizada")
    repasses_service.gerar_repasse_se_pago(db, consulta)
    repasses_service.gerar_repasse_se_pago(db, consulta)  # segunda chamada não duplica
    db.commit()
    assert len(repasses_do(db, consulta.id)) == 1
    assert len(auditoria(db, "repasse.gerar")) == 1


def test_sem_regra_vigente_nao_gera(client, db, c):
    # regra vigente só até 2026-10-10: consulta em 12/10 fica fora
    assert regra(client, c, vigencia_inicio="2026-09-01", vigencia_fim="2026-10-10").status_code == 201
    consulta = consulta_com_pagamento(db, c)
    assert finalizar(client, c, consulta.id).status_code == 200
    assert repasses_do(db, consulta.id) == []
    # regra começa depois da consulta
    consulta2 = consulta_com_pagamento(db, c, inicio="2026-10-12 10:00")
    assert finalizar(client, c, consulta2.id).status_code == 200
    assert repasses_do(db, consulta2.id) == []


def test_sem_regra_e_convenio_nao_geram(client, db, c):
    consulta = consulta_com_pagamento(db, c)
    assert finalizar(client, c, consulta.id).status_code == 200
    assert repasses_do(db, consulta.id) == []
    # consulta por convênio não tem pagamento e não gera repasse
    consulta2 = consulta_com_pagamento(db, c, inicio="2026-10-12 10:00", forma_pagamento="convenio", pagamento=None)
    consulta2.status = "realizada"
    db.commit()
    repasses_service.gerar_repasse_se_pago(db, consulta2)
    db.commit()
    assert repasses_do(db, consulta2.id) == []


# ---------- estornos ----------

def test_estorno_antes_da_liquidacao_cancela_pendente(client, db, c):
    assert regra(client, c).status_code == 201
    consulta = consulta_com_pagamento(db, c, status="realizada")
    repasses_service.gerar_repasse_se_pago(db, consulta)
    db.commit()
    repasse = repasses_do(db, consulta.id)[0]
    repasses_service.tratar_estorno(db, consulta, "Cancelamento pelo paciente")
    db.commit()
    repasse = db.get(Repasse, repasse.id)
    assert repasse.situacao == "cancelado" and repasse.cancelado_em is not None
    assert repasse.valor_repasse_centavos == 7500  # histórico preservado
    registros = auditoria(db, "repasse.cancelar")
    assert len(registros) == 1 and registros[0].perfil == "sistema"


def test_estorno_depois_da_liquidacao_gera_debito_unico(client, db, c):
    assert regra(client, c).status_code == 201
    consulta = consulta_com_pagamento(db, c, status="realizada")
    repasses_service.gerar_repasse_se_pago(db, consulta)
    db.commit()
    repasse = repasses_do(db, consulta.id)[0]
    repasses_service.liquidar(db, c["admin"], repasse.id)
    repasses_service.tratar_estorno(db, consulta, "Cancelamento pelo paciente")
    db.commit()
    repasse = db.get(Repasse, repasse.id)
    assert repasse.situacao == "liquidado"  # histórico intacto
    assert repasse.liquidado_em is not None and repasse.liquidado_valor_centavos == 7500
    ajustes = db.scalars(select(AjusteRepasse).where(AjusteRepasse.repasse_id == repasse.id)).all()
    assert len(ajustes) == 1
    assert ajustes[0].tipo == "debito_estorno" and ajustes[0].valor_centavos == 7500
    assert ajustes[0].situacao == "pendente"
    # repetir o estorno não duplica o débito (RE4)
    repasses_service.tratar_estorno(db, consulta, "Cancelamento pelo paciente")
    db.commit()
    assert len(db.scalars(select(AjusteRepasse).where(AjusteRepasse.repasse_id == repasse.id)).all()) == 1
    assert len(auditoria(db, "ajuste_repasse.criar")) == 1


def test_estorno_sem_repasse_nao_altera_nada(client, db, c):
    consulta = consulta_com_pagamento(db, c)
    repasses_service.tratar_estorno(db, consulta, "Cancelamento")
    db.commit()
    assert repasses_do(db, consulta.id) == []
    assert auditoria(db, "repasse.cancelar") == []


# ---------- liquidação e compensação ----------

def test_liquidacao_registra_data_valor_e_responsavel(client, db, c):
    assert regra(client, c).status_code == 201
    consulta = consulta_com_pagamento(db, c, status="realizada")
    repasses_service.gerar_repasse_se_pago(db, consulta)
    db.commit()
    repasse = repasses_do(db, consulta.id)[0]
    r = client.post(f"/api/repasses/{repasse.id}/liquidar", headers=auth(c["admin"]))
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["situacao"] == "liquidado"
    assert corpo["liquidado_por_nome"] == "Ana Admin"
    assert corpo["liquidado_valor_centavos"] == 7500
    assert corpo["liquidado_em"] is not None
    # liquidado não volta: repetir → 422 e sem novo registro de auditoria
    assert client.post(f"/api/repasses/{repasse.id}/liquidar", headers=auth(c["admin"])).status_code == 422
    assert len(auditoria(db, "repasse.liquidar")) == 1


def test_liquidacao_nao_liquida_cancelado(client, db, c):
    assert regra(client, c).status_code == 201
    consulta = consulta_com_pagamento(db, c, status="realizada")
    repasses_service.gerar_repasse_se_pago(db, consulta)
    db.commit()
    repasse = repasses_do(db, consulta.id)[0]
    repasses_service.tratar_estorno(db, consulta, "Cancelamento")
    db.commit()
    r = client.post(f"/api/repasses/{repasse.id}/liquidar", headers=auth(c["admin"]))
    assert r.status_code == 422
    assert auditoria(db, "repasse.liquidar") == []


def test_liquidacao_e_consultas_so_admin(client, db, c):
    assert regra(client, c).status_code == 201
    consulta = consulta_com_pagamento(db, c, status="realizada")
    repasses_service.gerar_repasse_se_pago(db, consulta)
    db.commit()
    repasse = repasses_do(db, consulta.id)[0]
    for usuario in (c["prof_usuario"], c["recepcao"], c["paciente"]):
        assert client.post(f"/api/repasses/{repasse.id}/liquidar", headers=auth(usuario)).status_code == 403
    for usuario in (c["recepcao"], c["paciente"], c["prof_usuario"]):
        assert client.get("/api/repasses", params=JANELA, headers=auth(usuario)).status_code == 403
        assert client.get("/api/repasses/resumo", params=JANELA, headers=auth(usuario)).status_code == 403
        assert client.get("/api/repasses/ajustes", params=JANELA, headers=auth(usuario)).status_code == 403
    assert client.get("/api/repasses", params=JANELA).status_code == 401


def test_compensacao_de_ajuste(client, db, c):
    assert regra(client, c).status_code == 201
    consulta = consulta_com_pagamento(db, c, status="realizada")
    repasses_service.gerar_repasse_se_pago(db, consulta)
    db.commit()
    repasse = repasses_do(db, consulta.id)[0]
    repasses_service.liquidar(db, c["admin"], repasse.id)
    repasses_service.tratar_estorno(db, consulta, "Cancelamento pelo paciente")
    db.commit()
    ajuste = db.scalars(select(AjusteRepasse)).one()
    r = client.post(f"/api/repasses/ajustes/{ajuste.id}/compensar", headers=auth(c["admin"]))
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["situacao"] == "compensado" and corpo["compensado_por_nome"] == "Ana Admin"
    assert corpo["compensado_em"] is not None
    assert client.post(f"/api/repasses/ajustes/{ajuste.id}/compensar", headers=auth(c["admin"])).status_code == 422
    assert len(auditoria(db, "ajuste_repasse.compensar")) == 1


# ---------- consultas: listagem, resumo, detalhe ----------

def _inserir_repasse(db, c, *, consulta, criado, situacao="pendente", valor=7500, percentual=30):
    regra_obj = db.scalar(select(RegraRepasse).where(
        RegraRepasse.profissional_id == consulta.profissional_id,
        RegraRepasse.unidade_id == consulta.unidade_id,
    ))
    if regra_obj is None:
        regra_obj = RegraRepasse(
            profissional_id=consulta.profissional_id, unidade_id=consulta.unidade_id,
            tipo="percentual", percentual=percentual, vigencia_inicio=date(2026, 10, 1), vigencia_fim=None,
        )
        db.add(regra_obj)
        db.flush()
    db.add(Repasse(
        consulta_id=consulta.id, profissional_id=consulta.profissional_id, unidade_id=consulta.unidade_id,
        regra_id=regra_obj.id, valor_recebido_centavos=25000, tipo_aplicado="percentual",
        percentual_aplicado=percentual, valor_fixo_aplicado_centavos=None, valor_repasse_centavos=valor,
        situacao=situacao, criado_em=criado,
    ))
    db.commit()


def test_listagem_filtros_paginacao_e_sem_dados_de_paciente(client, db, c):
    agora = agora_utc()
    c1 = consulta_com_pagamento(db, c, status="realizada")
    c2 = consulta_com_pagamento(db, c, status="realizada", inicio="2026-10-12 10:00", profissional="prof_b", unidade="sul")
    _inserir_repasse(db, c, consulta=c1, criado=agora, situacao="pendente", valor=7500)
    _inserir_repasse(db, c, consulta=c2, criado=agora, situacao="liquidado", valor=5000)
    r = client.get("/api/repasses", params=JANELA_OKT, headers=auth(c["admin"]))
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["total"] == 2 and len(corpo["itens"]) == 2
    assert "paciente" not in json.dumps(corpo) and "Maria" not in json.dumps(corpo)
    item = corpo["itens"][0]
    assert {"consulta_inicio", "tipo_consulta", "forma_pagamento", "valor_repasse_centavos",
            "profissional_nome", "unidade_nome"} <= set(item)
    # filtros
    por_prof = client.get("/api/repasses", params={**JANELA_OKT, "profissional_id": c["prof_b"].id},
                          headers=auth(c["admin"])).json()
    assert por_prof["total"] == 1 and por_prof["itens"][0]["profissional_id"] == c["prof_b"].id
    por_unidade = client.get("/api/repasses", params={**JANELA_OKT, "unidade_id": c["sul"].id},
                             headers=auth(c["admin"])).json()
    assert por_unidade["total"] == 1 and por_unidade["itens"][0]["unidade_id"] == c["sul"].id
    por_situacao = client.get("/api/repasses", params={**JANELA_OKT, "situacao": "liquidado"},
                              headers=auth(c["admin"])).json()
    assert por_situacao["total"] == 1 and por_situacao["itens"][0]["situacao"] == "liquidado"
    assert client.get("/api/repasses", params={**JANELA_OKT, "situacao": "outra"},
                      headers=auth(c["admin"])).status_code == 422
    assert client.get("/api/repasses", params={**JANELA_OKT, "profissional_id": 9999},
                      headers=auth(c["admin"])).status_code == 404
    # paginação
    paginado = client.get("/api/repasses", params={**JANELA_OKT, "por_pagina": 1, "pagina": 2},
                          headers=auth(c["admin"])).json()
    assert paginado["total"] == 2 and len(paginado["itens"]) == 1 and paginado["paginas"] == 2


def test_detalhe_traz_calculo_e_consulta(client, db, c):
    assert regra(client, c).status_code == 201
    consulta = consulta_com_pagamento(db, c, status="realizada")
    repasses_service.gerar_repasse_se_pago(db, consulta)
    db.commit()
    repasse = repasses_do(db, consulta.id)[0]
    r = client.get(f"/api/repasses/{repasse.id}", headers=auth(c["admin"]))
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["valor_recebido_centavos"] == 25000 and corpo["valor_repasse_centavos"] == 7500
    assert corpo["percentual_aplicado"] == 30 and corpo["regra_id"] == repasse.regra_id
    assert corpo["consulta_id"] == consulta.id and corpo["tipo_consulta"] == "Consulta"
    assert "paciente" not in json.dumps(corpo)
    assert client.get(f"/api/repasses/{repasse.id}", headers=auth(c["recepcao"])).status_code == 403


def test_resumo_por_profissional_com_debitos(client, db, c):
    agora = agora_utc()
    c1 = consulta_com_pagamento(db, c, status="realizada")
    c1b = consulta_com_pagamento(db, c, status="realizada", inicio="2026-10-12 11:00")
    c2 = consulta_com_pagamento(db, c, status="realizada", inicio="2026-10-12 10:00", profissional="prof_b", unidade="sul")
    _inserir_repasse(db, c, consulta=c1, criado=agora, situacao="pendente", valor=7500)
    _inserir_repasse(db, c, consulta=c1b, criado=agora, situacao="liquidado", valor=3000, percentual=10)
    _inserir_repasse(db, c, consulta=c2, criado=agora, situacao="pendente", valor=5000)
    # débito pendente do profissional A
    repasse_a = db.scalars(select(Repasse).where(Repasse.consulta_id == c1.id)).all()[0]
    db.add(AjusteRepasse(repasse_id=repasse_a.id, tipo="debito_estorno", valor_centavos=2000,
                         situacao="pendente", motivo="Estorno do pagamento", criado_em=agora))
    db.commit()
    r = client.get("/api/repasses/resumo", params=JANELA_OKT, headers=auth(c["admin"]))
    assert r.status_code == 200
    corpo = {item["profissional_id"]: item for item in r.json()}
    a = corpo[c["prof_a"].id]
    b = corpo[c["prof_b"].id]
    assert a["pendente_centavos"] == 7500 and a["liquidado_centavos"] == 3000 and a["cancelado_centavos"] == 0
    assert a["quantidade"] == 2 and a["debitos_pendentes_centavos"] == 2000
    assert b["pendente_centavos"] == 5000 and b["quantidade"] == 1 and b["debitos_pendentes_centavos"] == 0
    assert "paciente" not in json.dumps(r.json())


# ---------- extrato do profissional: isolamento ----------

def test_extrato_mostra_apenas_os_proprios_repasses(client, db, c):
    agora = agora_utc()
    c1 = consulta_com_pagamento(db, c, status="realizada")
    c2 = consulta_com_pagamento(db, c, status="realizada", inicio="2026-10-12 10:00", profissional="prof_b", unidade="sul")
    _inserir_repasse(db, c, consulta=c1, criado=agora, situacao="pendente", valor=7500)
    _inserir_repasse(db, c, consulta=c2, criado=agora, situacao="liquidado", valor=5000)
    repasse_b = db.scalars(select(Repasse).where(Repasse.consulta_id == c2.id)).one()
    r = client.get("/api/repasses/minhas", params=JANELA_OKT, headers=auth(c["prof_usuario"]))
    assert r.status_code == 200
    itens = r.json()
    assert len(itens) == 1 and itens[0]["profissional_id"] == c["prof_a"].id
    # repasse de outro profissional é inacessível no detalhe
    assert client.get(f"/api/repasses/minhas/{repasse_b.id}", headers=auth(c["prof_usuario"])).status_code == 404
    # resumo: somente os próprios valores
    resumo = client.get("/api/repasses/minhas/resumo", headers=auth(c["prof_usuario"])).json()
    assert resumo["pendente_centavos"] == 7500 and resumo["liquidado_centavos"] == 0
    assert resumo["quantidade"] == 1
    # recepção e paciente não acessam o extrato
    for usuario in (c["recepcao"], c["paciente"]):
        assert client.get("/api/repasses/minhas", params=JANELA_OKT, headers=auth(usuario)).status_code == 403
        assert client.get("/api/repasses/minhas/resumo", headers=auth(usuario)).status_code == 403
    assert client.get("/api/repasses/minhas", params=JANELA_OKT).status_code == 401


# ---------- auditoria na mesma transação ----------

def test_falha_na_operacao_nao_deixa_auditoria(client, db, c):
    assert regra(client, c).status_code == 201
    consulta = consulta_com_pagamento(db, c)  # em_atendimento
    # finalização com anotação vazia falha: nem repasse nem auditoria de geração
    assert finalizar(client, c, consulta.id, anotacao="   ").status_code == 422
    assert repasses_do(db, consulta.id) == []
    assert auditoria(db, "repasse.gerar") == []
    # depois, finalização válida gera tudo na mesma transação
    assert finalizar(client, c, consulta.id).status_code == 200
    assert len(repasses_do(db, consulta.id)) == 1
    assert len(auditoria(db, "repasse.gerar")) == 1
