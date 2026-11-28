"""Trilha de auditoria (SPEC/2026-11-28-trilha-de-auditoria.md)."""
import json
from datetime import date, timedelta

import pytest

from app.agendamento.models import Consulta
from app.atendimento.models import recepcao_unidade
from app.auditoria.models import RegistroAuditoria
from app.convenios.models import Convenio, Pagamento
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
            "admin": criar_usuario(db, "admin", nome="Ana Admin"),
            "recepcao": criar_usuario(db, "recepcao", nome="Rosa Recepção"),
            "paciente": criar_usuario(db, nome="Maria Paciente")}


def pedido(c, inicio, **extra):
    return {"profissional_id": c["prof"].id, "unidade_id": c["centro"].id, "tipo_consulta_id": c["tipo"].id,
            "inicio": local(inicio).isoformat(), **extra}


def marcar(client, c, inicio, usuario=None, **extra):
    return client.post("/api/consultas", json=pedido(c, inicio, **extra), headers=auth(usuario or c["paciente"]))


def listar(client, usuario, **params):
    hoje = date.today()
    qs = {"data_inicio": (hoje - timedelta(days=1)).isoformat(),
          "data_fim": (hoje + timedelta(days=1)).isoformat(), **params}
    return client.get("/api/auditoria", params=qs, headers=auth(usuario))


def vincular_recepcao(db, usuario, unidade):
    db.execute(recepcao_unidade.insert().values(usuario_id=usuario.id, unidade_id=unidade.id))
    db.commit()


def registros(db):
    return db.query(RegistroAuditoria).order_by(RegistroAuditoria.id).all()


# ---------- convênios e planos ----------

def test_criar_convenio_gera_registro_com_responsavel(client, db, c):
    r = client.post("/api/convenios", json={"nome": "Unimed", "codigo_ans": "012345"},
                    headers=auth(c["admin"]))
    assert r.status_code == 201, r.text
    corpo = listar(client, c["admin"]).json()
    assert corpo["total"] == 1
    item = corpo["itens"][0]
    assert (item["acao"], item["entidade"], item["entidade_id"]) == ("convenio.criar", "convenio", r.json()["id"])
    assert item["usuario_id"] == c["admin"].id and item["usuario_nome"] == "Ana Admin"
    assert item["perfil"] == "admin" and item["unidade_id"] is None and item["unidade_nome"] is None
    assert item["detalhes"] == {"nome": "Unimed", "codigo_ans": "012345"}


def test_editar_e_desativar_convenio_registram_acoes_distintas(client, db, c):
    client.post("/api/convenios", json={"nome": "Unimed", "codigo_ans": "012345"}, headers=auth(c["admin"]))
    convenio = db.query(Convenio).one()
    r = client.patch(f"/api/convenios/{convenio.id}", json={"nome": "Unimed Nacional"},
                     headers=auth(c["admin"]))
    assert r.status_code == 200
    r = client.patch(f"/api/convenios/{convenio.id}", json={"ativo": False}, headers=auth(c["admin"]))
    assert r.status_code == 200
    acoes = [reg.acao for reg in registros(db)]
    assert acoes == ["convenio.criar", "convenio.editar", "convenio.desativar"]
    assert registros(db)[1].detalhes["alterados"] == ["nome"] and registros(db)[1].detalhes["nome"] == "Unimed Nacional"
    assert registros(db)[2].detalhes["nome"] == "Unimed Nacional"


def test_plano_criar_e_editar_registram(client, db, c):
    client.post("/api/convenios", json={"nome": "Unimed", "codigo_ans": "012345"}, headers=auth(c["admin"]))
    r = client.post("/api/convenios/1/planos", json={"nome": "Essencial"}, headers=auth(c["admin"]))
    assert r.status_code == 201, r.text
    client.patch(f"/api/planos/{r.json()['id']}", json={"nome": "Essencial Plus"}, headers=auth(c["admin"]))
    planos = [reg for reg in registros(db) if reg.entidade == "plano"]
    assert [reg.acao for reg in planos] == ["plano.criar", "plano.editar"]
    assert planos[0].detalhes == {"convenio_id": 1, "convenio_nome": "Unimed", "nome": "Essencial"}
    assert planos[1].entidade_id == r.json()["id"] and planos[1].detalhes["alterados"] == ["nome"]


def test_associacoes_e_desassociacoes_registram_com_unidade_quando_aplicavel(client, db, c):
    client.post("/api/convenios", json={"nome": "Unimed", "codigo_ans": "012345"}, headers=auth(c["admin"]))
    r = client.post("/api/convenios/1/unidades", json={"unidade_id": c["centro"].id}, headers=auth(c["admin"]))
    assert r.status_code == 200
    client.delete(f"/api/convenios/1/unidades/{c['centro'].id}", headers=auth(c["admin"]))
    client.post("/api/convenios/1/profissionais", json={"profissional_id": c["prof"].id}, headers=auth(c["admin"]))
    client.delete(f"/api/convenios/1/profissionais/{c['prof'].id}", headers=auth(c["admin"]))
    acoes = [reg.acao for reg in registros(db)]
    assert acoes == ["convenio.criar", "convenio.associar_unidade", "convenio.desassociar_unidade",
                     "convenio.associar_profissional", "convenio.desassociar_profissional"]
    assert registros(db)[1].unidade_id == c["centro"].id  # associação com unidade leva a unidade
    assert registros(db)[3].unidade_id is None  # associação com profissional não tem unidade
    assert registros(db)[1].detalhes["unidade_nome"] == "Unidade Centro"
    assert registros(db)[3].detalhes["profissional_nome"] == "Dr. João Souza"


# ---------- pagamentos ----------

def test_confirmar_pagamento_registra_responsavel_e_unidade(client, db, c):
    marcar(client, c, f"{SEG} 09:00", detalhe_pagamento="pix")
    pagamento = db.query(Pagamento).one()
    assert pagamento.status == "pendente"
    vincular_recepcao(db, c["recepcao"], c["centro"])
    r = client.post(f"/api/pagamentos/{pagamento.id}/confirmar", headers=auth(c["recepcao"]))
    assert r.status_code == 200, r.text
    registro = registros(db)[0]
    assert (registro.acao, registro.entidade, registro.entidade_id) == ("pagamento.confirmar", "pagamento", pagamento.id)
    assert registro.usuario_id == c["recepcao"].id and registro.perfil == "recepcao"
    assert registro.unidade_id == c["centro"].id
    assert registro.detalhes == {"consulta_id": pagamento.consulta_id, "forma": "pix", "valor_centavos": 25000}


# ---------- consultas ----------

def test_check_in_registra_responsavel(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00")
    consulta_id = r.json()["id"]
    Relogio.atual = local(f"{SEG} 08:30")
    assert client.post(f"/api/consultas/{consulta_id}/check-in", headers=auth(c["paciente"])).status_code == 200
    registro = registros(db)[0]
    assert (registro.acao, registro.entidade, registro.entidade_id) == ("consulta.check_in", "consulta", consulta_id)
    assert registro.usuario_id == c["paciente"].id and registro.perfil == "paciente"
    assert registro.unidade_id == c["centro"].id
    assert registro.detalhes["paciente_id"] == c["paciente"].id


def test_finalizar_registra_sem_conteudo_clinico(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00")
    consulta_id = r.json()["id"]
    Relogio.atual = local(f"{SEG} 08:30")
    client.post(f"/api/consultas/{consulta_id}/check-in", headers=auth(c["paciente"]))
    client.post(f"/api/consultas/{consulta_id}/chamar", headers=auth(c["prof_usuario"]))
    r = client.post(f"/api/consultas/{consulta_id}/finalizar", json={"anotacao": "Paciente relatou dor de cabeça."},
                    headers=auth(c["prof_usuario"]))
    assert r.status_code == 200, r.text
    registro = [reg for reg in registros(db) if reg.acao == "consulta.finalizar"][0]
    assert registro.usuario_id == c["prof_usuario"].id and registro.perfil == "profissional"
    assert "anotacao" not in registro.detalhes
    bruto = listar(client, c["admin"]).json()
    assert "dor de cabeça" not in json.dumps(bruto, ensure_ascii=False)


def test_faltou_registra_responsavel(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00")
    consulta_id = r.json()["id"]
    Relogio.atual = local(f"{SEG} 09:31")
    assert client.post(f"/api/consultas/{consulta_id}/faltou", headers=auth(c["recepcao"])).status_code == 200
    registro = registros(db)[0]
    assert registro.acao == "consulta.faltou" and registro.usuario_id == c["recepcao"].id


def test_cancelamento_pelo_paciente_registra(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00")
    consulta_id = r.json()["id"]
    assert client.post(f"/api/consultas/{consulta_id}/cancelar", headers=auth(c["paciente"])).status_code == 200
    registro = [reg for reg in registros(db) if reg.acao == "consulta.cancelar"][0]
    assert registro.usuario_id == c["paciente"].id
    assert registro.detalhes["novo_status"] == "cancelada_paciente"


def test_cancelamento_estorna_pagamento_com_responsavel_sistema(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00", detalhe_pagamento="cartao", cartao_final="1234")
    consulta_id = r.json()["id"]
    pagamento = db.query(Pagamento).one()
    assert pagamento.status == "pago"
    assert client.post(f"/api/consultas/{consulta_id}/cancelar", headers=auth(c["recepcao"])).status_code == 200
    estorno = [reg for reg in registros(db) if reg.acao == "pagamento.estornar"]
    assert len(estorno) == 1
    registro = estorno[0]
    assert registro.usuario_id is None and registro.perfil == "sistema"
    assert registro.unidade_id == c["centro"].id and registro.entidade_id == pagamento.id
    assert registro.detalhes == {"consulta_id": consulta_id, "forma": "cartao", "valor_centavos": 25000,
                                 "motivo": "cancelamento"}
    corpo = listar(client, c["admin"]).json()
    assert corpo["total"] == 2  # cancelamento (recepção) + estorno (sistema)
    assert [i["perfil"] for i in corpo["itens"]] == ["recepcao", "sistema"]  # mais recente primeiro


def test_remarcar_registra_remarcacao_e_estorno(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00", detalhe_pagamento="cartao", cartao_final="1234")
    consulta_id = r.json()["id"]
    r = client.post(f"/api/consultas/{consulta_id}/remarcar", json={
        "inicio": local(f"{SEG} 10:00").isoformat(), "unidade_id": c["centro"].id,
    }, headers=auth(c["paciente"]))
    assert r.status_code == 201, r.text
    nova_id = r.json()["id"]
    acoes = {reg.acao: reg for reg in registros(db)}
    assert set(acoes) == {"consulta.remarcar", "pagamento.estornar"}
    assert acoes["consulta.remarcar"].entidade_id == consulta_id
    assert acoes["consulta.remarcar"].detalhes["nova_consulta_id"] == nova_id
    assert acoes["pagamento.estornar"].detalhes["motivo"] == "remarcacao"
    assert acoes["pagamento.estornar"].perfil == "sistema"


# ---------- transação e rollback ----------

def test_remarcacao_que_falha_nao_deixa_registros(client, db, c):
    marcar(client, c, f"{SEG} 09:00", detalhe_pagamento="cartao", cartao_final="1234")
    outro = criar_usuario(db, nome="Outro Paciente")
    marcar(client, c, f"{SEG} 10:00", usuario=outro)  # ocupa o horário-alvo
    consulta = db.query(Consulta).filter(Consulta.status == "marcada").order_by(Consulta.inicio).first()
    r = client.post(f"/api/consultas/{consulta.id}/remarcar", json={
        "inicio": local(f"{SEG} 10:00").isoformat(), "unidade_id": c["centro"].id,
    }, headers=auth(c["paciente"]))
    assert r.status_code == 409, r.text
    assert registros(db) == []


def test_cancelamento_invalido_nao_deixa_registro(client, db, c):
    consulta = criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"],
                              local(f"{SEG} 09:00"), status="faltou")
    r = client.post(f"/api/consultas/{consulta.id}/cancelar", headers=auth(c["recepcao"]))
    assert r.status_code == 422, r.text
    assert registros(db) == []


# ---------- permissões e isolamento por unidade ----------

def test_sem_autenticacao_devolve_401_e_perfis_sem_acesso_403(client, db, c):
    hoje = date.today().isoformat()
    qs = f"/api/auditoria?data_inicio={hoje}&data_fim={hoje}"
    assert client.get(qs).status_code == 401
    assert client.get(qs, headers=auth(c["paciente"])).status_code == 403
    assert client.get(qs, headers=auth(c["prof_usuario"])).status_code == 403
    assert client.get(qs, headers=auth(c["admin"])).status_code == 200
    assert client.get("/api/auditoria/usuarios", headers=auth(c["paciente"])).status_code == 403


def test_recepcao_ve_apenas_unidades_vinculadas_e_nao_vinculada_devolve_403(client, db, c):
    sul = criar_unidade(db, nome="Unidade Sul")
    vincular_recepcao(db, c["recepcao"], c["centro"])
    # consultas nas duas unidades (marcadas antes do "agora" dos check-ins)
    r = marcar(client, c, f"{SEG} 09:00")
    outro_paciente = criar_usuario(db, nome="Outro Paciente")
    prof2 = criar_profissional(db, "Dra. Sul", especialidades=[c["tipo"].especialidade], unidades=[sul])
    criar_faixa(db, prof2, sul, 0)
    r2 = client.post("/api/consultas", json={
        "profissional_id": prof2.id, "unidade_id": sul.id, "tipo_consulta_id": c["tipo"].id,
        "inicio": local(f"{SEG} 10:00").isoformat(), "paciente_id": outro_paciente.id,
    }, headers=auth(c["recepcao"]))
    assert r2.status_code == 201, r2.text
    # check-in na unidade vinculada (recepção) e na outra unidade (admin)
    Relogio.atual = local(f"{SEG} 08:30")
    client.post(f"/api/consultas/{r.json()['id']}/check-in", headers=auth(c["recepcao"]))
    Relogio.atual = local(f"{SEG} 09:00")  # dentro da janela de 1 h do check-in das 10:00
    client.post(f"/api/consultas/{r2.json()['id']}/check-in", headers=auth(c["admin"]))
    # admin vê tudo; recepção vê só a unidade vinculada
    assert listar(client, c["admin"]).json()["total"] == 2
    corpo = listar(client, c["recepcao"]).json()
    assert corpo["total"] == 1 and corpo["itens"][0]["unidade_id"] == c["centro"].id
    # filtrar unidade não vinculada é rejeitado (o cliente não autoriza)
    assert listar(client, c["recepcao"], unidade_id=sul.id).status_code == 403
    # admin pode filtrar qualquer unidade
    assert listar(client, c["admin"], unidade_id=sul.id).json()["total"] == 1


def test_registro_sobrevive_a_remocao_do_usuario_com_perfil_preservado(client, db, c):
    client.post("/api/convenios", json={"nome": "Unimed", "codigo_ans": "012345"}, headers=auth(c["admin"]))
    outro_admin = criar_usuario(db, "admin", nome="Outro Admin")
    db.delete(c["admin"])
    db.commit()
    item = listar(client, outro_admin).json()["itens"][0]
    assert item["usuario_id"] is None and item["usuario_nome"] is None and item["perfil"] == "admin"


# ---------- consulta: filtros, paginação, imutabilidade ----------

def test_consulta_ordena_do_mais_recente_e_pagina(client, db, c):
    for ans in ("111111", "222222", "333333"):
        client.post("/api/convenios", json={"nome": f"Conv {ans}", "codigo_ans": ans}, headers=auth(c["admin"]))
    corpo = listar(client, c["admin"], por_pagina=1).json()
    assert (corpo["total"], corpo["paginas"]) == (3, 3)
    assert corpo["itens"][0]["detalhes"]["codigo_ans"] == "333333"  # mais recente primeiro
    pagina2 = listar(client, c["admin"], por_pagina=1, pagina=2).json()
    assert pagina2["itens"][0]["detalhes"]["codigo_ans"] == "222222"


def test_filtros_de_consulta(client, db, c):
    admin2 = criar_usuario(db, "admin", nome="Beta Admin")
    client.post("/api/convenios", json={"nome": "Unimed", "codigo_ans": "012345"}, headers=auth(c["admin"]))
    marcar(client, c, f"{SEG} 09:00")
    Relogio.atual = local(f"{SEG} 08:30")
    consulta = db.query(Consulta).one()
    client.post(f"/api/consultas/{consulta.id}/check-in", headers=auth(c["recepcao"]))
    # por ação
    assert listar(client, c["admin"], acao="convenio.criar").json()["total"] == 1
    assert listar(client, c["admin"], acao="consulta.check_in").json()["total"] == 1
    # por entidade
    assert listar(client, c["admin"], entidade="convenio").json()["total"] == 1
    assert listar(client, c["admin"], entidade="consulta").json()["total"] == 1
    # por responsável
    assert listar(client, c["admin"], usuario_id=c["recepcao"].id).json()["total"] == 1
    assert listar(client, c["admin"], usuario_id=admin2.id).json()["total"] == 0
    # por unidade
    assert listar(client, c["admin"], unidade_id=c["centro"].id).json()["total"] == 1
    # por período: janela sem registros devolve vazio
    assert listar(client, c["admin"], data_inicio="2020-01-01", data_fim="2020-01-02").json()["total"] == 0


def test_intervalo_invertido_devolve_422(client, c):
    hoje = date.today().isoformat()
    amanha = (date.today() + timedelta(days=1)).isoformat()
    r = listar(client, c["admin"], data_inicio=amanha, data_fim=hoje)
    assert r.status_code == 422


def test_registros_sao_imutaveis_sem_rotas_de_escrita(client, c):
    # rotas de escrita na coleção: 405 (só existe GET)
    assert client.post("/api/auditoria", json={}, headers=auth(c["admin"])).status_code == 405
    assert client.patch("/api/auditoria", json={}, headers=auth(c["admin"])).status_code == 405
    assert client.delete("/api/auditoria", headers=auth(c["admin"])).status_code == 405
    # não existe nenhuma rota de edição/exclusão de um registro individual
    assert client.patch("/api/auditoria/1", json={}, headers=auth(c["admin"])).status_code == 404
    assert client.delete("/api/auditoria/1", headers=auth(c["admin"])).status_code == 404


def test_usuarios_responsaveis_lista_somente_admin_e_recepcao_ativos(client, c):
    corpo = client.get("/api/auditoria/usuarios", headers=auth(c["admin"])).json()
    assert [u["nome"] for u in corpo] == ["Ana Admin", "Rosa Recepção"]  # sem paciente/profissional
