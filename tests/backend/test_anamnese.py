"""Spec: anamnese digital pré-consulta — rascunho, submissão, versões, perfis, auditoria."""
import pytest
from sqlalchemy import select

from app.anamnese.models import Anamnese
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

QUEIXA = "Dor de cabeça há três dias, pior ao acordar."
QUEIXA_NOVA = "Dor de cabeça intensa e visão embaçada."


@pytest.fixture
def c(db):
    """Maria (paciente) com consultas de João (responsável), Bia (mesma especialidade) e
    Outro (outra especialidade); José é paciente de isolamento."""
    Relogio.atual = local("2026-11-20 08:00")
    centro = criar_unidade(db)
    esp_cardio = criar_especialidade(db, nome="Cardiologia", tipos=(("Consulta", 30, 25000),))
    esp_derma = criar_especialidade(db, nome="Dermatologia", tipos=(("Avaliação", 30, 30000),))
    joao_usuario = criar_usuario(db, "profissional", nome="Dr. João Souza")
    joao = criar_profissional(db, especialidades=[esp_cardio], unidades=[centro], usuario=joao_usuario)
    bia_usuario = criar_usuario(db, "profissional", nome="Dra. Bia Beta")
    bia = criar_profissional(db, especialidades=[esp_cardio], unidades=[centro], usuario=bia_usuario)
    outro_usuario = criar_usuario(db, "profissional", nome="Dr. Outro Oto")
    outro = criar_profissional(db, especialidades=[esp_derma], unidades=[centro], usuario=outro_usuario)
    maria = criar_usuario(db, nome="Maria Paciente", cpf="12345678901")
    jose = criar_usuario(db, nome="José Paciente", cpf="10987654321")
    tipo = esp_cardio.tipos[0]
    c_maria = criar_consulta(db, maria, joao, centro, tipo, local("2026-11-25 09:00"), status="marcada")
    c_jose = criar_consulta(db, jose, joao, centro, tipo, local("2026-11-25 10:00"), status="marcada")
    c_cancelada = criar_consulta(db, maria, joao, centro, tipo, local("2026-11-26 09:00"),
                                 status="cancelada_paciente")
    c_realizada = criar_consulta(db, maria, joao, centro, tipo, local("2026-11-02 09:00"),
                                 status="realizada")
    return {"joao": joao, "joao_usuario": joao_usuario, "bia": bia, "bia_usuario": bia_usuario,
            "outro": outro, "outro_usuario": outro_usuario, "maria": maria, "jose": jose,
            "c_maria": c_maria, "c_jose": c_jose, "c_cancelada": c_cancelada,
            "c_realizada": c_realizada,
            "recepcao": criar_usuario(db, "recepcao"), "admin": criar_usuario(db, "admin")}


def respostas(**extra):
    base = {"queixa_principal": QUEIXA, "sintomas": "Náusea leve.", "alergias": "Nenhuma",
            "medicamentos": "Nenhum", "doencas": "", "cirurgias": "", "historico_familiar": "",
            "habitos": ""}
    base.update(extra)
    return base


def criar(client, paciente, consulta, **extra):
    return client.post("/api/anamneses", headers=auth(paciente),
                       json={"consulta_id": consulta.id, "respostas": respostas(**extra)})


def acoes_auditoria(db, acao=None):
    consulta = select(RegistroAuditoria).where(RegistroAuditoria.acao.like("anamnese.%"))
    if acao:
        consulta = consulta.where(RegistroAuditoria.acao == acao)
    return list(db.scalars(consulta))


# ---------- rascunho ----------

def test_criar_rascunho_da_propria_consulta(client, db, c):
    r = criar(client, c["maria"], c["c_maria"])
    assert r.status_code == 201, r.text
    dados = r.json()
    assert dados["status"] == "rascunho"
    assert dados["versao"] == 1
    assert dados["respostas"]["queixa_principal"] == QUEIXA
    assert dados["respondido_por"]["id"] == c["maria"].id
    anamnese = db.get(Anamnese, dados["id"])
    assert anamnese.respondido_por_id == c["maria"].id
    assert anamnese.consulta_id == c["c_maria"].id
    registros = acoes_auditoria(db, "anamnese.criar")
    assert len(registros) == 1
    assert registros[0].usuario_id == c["maria"].id
    assert registros[0].entidade_id == anamnese.id
    assert registros[0].unidade_id == c["c_maria"].unidade_id


def test_atualizar_rascunho(client, db, c):
    anamnese_id = criar(client, c["maria"], c["c_maria"]).json()["id"]
    r = client.put(f"/api/anamneses/{anamnese_id}", headers=auth(c["maria"]),
                   json={"respostas": respostas(queixa_principal=QUEIXA_NOVA, sintomas="")})
    assert r.status_code == 200, r.text
    assert r.json()["respostas"]["queixa_principal"] == QUEIXA_NOVA
    assert r.json()["respostas"]["sintomas"] == ""
    assert db.get(Anamnese, anamnese_id).atualizado_em is not None
    # edição de rascunho não é evento auditado
    assert len(acoes_auditoria(db, "anamnese.criar")) == 1
    assert len(acoes_auditoria(db, "anamnese.submeter")) == 0


def test_bloqueia_duplicidade(client, c):
    criar(client, c["maria"], c["c_maria"])
    r = criar(client, c["maria"], c["c_maria"])
    assert r.status_code == 409


def test_paciente_nao_cria_de_terceiro(client, c):
    r = criar(client, c["maria"], c["c_jose"])
    assert r.status_code == 404
    # jose criando para a consulta da maria
    r = criar(client, c["jose"], c["c_maria"])
    assert r.status_code == 404


def test_consulta_cancelada_nao_recebe_anamnese(client, db, c):
    r = criar(client, c["maria"], c["c_cancelada"])
    assert r.status_code == 422
    assert "cancelada" in r.json()["detail"].lower()
    assert acoes_auditoria(db, "anamnese.criar") == []


def test_consulta_realizada_nao_recebe_anamnese(client, db, c):
    r = criar(client, c["maria"], c["c_realizada"])
    assert r.status_code == 422
    assert acoes_auditoria(db, "anamnese.criar") == []


# ---------- submissão ----------

def test_submeter_congela_respostas(client, db, c):
    anamnese_id = criar(client, c["maria"], c["c_maria"]).json()["id"]
    r = client.post(f"/api/anamneses/{anamnese_id}/submeter", headers=auth(c["maria"]))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "submetida"
    versao = db.get(Anamnese, anamnese_id)
    assert versao.status == "submetida"
    assert versao.submetida_em is not None
    assert len(acoes_auditoria(db, "anamnese.submeter")) == 1
    # rascunho submetido não é mais editável
    r = client.put(f"/api/anamneses/{anamnese_id}", headers=auth(c["maria"]),
                   json={"respostas": respostas(queixa_principal="Outra coisa.")})
    assert r.status_code == 422
    assert db.get(Anamnese, anamnese_id).respostas["queixa_principal"] == QUEIXA
    # submeter de novo também é recusado
    r = client.post(f"/api/anamneses/{anamnese_id}/submeter", headers=auth(c["maria"]))
    assert r.status_code == 422


def test_submeter_exige_queixa_e_rollback_da_auditoria(client, db, c):
    anamnese_id = criar(client, c["maria"], c["c_maria"], queixa_principal="  ").json()["id"]
    r = client.post(f"/api/anamneses/{anamnese_id}/submeter", headers=auth(c["maria"]))
    assert r.status_code == 422
    assert db.get(Anamnese, anamnese_id).status == "rascunho"
    # RN12: a falha dá rollback — nenhum registro de submissão persiste
    assert acoes_auditoria(db, "anamnese.submeter") == []


def test_submeter_de_outro_paciente_e_404(client, db, c):
    anamnese_id = criar(client, c["maria"], c["c_maria"]).json()["id"]
    r = client.post(f"/api/anamneses/{anamnese_id}/submeter", headers=auth(c["jose"]))
    assert r.status_code == 404
    assert db.get(Anamnese, anamnese_id).status == "rascunho"
    assert acoes_auditoria(db, "anamnese.submeter") == []


# ---------- leitura e perfis ----------

def test_paciente_le_somente_a_propria(client, db, c):
    criar(client, c["maria"], c["c_maria"])
    r = client.get(f"/api/anamneses/consulta/{c['c_maria'].id}", headers=auth(c["maria"]))
    assert r.status_code == 200
    dados = r.json()
    assert dados["consulta_id"] == c["c_maria"].id
    assert dados["status"] == "rascunho"
    assert dados["pode_editar"] is True
    assert dados["pode_submeter"] is True
    assert dados["pode_corrigir"] is False
    assert len(dados["versoes"]) == 1
    # consulta de terceiro é indistinguível de inexistente
    r = client.get(f"/api/anamneses/consulta/{c['c_jose'].id}", headers=auth(c["maria"]))
    assert r.status_code == 404
    # leitura do paciente não é auditada
    assert acoes_auditoria(db, "anamnese.consultar") == []


def _submeter_maria(client, c):
    anamnese_id = criar(client, c["maria"], c["c_maria"]).json()["id"]
    assert client.post(f"/api/anamneses/{anamnese_id}/submeter",
                       headers=auth(c["maria"])).status_code == 200
    return anamnese_id


def test_profissional_responsavel_ve_submetida(client, db, c):
    _submeter_maria(client, c)
    r = client.get(f"/api/anamneses/consulta/{c['c_maria'].id}", headers=auth(c["joao_usuario"]))
    assert r.status_code == 200, r.text
    dados = r.json()
    assert dados["status"] == "submetida"
    assert dados["versoes"][0]["respostas"]["queixa_principal"] == QUEIXA
    assert dados["pode_editar"] is False and dados["pode_submeter"] is False
    assert dados["pode_revisar"] is True  # responsável, versão não revisada
    assert len(acoes_auditoria(db, "anamnese.consultar")) == 1


def test_profissional_mesma_especialidade_ve_submetida(client, db, c):
    _submeter_maria(client, c)
    r = client.get(f"/api/anamneses/consulta/{c['c_maria'].id}", headers=auth(c["bia_usuario"]))
    assert r.status_code == 200
    assert r.json()["pode_revisar"] is False  # só o responsável revisa


def test_profissional_outra_especialidade_recebe_403(client, c):
    _submeter_maria(client, c)
    r = client.get(f"/api/anamneses/consulta/{c['c_maria'].id}", headers=auth(c["outro_usuario"]))
    assert r.status_code == 403


def test_rascunho_nunca_e_exposto_ao_profissional(client, db, c):
    criar(client, c["maria"], c["c_maria"])
    r = client.get(f"/api/anamneses/consulta/{c['c_maria'].id}", headers=auth(c["joao_usuario"]))
    assert r.status_code == 404
    assert acoes_auditoria(db, "anamnese.consultar") == []


def test_recepcao_e_admin_recebem_403(client, c):
    _submeter_maria(client, c)
    for usuario in (c["recepcao"], c["admin"]):
        assert client.get(f"/api/anamneses/consulta/{c['c_maria'].id}",
                          headers=auth(usuario)).status_code == 403
        assert client.post("/api/anamneses", headers=auth(usuario),
                           json={"consulta_id": c["c_maria"].id,
                                 "respostas": respostas()}).status_code == 403


def test_sem_autenticacao_e_401(client, c):
    assert client.get(f"/api/anamneses/consulta/{c['c_maria'].id}").status_code == 401
    assert client.post("/api/anamneses", json={"consulta_id": c["c_maria"].id,
                                               "respostas": respostas()}).status_code == 401
    assert client.post("/api/anamneses/1/submeter").status_code == 401
    assert client.post("/api/anamneses/1/revisar").status_code == 401
    assert client.put("/api/anamneses/1", json={"respostas": respostas()}).status_code == 401


# ---------- versões e integridade histórica ----------

def test_correcao_preserva_versao_anterior(client, db, c):
    v1 = _submeter_maria(client, c)
    r = client.post(f"/api/anamneses/{v1}/versao", headers=auth(c["maria"]))
    assert r.status_code == 201, r.text
    v2 = r.json()
    assert v2["versao"] == 2
    assert v2["status"] == "rascunho"
    # cópia das respostas anteriores para edição
    assert v2["respostas"]["queixa_principal"] == QUEIXA
    assert len(acoes_auditoria(db, "anamnese.corrigir")) == 1
    # a versão 1 permanece intacta (RN6)
    v1_banco = db.get(Anamnese, v1)
    assert v1_banco.status == "submetida"
    assert v1_banco.respostas["queixa_principal"] == QUEIXA
    # submete a correção: histórico completo, versões preservadas
    assert client.put(f"/api/anamneses/{v2['id']}", headers=auth(c["maria"]),
                      json={"respostas": respostas(queixa_principal=QUEIXA_NOVA)}).status_code == 200
    assert client.post(f"/api/anamneses/{v2['id']}/submeter",
                       headers=auth(c["maria"])).status_code == 200
    r = client.get(f"/api/anamneses/consulta/{c['c_maria'].id}", headers=auth(c["maria"]))
    dados = r.json()
    assert dados["versao_atual"] == 2
    assert [v["versao"] for v in dados["versoes"]] == [1, 2]
    assert dados["versoes"][0]["respostas"]["queixa_principal"] == QUEIXA
    assert dados["versoes"][1]["respostas"]["queixa_principal"] == QUEIXA_NOVA
    # sem exclusão: nenhuma rota apaga versões
    assert len(list(db.scalars(select(Anamnese)))) == 2


def test_corrigir_so_a_submetida_mais_recente(client, db, c):
    v1 = _submeter_maria(client, c)
    # rascunho não gera correção
    r = client.post(f"/api/anamneses/{v1}/versao", headers=auth(c["maria"]))
    v2 = r.json()["id"]
    assert client.post(f"/api/anamneses/{v1}/versao", headers=auth(c["maria"])).status_code == 422
    # versão antiga submetida também não gera correção depois da nova
    assert client.post(f"/api/anamneses/{v2}/versao", headers=auth(c["maria"])).status_code == 422


def test_correcao_fora_da_janela(client, db, c):
    """Depois do atendimento a anamnese é somente leitura (RN3)."""
    v1 = _submeter_maria(client, c)
    c["c_maria"].status = "realizada"
    db.commit()
    r = client.post(f"/api/anamneses/{v1}/versao", headers=auth(c["maria"]))
    assert r.status_code == 422
    assert "antes do atendimento" in r.json()["detail"]


# ---------- revisão pelo profissional ----------

def test_revisao_so_pelo_responsavel(client, db, c):
    v1 = _submeter_maria(client, c)
    r = client.post(f"/api/anamneses/{v1}/revisar", headers=auth(c["bia_usuario"]))
    assert r.status_code == 403
    assert db.get(Anamnese, v1).revisada_em is None
    r = client.post(f"/api/anamneses/{v1}/revisar", headers=auth(c["joao_usuario"]))
    assert r.status_code == 200, r.text
    versao = db.get(Anamnese, v1)
    assert versao.revisada_em is not None
    assert versao.revisada_por_id == c["joao_usuario"].id
    assert versao.respostas["queixa_principal"] == QUEIXA  # respostas intactas
    registros = acoes_auditoria(db, "anamnese.revisar")
    assert len(registros) == 1
    assert registros[0].usuario_id == c["joao_usuario"].id
    # paciente não revisa
    assert client.post(f"/api/anamneses/{v1}/revisar", headers=auth(c["maria"])).status_code == 403
    # leitura mostra a revisão
    dados = client.get(f"/api/anamneses/consulta/{c['c_maria'].id}",
                       headers=auth(c["joao_usuario"])).json()
    assert dados["revisada_em"] is not None
    assert dados["revisada_por"]["id"] == c["joao_usuario"].id
    assert dados["pode_revisar"] is False
    # revisar duas vezes é recusado
    assert client.post(f"/api/anamneses/{v1}/revisar", headers=auth(c["joao_usuario"])).status_code == 422


def test_revisao_sobre_a_submetida_mais_recente(client, db, c):
    v1 = _submeter_maria(client, c)
    r = client.post(f"/api/anamneses/{v1}/versao", headers=auth(c["maria"]))
    v2 = r.json()["id"]
    # v1 deixou de ser a mais recente: revisar v1 é recusado; a nova versão fica não revisada
    assert client.post(f"/api/anamneses/{v1}/revisar", headers=auth(c["joao_usuario"])).status_code == 422
    assert client.post(f"/api/anamneses/{v2}/revisar", headers=auth(c["joao_usuario"])).status_code == 422
    assert client.post(f"/api/anamneses/{v2}/submeter", headers=auth(c["maria"])).status_code == 200
    r = client.post(f"/api/anamneses/{v2}/revisar", headers=auth(c["joao_usuario"]))
    assert r.status_code == 200
    dados = client.get(f"/api/anamneses/consulta/{c['c_maria'].id}",
                       headers=auth(c["joao_usuario"])).json()
    assert dados["versao_atual"] == 2
    assert dados["revisada_por"]["id"] == c["joao_usuario"].id


# ---------- auditoria e integridade ----------

def test_auditoria_sem_conteudo_clinico(client, db, c):
    v1 = _submeter_maria(client, c)
    assert client.post(f"/api/anamneses/{v1}/versao", headers=auth(c["maria"])).status_code == 201
    client.get(f"/api/anamneses/consulta/{c['c_maria'].id}", headers=auth(c["joao_usuario"]))
    client.post(f"/api/anamneses/{v1}/revisar", headers=auth(c["joao_usuario"]))
    for registro in acoes_auditoria(db):
        detalhes = str(registro.detalhes)
        for trecho in (QUEIXA, QUEIXA_NOVA, "Náusea", "Nenhuma"):
            assert trecho not in detalhes
        assert set(registro.detalhes) == {"consulta_id", "paciente_id", "profissional_id", "versao"}


def test_indicador_nas_listagens(client, db, c):
    _submeter_maria(client, c)
    # paciente vê o estado completo da própria consulta
    dados = client.get("/api/consultas/minhas", headers=auth(c["maria"])).json()
    marcada = next(x for x in dados["proximas"] if x["id"] == c["c_maria"].id)
    assert marcada["anamnese"] == {"status": "submetida", "versao": 1,
                                   "preenchimento": 50, "revisada": False}
    cancelada = next(x for x in dados["proximas"] if x["id"] == c["c_cancelada"].id)
    assert cancelada["anamnese"] is None
    # profissional responsável vê somente submetida
    r = client.get(f"/api/profissionais/{c['joao'].id}/agenda?de=2026-11-25&ate=2026-11-25",
                   headers=auth(c["joao_usuario"]))
    por_consulta = {x["id"]: x for x in r.json()}
    assert por_consulta[c["c_maria"].id]["anamnese"]["status"] == "submetida"
    assert por_consulta[c["c_jose"].id]["anamnese"] is None  # jose não tem anamnese
    # recepção não recebe indicador
    r = client.get(f"/api/profissionais/{c['joao'].id}/agenda?de=2026-11-25&ate=2026-11-25",
                   headers=auth(c["recepcao"]))
    for item in r.json():
        assert item["anamnese"] is None


def test_indicador_rascunho_nao_aparece_para_profissional(client, c):
    criar(client, c["maria"], c["c_maria"])
    r = client.get(f"/api/profissionais/{c['joao'].id}/agenda?de=2026-11-25&ate=2026-11-25",
                   headers=auth(c["joao_usuario"]))
    por_consulta = {x["id"]: x for x in r.json()}
    assert por_consulta[c["c_maria"].id]["anamnese"] is None


def test_prontuario_exposto_so_para_consultas_proprias(client, db, c):
    _submeter_maria(client, c)
    r = client.get(f"/api/prontuario/pacientes/{c['maria'].id}", headers=auth(c["joao_usuario"]))
    assert r.status_code == 200
    por_consulta = {i["consulta_id"]: i for i in r.json()["itens"]}
    assert por_consulta[c["c_maria"].id]["anamnese"]["status"] == "submetida"
    assert por_consulta[c["c_realizada"].id]["anamnese"] is None
    # colega de especialidade não vê indicador no prontuário
    r = client.get(f"/api/prontuario/pacientes/{c['maria'].id}", headers=auth(c["bia_usuario"]))
    for item in r.json()["itens"]:
        assert item["anamnese"] is None
