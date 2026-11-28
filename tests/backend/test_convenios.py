"""Convênios e pagamentos (SPEC/2026-11-28-convenios-e-pagamento-mvp.md)."""
from datetime import date

import pytest

from app.atendimento.models import recepcao_unidade
from app.convenios.models import Carteirinha, Convenio, PlanoConvenio
from app.core.tempo import Relogio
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

SEGUNDA_08 = "2026-10-12 08:00"
SEGUNDA_09 = "2026-10-12 09:00"


@pytest.fixture
def base(db):
    """Unidade, especialidade (30 min, R$ 250), profissional com grade na segunda-feira."""
    unidade = criar_unidade(db)
    especialidade = criar_especialidade(db, tipos=(("Consulta", 30, 25000),))
    profissional = criar_profissional(db, especialidades=[especialidade], unidades=[unidade])
    criar_faixa(db, profissional, unidade, dia_semana=0, inicio="08:00", fim="12:00")
    return unidade, especialidade, profissional


def _convenio(db, nome="Unimed", ans="012345", ativo=True, unidades=(), profissionais=()):
    from app.core.texto import normalizar

    convenio = Convenio(nome=nome, nome_busca=normalizar(nome), codigo_ans=ans, ativo=ativo,
                        unidades=list(unidades), profissionais=list(profissionais))
    db.add(convenio)
    db.commit()
    return convenio


def _plano(db, convenio, nome="Essencial"):
    from app.core.texto import normalizar

    plano = PlanoConvenio(convenio_id=convenio.id, nome=nome, nome_busca=normalizar(nome))
    db.add(plano)
    db.commit()
    return plano


def _carteirinha(db, paciente, convenio, plano, numero="1234567890", validade="2026-12-31", ativa=True):
    carteirinha = Carteirinha(paciente_id=paciente.id, convenio_id=convenio.id, plano_id=plano.id,
                              numero=numero, validade=date.fromisoformat(validade), ativa=ativa)
    db.add(carteirinha)
    db.commit()
    return carteirinha


def _vincular(db, usuario, unidade):
    db.execute(recepcao_unidade.insert().values(usuario_id=usuario.id, unidade_id=unidade.id))
    db.commit()


def _marcar(client, usuario, dados):
    return client.post("/api/consultas", json=dados, headers=auth(usuario))


def _dados_marcar(profissional, unidade, tipo, forma="particular", detalhe=None, cartao_final=None, carteirinha=None,
                  inicio=SEGUNDA_08):
    return {
        "profissional_id": profissional.id, "unidade_id": unidade.id, "tipo_consulta_id": tipo.id,
        "inicio": inicio.isoformat() if hasattr(inicio, "isoformat") else local(inicio).isoformat(),
        "forma_pagamento": forma, "detalhe_pagamento": detalhe, "cartao_final": cartao_final,
        "carteirinha_id": carteirinha.id if carteirinha else None,
    }


# ---------- CRUD de convênios e planos (AC1, AC2) ----------

def test_admin_cria_convênio_e_outros_perfis_nao(client, db):
    admin = criar_usuario(db, perfil="admin")
    recepcao = criar_usuario(db, perfil="recepcao")
    paciente = criar_usuario(db, perfil="paciente")
    resposta = client.post("/api/convenios", json={"nome": "Unimed", "codigo_ans": "012345"}, headers=auth(admin))
    assert resposta.status_code == 201
    assert resposta.json()["codigo_ans"] == "012345"
    for usuario in (recepcao, paciente):
        assert client.post("/api/convenios", json={"nome": "X", "codigo_ans": "111111"},
                           headers=auth(usuario)).status_code == 403
    assert client.patch("/api/convenios/1", json={"ativo": False}, headers=auth(admin)).status_code == 200


def test_convênio_valida_ans_nome_e_duplicidade(client, db):
    admin = criar_usuario(db, perfil="admin")
    criar = client.post("/api/convenios", json={"nome": "Unimed", "codigo_ans": "012345"}, headers=auth(admin))
    assert criar.status_code == 201
    assert client.post("/api/convenios", json={"nome": "Unimed", "codigo_ans": "012345"},
                       headers=auth(admin)).status_code == 409
    assert client.post("/api/convenios", json={"nome": "Unimed 2", "codigo_ans": "012345"},
                       headers=auth(admin)).status_code == 409
    assert client.post("/api/convenios", json={"nome": "Unimed 2", "codigo_ans": "12345"},
                       headers=auth(admin)).status_code == 422
    assert client.post("/api/convenios", json={"nome": "Unimed 2", "codigo_ans": "abcdef"},
                       headers=auth(admin)).status_code == 422


def test_planos_e_associações_do_convênio(client, db, base):
    unidade, _, profissional = base
    admin = criar_usuario(db, perfil="admin")
    convenio = _convenio(db)
    resposta = client.post(f"/api/convenios/{convenio.id}/planos", json={"nome": "Essencial"}, headers=auth(admin))
    assert resposta.status_code == 201
    assert client.post(f"/api/convenios/{convenio.id}/planos", json={"nome": "essencial"},
                       headers=auth(admin)).status_code == 409
    assert client.post("/api/convenios/999/planos", json={"nome": "X"}, headers=auth(admin)).status_code == 404
    resposta = client.post(f"/api/convenios/{convenio.id}/unidades", json={"unidade_id": unidade.id},
                           headers=auth(admin))
    assert resposta.status_code == 200
    assert [u["id"] for u in resposta.json()["unidades"]] == [unidade.id]
    resposta = client.post(f"/api/convenios/{convenio.id}/profissionais",
                           json={"profissional_id": profissional.id}, headers=auth(admin))
    assert [p["id"] for p in resposta.json()["profissionais"]] == [profissional.id]
    detalhe = client.get(f"/api/convenios/{convenio.id}", headers=auth(admin)).json()
    assert [p["nome"] for p in detalhe["planos"]] == ["Essencial"]
    assert client.delete(f"/api/convenios/{convenio.id}/unidades/{unidade.id}",
                         headers=auth(admin)).status_code == 204
    detalhe = client.get(f"/api/convenios/{convenio.id}", headers=auth(admin)).json()
    assert detalhe["unidades"] == []


def test_listagem_de_convênios_para_qualquer_autenticado(client, db):
    _convenio(db)
    paciente = criar_usuario(db, perfil="paciente")
    resposta = client.get("/api/convenios", headers=auth(paciente))
    assert resposta.status_code == 200
    assert resposta.json()["total"] == 1


# ---------- carteirinhas (AC3) ----------

def test_paciente_gerencia_as_próprias_carteirinhas(client, db):
    paciente = criar_usuario(db, email="p1@teste.com")
    outro = criar_usuario(db, email="p2@teste.com")
    convenio = _convenio(db)
    plano = _plano(db, convenio)
    dados = {"convenio_id": convenio.id, "plano_id": plano.id, "numero": "10000000001", "validade": "2026-12-31"}
    resposta = client.post("/api/carteirinhas", json=dados, headers=auth(paciente))
    assert resposta.status_code == 201
    carteirinha_id = resposta.json()["id"]
    assert client.post("/api/carteirinhas", json=dados, headers=auth(paciente)).status_code == 409
    assert client.get("/api/carteirinhas", headers=auth(outro)).json() == []
    assert client.patch(f"/api/carteirinhas/{carteirinha_id}", json={"ativa": False},
                        headers=auth(paciente)).status_code == 200
    assert client.patch(f"/api/carteirinhas/{carteirinha_id}", json={"numero": "9"},
                        headers=auth(outro)).status_code == 404


def test_carteirinha_exige_plano_do_convênio_e_recepção_lista_ativas(client, db, base):
    paciente = criar_usuario(db)
    recepcao = criar_usuario(db, perfil="recepcao")
    convenio_a = _convenio(db, nome="Unimed", ans="012345")
    convenio_b = _convenio(db, nome="Hapvida", ans="654321")
    plano_a = _plano(db, convenio_a)
    dados = {"convenio_id": convenio_a.id, "plano_id": plano_a.id, "numero": "1", "validade": "2026-12-31"}
    client.post("/api/carteirinhas", json=dados, headers=auth(paciente))
    dados["plano_id"] = convenio_b.id
    assert client.post("/api/carteirinhas", json=dados, headers=auth(paciente)).status_code == 404
    resposta = client.get(f"/api/pacientes/{paciente.id}/carteirinhas", headers=auth(recepcao))
    assert resposta.status_code == 200
    assert len(resposta.json()) == 1
    assert client.get(f"/api/pacientes/{paciente.id}/carteirinhas",
                      headers=auth(paciente)).status_code == 403


# ---------- agendamento particular e pagamento (AC5) ----------

def test_particular_cartão_aprovado_e_recusado(client, db, base):
    Relogio.atual = local("2026-10-10 08:00")
    unidade, especialidade, profissional = base
    paciente = criar_usuario(db)
    resposta = _marcar(client, paciente, _dados_marcar(profissional, unidade, especialidade.tipos[0],
                                                       detalhe="cartao", cartao_final="1234"))
    assert resposta.status_code == 201, resposta.text
    corpo = resposta.json()
    assert corpo["preco_centavos"] == 25000
    assert corpo["pagamento"] == {"id": 1, "forma": "cartao", "status": "pago",
                                  "valor_centavos": 25000, "codigo_pix": None}
    for cartao in ("0000", None, "12", "abcd"):
        resposta = _marcar(client, paciente, _dados_marcar(profissional, unidade, especialidade.tipos[0],
                                                           detalhe="cartao", cartao_final=cartao,
                                                           inicio=SEGUNDA_09))
        assert resposta.status_code == 422, cartao


def test_particular_pix_e_dinheiro_pendentes_e_padrão(client, db, base):
    Relogio.atual = local("2026-10-10 08:00")
    unidade, especialidade, profissional = base
    paciente = criar_usuario(db)
    resposta = _marcar(client, paciente, _dados_marcar(profissional, unidade, especialidade.tipos[0], detalhe="pix"))
    assert resposta.status_code == 201
    assert resposta.json()["pagamento"]["status"] == "pendente"
    assert resposta.json()["pagamento"]["codigo_pix"]
    resposta = _marcar(client, paciente, _dados_marcar(profissional, unidade, especialidade.tipos[0],
                                                       detalhe="dinheiro", inicio=SEGUNDA_09))
    assert resposta.json()["pagamento"]["status"] == "pendente"
    resposta = _marcar(client, paciente, _dados_marcar(profissional, unidade, especialidade.tipos[0],
                                                       inicio="2026-10-12 10:00"))
    assert resposta.status_code == 201
    assert resposta.json()["pagamento"]["forma"] == "dinheiro"


# ---------- agendamento por convênio (AC4) ----------

def test_convênio_marca_com_carteirinha_válida(client, db, base):
    Relogio.atual = local("2026-10-10 08:00")
    unidade, especialidade, profissional = base
    paciente = criar_usuario(db)
    convenio = _convenio(db, unidades=[unidade], profissionais=[profissional])
    plano = _plano(db, convenio)
    carteirinha = _carteirinha(db, paciente, convenio, plano, validade="2026-10-15")
    resposta = _marcar(client, paciente, _dados_marcar(profissional, unidade, especialidade.tipos[0],
                                                       forma="convenio", carteirinha=carteirinha))
    assert resposta.status_code == 201, resposta.text
    corpo = resposta.json()
    assert corpo["forma_pagamento"] == "convenio"
    assert corpo["preco_centavos"] == 0
    assert corpo["pagamento"] is None
    assert corpo["carteirinha"]["convenio"]["nome"] == "Unimed"


def test_convênio_recusa_cada_incompatibilidade_com_422(client, db, base):
    Relogio.atual = local("2026-10-10 08:00")
    unidade, especialidade, profissional = base
    paciente = criar_usuario(db)
    outro = criar_usuario(db, email="outro@teste.com")
    convenio = _convenio(db, unidades=[unidade], profissionais=[profissional])
    plano = _plano(db, convenio)
    carteirinha = _carteirinha(db, paciente, convenio, plano, validade="2026-10-15")
    dados = _dados_marcar(profissional, unidade, especialidade.tipos[0], forma="convenio",
                          carteirinha=carteirinha)
    # sem carteirinha
    assert _marcar(client, paciente, _dados_marcar(profissional, unidade, especialidade.tipos[0],
                                                   forma="convenio")).status_code == 422
    # carteirinha de outro paciente
    assert _marcar(client, outro, dados).status_code == 422
    # vencida na data da consulta (validade < 12/10)
    vencida = _carteirinha(db, paciente, convenio, plano, numero="999", validade="2026-10-11")
    resposta = _marcar(client, paciente, _dados_marcar(profissional, unidade, especialidade.tipos[0],
                                                       forma="convenio", carteirinha=vencida))
    assert resposta.status_code == 422
    assert "vencida" in resposta.json()["detail"]
    # convênio desativado
    convenio.ativo = False
    db.commit()
    assert _marcar(client, paciente, dados).status_code == 422
    convenio.ativo = True
    db.commit()
    # plano desativado
    plano.ativo = False
    db.commit()
    assert _marcar(client, paciente, dados).status_code == 422
    plano.ativo = True
    db.commit()
    # profissional não aceita
    convenio.profissionais = []
    db.commit()
    assert _marcar(client, paciente, dados).status_code == 422
    convenio.profissionais = [profissional]
    db.commit()
    # unidade não aceita
    convenio.unidades = []
    db.commit()
    assert _marcar(client, paciente, dados).status_code == 422


# ---------- estorno e remarcação (AC6) ----------

def test_cancelamento_estorna_pagamento(client, db, base):
    Relogio.atual = local("2026-10-10 08:00")
    unidade, especialidade, profissional = base
    paciente = criar_usuario(db)
    resposta = _marcar(client, paciente, _dados_marcar(profissional, unidade, especialidade.tipos[0],
                                                       detalhe="cartao", cartao_final="1234"))
    consulta_id = resposta.json()["id"]
    Relogio.atual = local("2026-10-10 20:00")  # mais de 24 h antes da consulta
    resposta = client.post(f"/api/consultas/{consulta_id}/cancelar", headers=auth(paciente))
    assert resposta.status_code == 200
    assert resposta.json()["pagamento"]["status"] == "estornado"


def test_cancelamento_pela_clínica_sempre_estorna(client, db, base):
    Relogio.atual = local("2026-10-10 08:00")
    unidade, especialidade, profissional = base
    paciente = criar_usuario(db)
    recepcao = criar_usuario(db, perfil="recepcao")
    resposta = _marcar(client, paciente, _dados_marcar(profissional, unidade, especialidade.tipos[0],
                                                       detalhe="pix"))
    consulta_id = resposta.json()["id"]
    resposta = client.post(f"/api/consultas/{consulta_id}/cancelar", headers=auth(recepcao))
    assert resposta.status_code == 200
    assert resposta.json()["pagamento"]["status"] == "estornado"


def test_remarcação_estorna_original_e_herda_forma(client, db, base):
    Relogio.atual = local("2026-10-10 08:00")
    unidade, especialidade, profissional = base
    paciente = criar_usuario(db)
    resposta = _marcar(client, paciente, _dados_marcar(profissional, unidade, especialidade.tipos[0],
                                                       detalhe="pix"))
    original = resposta.json()
    Relogio.atual = local("2026-10-10 20:00")
    resposta = client.post(f"/api/consultas/{original['id']}/remarcar",
                           json={"inicio": local(SEGUNDA_09).isoformat()}, headers=auth(paciente))
    assert resposta.status_code == 201, resposta.text
    nova = resposta.json()
    assert nova["pagamento"]["forma"] == "pix"
    assert nova["pagamento"]["status"] == "pendente"
    assert nova["pagamento"]["codigo_pix"] != original["pagamento"]["codigo_pix"]
    original_atual = client.get(f"/api/consultas/{original['id']}", headers=auth(paciente)).json()
    assert original_atual["status"] == "cancelada_paciente"
    assert original_atual["pagamento"]["status"] == "estornado"


def test_remarcação_de_cartão_reaprova_na_hora(client, db, base):
    Relogio.atual = local("2026-10-10 08:00")
    unidade, especialidade, profissional = base
    paciente = criar_usuario(db)
    resposta = _marcar(client, paciente, _dados_marcar(profissional, unidade, especialidade.tipos[0],
                                                       detalhe="cartao", cartao_final="1234"))
    original = resposta.json()
    Relogio.atual = local("2026-10-10 20:00")
    resposta = client.post(f"/api/consultas/{original['id']}/remarcar",
                           json={"inicio": local(SEGUNDA_09).isoformat()}, headers=auth(paciente))
    assert resposta.status_code == 201
    assert resposta.json()["pagamento"]["forma"] == "cartao"
    assert resposta.json()["pagamento"]["status"] == "pago"


# ---------- caixa do dia (AC7) ----------

def test_caixa_do_dia_totais_pendentes_e_confirmação(client, db, base):
    Relogio.atual = local("2026-10-10 08:00")
    unidade, especialidade, profissional = base
    paciente = criar_usuario(db)
    recepcao = criar_usuario(db, perfil="recepcao")
    _vincular(db, recepcao, unidade)
    resposta = _marcar(client, paciente, _dados_marcar(profissional, unidade, especialidade.tipos[0],
                                                       detalhe="pix"))
    pagamento_id = resposta.json()["pagamento"]["id"]
    Relogio.atual = local("2026-10-12 09:00")  # dia da consulta
    resposta = client.get(f"/api/pagamentos/caixa?unidade_id={unidade.id}&data=2026-10-12",
                          headers=auth(recepcao))
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["totais"] == {"cartao": 0, "pix": 0, "dinheiro": 0}
    assert len(corpo["pendentes"]) == 1
    assert corpo["pendentes"][0]["pagamento_id"] == pagamento_id
    assert corpo["pendentes"][0]["paciente"] == paciente.nome
    resposta = client.post(f"/api/pagamentos/{pagamento_id}/confirmar", headers=auth(recepcao))
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "pago"
    assert client.post(f"/api/pagamentos/{pagamento_id}/confirmar", headers=auth(recepcao)).status_code == 422
    resposta = client.get(f"/api/pagamentos/caixa?unidade_id={unidade.id}&data=2026-10-12",
                          headers=auth(recepcao))
    corpo = resposta.json()
    assert corpo["totais"]["pix"] == 25000
    assert corpo["pendentes"] == []


def test_caixa_respeita_vínculo_da_recepção(client, db, base):
    Relogio.atual = local("2026-10-10 08:00")
    unidade, especialidade, profissional = base
    outra_unidade = criar_unidade(db, nome="Unidade B")
    criar_faixa(db, profissional, outra_unidade, dia_semana=0, inicio="08:00", fim="12:00")
    profissional.unidades.append(outra_unidade)
    db.commit()
    paciente = criar_usuario(db)
    recepcao = criar_usuario(db, perfil="recepcao")
    _vincular(db, recepcao, unidade)
    resposta = _marcar(client, paciente, _dados_marcar(profissional, outra_unidade, especialidade.tipos[0],
                                                       detalhe="pix"))
    pagamento_id = resposta.json()["pagamento"]["id"]
    assert client.get(f"/api/pagamentos/caixa?unidade_id={outra_unidade.id}&data=2026-10-12",
                      headers=auth(recepcao)).status_code == 403
    assert client.post(f"/api/pagamentos/{pagamento_id}/confirmar", headers=auth(recepcao)).status_code == 403
    admin = criar_usuario(db, perfil="admin")
    assert client.post(f"/api/pagamentos/{pagamento_id}/confirmar", headers=auth(admin)).status_code == 200
