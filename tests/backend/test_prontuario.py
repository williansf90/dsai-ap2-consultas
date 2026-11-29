"""Spec: prontuário eletrônico — histórico, visibilidade da anotação, perfis, isolamento e auditoria."""
from datetime import datetime

import pytest

from app.auditoria.models import RegistroAuditoria
from app.core.tempo import Relogio
from apoio import (
    auth,
    criar_consulta,
    criar_especialidade,
    criar_profissional,
    criar_unidade,
    criar_usuario,
    local,
)

ANOTACAO_JOAO = "Anotação do Dr. João sobre a paciente."
ANOTACAO_BIA = "Anotação da Dra. Bia sobre a paciente."
ANOTACAO_OUTRO = "Anotação do Dr. Outro sobre a paciente."


@pytest.fixture
def c(db):
    """Paciente Maria com consultas de três profissionais (duas especialidades) em dias
    diferentes, e o paciente José com consulta própria (isolamento)."""
    Relogio.atual = local("2026-11-20 08:00")
    centro = criar_unidade(db)
    esp_cardiologia = criar_especialidade(db, nome="Cardiologia", tipos=(("Consulta", 30, 25000),))
    esp_dermatologia = criar_especialidade(db, nome="Dermatologia", tipos=(("Avaliação", 30, 30000),))
    # João e Bia compartilham Cardiologia; Outro é só Dermatologia
    joao_usuario = criar_usuario(db, "profissional", nome="Dr. João Souza")
    joao = criar_profissional(db, especialidades=[esp_cardiologia], unidades=[centro], usuario=joao_usuario)
    bia_usuario = criar_usuario(db, "profissional", nome="Dra. Bia Beta")
    bia = criar_profissional(db, especialidades=[esp_cardiologia], unidades=[centro], usuario=bia_usuario)
    outro_usuario = criar_usuario(db, "profissional", nome="Dr. Outro Oto")
    outro = criar_profissional(db, especialidades=[esp_dermatologia], unidades=[centro], usuario=outro_usuario)
    maria = criar_usuario(db, nome="Maria Paciente", cpf="12345678901")
    jose = criar_usuario(db, nome="José Paciente", cpf="10987654321")
    tipo_cardio = esp_cardiologia.tipos[0]
    tipo_derma = esp_dermatologia.tipos[0]
    c1 = criar_consulta(db, maria, joao, centro, tipo_cardio, local("2026-11-02 09:00"), status="realizada")
    c2 = criar_consulta(db, maria, bia, centro, tipo_cardio, local("2026-11-05 10:00"), status="realizada")
    c3 = criar_consulta(db, maria, outro, centro, tipo_derma, local("2026-11-08 11:00"), status="realizada")
    c4 = criar_consulta(db, maria, joao, centro, tipo_cardio, local("2026-11-12 09:00"), status="faltou")
    c5 = criar_consulta(db, maria, joao, centro, tipo_cardio, local("2026-11-25 09:00"), status="marcada")
    c_jose = criar_consulta(db, jose, joao, centro, tipo_cardio, local("2026-11-03 09:00"), status="realizada")
    c1.anotacao = ANOTACAO_JOAO
    c2.anotacao = ANOTACAO_BIA
    c3.anotacao = ANOTACAO_OUTRO
    c_jose.anotacao = "Anotação do Dr. João sobre o José."
    db.commit()
    return {"joao": joao, "joao_usuario": joao_usuario, "bia": bia, "bia_usuario": bia_usuario,
            "outro": outro, "outro_usuario": outro_usuario, "maria": maria, "jose": jose,
            "centro": centro, "c1": c1, "c2": c2, "c3": c3, "c4": c4, "c5": c5, "c_jose": c_jose,
            "recepcao": criar_usuario(db, "recepcao"), "admin": criar_usuario(db, "admin")}


def historico(client, paciente, usuario, **params):
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return client.get(f"/api/prontuario/pacientes/{paciente.id}?{query}", headers=auth(usuario))


def detalhe(client, paciente, consulta_id, usuario):
    return client.get(
        f"/api/prontuario/pacientes/{paciente.id}/consultas/{consulta_id}", headers=auth(usuario)
    )


# ---------- histórico ----------

def test_historico_mais_recente_primeiro_com_dados_completos(client, c):
    r = historico(client, c["maria"], c["joao_usuario"])
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["paciente"] == {"id": c["maria"].id, "nome": "Maria Paciente", "cpf": "12345678901"}
    assert corpo["total"] == 5 and corpo["pagina"] == 1 and corpo["paginas"] == 1
    assert [i["consulta_id"] for i in corpo["itens"]] == [
        c["c5"].id, c["c4"].id, c["c3"].id, c["c2"].id, c["c1"].id,
    ]
    primeiro = corpo["itens"][0]
    assert primeiro["status"] == "marcada"
    assert primeiro["profissional"] == {"id": c["joao"].id, "nome": "Dr. João Souza", "registro": "CRM 10000/PA"}
    assert primeiro["especialidade"] == {"id": c["c5"].tipo_consulta.especialidade.id, "nome": "Cardiologia"}
    assert primeiro["unidade"] == {"id": c["centro"].id, "nome": "Unidade Centro"}
    assert primeiro["tipo_consulta"]["nome"] == "Consulta"
    # horário preservado com fuso (serializado em UTC pelo Pydantic)
    assert datetime.fromisoformat(primeiro["inicio"]) == c["c5"].inicio


def test_historico_nao_contem_anotacao_apenas_autorizacao(client, c):
    r = historico(client, c["maria"], c["joao_usuario"])
    itens = r.json()["itens"]
    assert all("anotacao" not in i for i in itens)
    por_consulta = {i["consulta_id"]: i["anotacao_autorizada"] for i in itens}
    # autor (João) e mesma especialidade (Bia) autorizados; dermatologista não
    assert por_consulta[c["c1"].id] is True
    assert por_consulta[c["c2"].id] is True
    assert por_consulta[c["c3"].id] is False


def test_historico_filtro_por_periodo(client, c):
    r = historico(client, c["maria"], c["joao_usuario"], data_inicio="2026-11-03", data_fim="2026-11-06")
    assert r.status_code == 200, r.text
    assert [i["consulta_id"] for i in r.json()["itens"]] == [c["c2"].id]
    # filtro de um lado só também vale
    r = historico(client, c["maria"], c["joao_usuario"], data_fim="2026-11-03")
    assert [i["consulta_id"] for i in r.json()["itens"]] == [c["c1"].id]


def test_historico_periodo_invertido_devolve_422(client, c):
    r = historico(client, c["maria"], c["joao_usuario"], data_inicio="2026-11-10", data_fim="2026-11-01")
    assert r.status_code == 422
    assert "data inicial" in r.json()["detail"]


def test_historico_paginacao_e_limite_de_por_pagina(client, c):
    r = historico(client, c["maria"], c["joao_usuario"], por_pagina=2)
    corpo = r.json()
    assert corpo["total"] == 5 and corpo["paginas"] == 3 and len(corpo["itens"]) == 2
    assert [i["consulta_id"] for i in corpo["itens"]] == [c["c5"].id, c["c4"].id]
    r = historico(client, c["maria"], c["joao_usuario"], por_pagina=2, pagina=3)
    assert [i["consulta_id"] for i in r.json()["itens"]] == [c["c1"].id]
    # por_pagina acima do máximo é limitado a 50 (nenhuma página adicional)
    r = historico(client, c["maria"], c["joao_usuario"], por_pagina=999)
    assert len(r.json()["itens"]) == 5


# ---------- detalhe e visibilidade da anotação ----------

def test_detalhe_autor_ve_anotacao(client, c):
    r = detalhe(client, c["maria"], c["c1"].id, c["joao_usuario"])
    assert r.status_code == 200, r.text
    assert r.json()["anotacao"] == ANOTACAO_JOAO


def test_detalhe_mesma_especialidade_ve_anotacao(client, c):
    r = detalhe(client, c["maria"], c["c1"].id, c["bia_usuario"])
    assert r.status_code == 200, r.text
    assert r.json()["anotacao"] == ANOTACAO_JOAO


def test_detalhe_profissional_sem_autorizacao_recebe_403(client, c):
    r = detalhe(client, c["maria"], c["c1"].id, c["outro_usuario"])
    assert r.status_code == 403
    assert "anotação" in r.json()["detail"]


def test_profissional_id_enviado_pelo_cliente_nao_muda_autorizacao(client, c):
    # o parâmetro é ignorado: a autorização vem sempre da sessão autenticada
    r = client.get(
        f"/api/prontuario/pacientes/{c['maria'].id}/consultas/{c['c1'].id}?profissional_id={c['joao'].id}",
        headers=auth(c["outro_usuario"]),
    )
    assert r.status_code == 403
    r = historico(client, c["maria"], c["joao_usuario"], profissional_id=c["outro"].id)
    por_consulta = {i["consulta_id"]: i["anotacao_autorizada"] for i in r.json()["itens"]}
    assert por_consulta[c["c1"].id] is True  # João continua sendo o autor pela sessão


# ---------- perfis bloqueados ----------

def test_sem_autenticacao_recebe_401(client, c):
    assert client.get(f"/api/prontuario/pacientes/{c['maria'].id}").status_code == 401
    assert client.get(f"/api/prontuario/pacientes/{c['maria'].id}/consultas/{c['c1'].id}").status_code == 401


@pytest.mark.parametrize("perfil", ["paciente", "recepcao", "admin"])
def test_paciente_recepcao_e_admin_recebem_403(client, c, perfil):
    usuario = c[perfil] if perfil in ("recepcao", "admin") else c["maria"]
    r = historico(client, c["maria"], usuario)
    assert r.status_code == 403
    r = detalhe(client, c["maria"], c["c1"].id, usuario)
    assert r.status_code == 403


# ---------- isolamento entre pacientes ----------

def test_historico_so_contem_consultas_do_paciente_da_rota(client, c):
    r = historico(client, c["maria"], c["joao_usuario"])
    assert r.json()["total"] == 5  # sem a consulta do José
    r = historico(client, c["jose"], c["joao_usuario"])
    assert [i["consulta_id"] for i in r.json()["itens"]] == [c["c_jose"].id]


def test_detalhe_de_consulta_de_outro_paciente_devolve_404(client, c):
    # consulta do José pela rota da Maria e vice-versa
    assert detalhe(client, c["maria"], c["c_jose"].id, c["joao_usuario"]).status_code == 404
    assert detalhe(client, c["jose"], c["c1"].id, c["joao_usuario"]).status_code == 404


def test_paciente_inexistente_devolve_404(client, c):
    assert client.get("/api/prontuario/pacientes/999999", headers=auth(c["joao_usuario"])).status_code == 404
    assert client.get(
        "/api/prontuario/pacientes/999999/consultas/1", headers=auth(c["joao_usuario"])
    ).status_code == 404


# ---------- somente leitura e integridade ----------

def test_modulo_nao_tem_rotas_de_escrita(client, c):
    assert client.post(f"/api/prontuario/pacientes/{c['maria'].id}", headers=auth(c["joao_usuario"])).status_code == 405
    alvo = f"/api/prontuario/pacientes/{c['maria'].id}/consultas/{c['c1'].id}"
    assert client.patch(alvo, headers=auth(c["joao_usuario"])).status_code == 405
    assert client.delete(alvo, headers=auth(c["joao_usuario"])).status_code == 405


def test_leituras_nao_alteram_consultas_nem_anotacoes(client, db, c):
    historico(client, c["maria"], c["joao_usuario"])
    detalhe(client, c["maria"], c["c1"].id, c["joao_usuario"])
    db.refresh(c["c1"])
    assert c["c1"].anotacao == ANOTACAO_JOAO and c["c1"].status == "realizada"
    db.refresh(c["c4"])
    assert c["c4"].status == "faltou"


# ---------- auditoria ----------

def test_acesso_registra_auditoria_sem_conteudo_clinico(client, db, c):
    maria_id = c["maria"].id
    registros = lambda: db.query(RegistroAuditoria).filter_by(acao="prontuario.consultar").all()
    assert registros() == []
    r = historico(client, c["maria"], c["joao_usuario"])
    assert r.status_code == 200
    registrado = registros()
    assert len(registrado) == 1
    reg = registrado[0]
    assert (reg.usuario_id, reg.perfil) == (c["joao_usuario"].id, "profissional")
    assert (reg.entidade, reg.entidade_id) == ("paciente", maria_id)
    assert reg.unidade_id is None
    assert reg.detalhes == {"paciente_id": maria_id, "profissional_id": c["joao"].id}
    assert reg.criado_em is not None
    # nenhum trecho clínico nos detalhes
    assert ANOTACAO_JOAO not in str(reg.detalhes)
    detalhe(client, c["maria"], c["c1"].id, c["joao_usuario"])
    assert len(registros()) == 2
    ultimo = registros()[-1]
    assert ultimo.detalhes["consulta_id"] == c["c1"].id
    assert ANOTACAO_JOAO not in str(ultimo.detalhes)


def test_endpoint_de_anotacao_existente_preservado(client, c):
    """Regressão da política única: o endpoint de atendimento continua igual após a refatoração."""
    r = client.get(f"/api/consultas/{c['c1'].id}/anotacao", headers=auth(c["joao_usuario"]))
    assert r.status_code == 200 and r.json()["anotacao"] == ANOTACAO_JOAO
    r = client.get(f"/api/consultas/{c['c1'].id}/anotacao", headers=auth(c["bia_usuario"]))
    assert r.status_code == 200 and r.json()["anotacao"] == ANOTACAO_JOAO
    r = client.get(f"/api/consultas/{c['c1'].id}/anotacao", headers=auth(c["outro_usuario"]))
    assert r.status_code == 403
    r = client.get(f"/api/consultas/{c['c1'].id}/anotacao", headers=auth(c["recepcao"]))
    assert r.status_code == 403
