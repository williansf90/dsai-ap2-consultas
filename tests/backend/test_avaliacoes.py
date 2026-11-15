"""Spec: avaliações e reputação — regras, privacidade, média, notificação e integrações."""
import pytest
from sqlalchemy.exc import IntegrityError

from app.agendamento.models import Consulta
from app.avaliacoes.models import Avaliacao
from app.core.tempo import Relogio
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

SEG = "2026-10-12"  # segunda-feira


@pytest.fixture
def c(db):
    """Consulta realizada do paciente com o Dr. João Souza, na Unidade Centro."""
    Relogio.atual = local(f"{SEG} 08:00")
    centro = criar_unidade(db)
    esp = criar_especialidade(db, tipos=(("Consulta", 30, 25000),))
    prof_usuario = criar_usuario(db, "profissional", nome="Dr. João Souza")
    prof = criar_profissional(db, especialidades=[esp], unidades=[centro], usuario=prof_usuario)
    criar_faixa(db, prof, centro, 0)
    paciente = criar_usuario(db, nome="Maria Paciente")
    outro = criar_usuario(db, nome="Outro Paciente")
    consulta = criar_consulta(db, paciente, prof, centro, esp.tipos[0], local(f"{SEG} 09:00"),
                              status="realizada")
    return {"centro": centro, "esp": esp, "tipo": esp.tipos[0], "prof": prof,
            "prof_usuario": prof_usuario, "paciente": paciente, "outro": outro, "consulta": consulta}


def avaliar(client, consulta_id, usuario, nota=5, comentario="Ótimo atendimento."):
    corpo = {"nota": nota}
    if comentario is not None:
        corpo["comentario"] = comentario
    return client.post(f"/api/consultas/{consulta_id}/avaliacao", json=corpo, headers=auth(usuario))


# ---------- avaliação pela consulta ----------

def test_paciente_avalia_consulta_realizada_e_consulta_depois(client, c):
    r = avaliar(client, c["consulta"].id, c["paciente"], nota=4, comentario="Muito atencioso.")
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["nota"] == 4
    assert corpo["comentario"] == "Muito atencioso."
    assert "paciente" not in corpo and "nome" not in corpo  # sem dados pessoais
    r = client.get(f"/api/consultas/{c['consulta'].id}/avaliacao", headers=auth(c["paciente"]))
    assert r.status_code == 200
    assert r.json()["nota"] == 4


def test_paciente_nao_avalia_consulta_de_outro(client, c):
    r = avaliar(client, c["consulta"].id, c["outro"])
    assert r.status_code == 404


@pytest.mark.parametrize("status", ["marcada", "confirmada", "em_atendimento",
                                    "cancelada_paciente", "cancelada_clinica", "faltou"])
def test_status_nao_concluido_nao_pode_ser_avaliado(client, db, c, status):
    consulta = criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"],
                              local(f"{SEG} 10:00"), status=status)
    r = avaliar(client, consulta.id, c["paciente"])
    assert r.status_code == 422
    assert "concluídas" in r.json()["detail"]


def test_nao_pode_avaliar_duas_vezes(client, c):
    assert avaliar(client, c["consulta"].id, c["paciente"]).status_code == 201
    r = avaliar(client, c["consulta"].id, c["paciente"], nota=3)
    assert r.status_code == 409
    assert "já foi avaliada" in r.json()["detail"]


def test_avaliacao_preexistente_no_banco_vira_409_sem_erro_interno(client, db, c):
    db.add(Avaliacao(consulta_id=c["consulta"].id, nota=5))
    db.commit()
    r = avaliar(client, c["consulta"].id, c["paciente"])
    assert r.status_code == 409


@pytest.mark.parametrize("nota", [0, -1, 6, 10])
def test_nota_fora_de_1_a_5_e_rejeitada(client, c, nota):
    r = avaliar(client, c["consulta"].id, c["paciente"], nota=nota)
    assert r.status_code == 422


def test_comentario_acima_de_1000_e_rejeitado(client, c):
    r = avaliar(client, c["consulta"].id, c["paciente"], comentario="x" * 1001)
    assert r.status_code == 422


def test_comentario_vazio_e_permitido(client, c):
    r = avaliar(client, c["consulta"].id, c["paciente"], nota=5, comentario="")
    assert r.status_code == 201
    assert r.json()["comentario"] is None


def test_comentario_so_espacos_vira_nulo(client, c):
    r = avaliar(client, c["consulta"].id, c["paciente"], nota=3, comentario="   ")
    assert r.status_code == 201
    assert r.json()["comentario"] is None


@pytest.mark.parametrize("perfil", ["profissional", "recepcao", "admin"])
def test_equipe_e_profissional_nao_podem_avaliar(client, db, c, perfil):
    usuario = criar_usuario(db, perfil)
    r = avaliar(client, c["consulta"].id, usuario)
    assert r.status_code == 403


def test_consulta_sem_avaliacao_devolve_404_no_get(client, c):
    r = client.get(f"/api/consultas/{c['consulta'].id}/avaliacao", headers=auth(c["paciente"]))
    assert r.status_code == 404


# ---------- reputação ----------

def _avaliar_direto(db, consulta, nota, comentario=None):
    db.add(Avaliacao(consulta_id=consulta.id, nota=nota, comentario=comentario))
    db.commit()


def test_media_e_total_no_perfil_publico(client, db, c):
    outra = criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"],
                           local(f"{SEG} 10:00"), status="realizada")
    _avaliar_direto(db, c["consulta"], 4)
    _avaliar_direto(db, outra, 5)
    corpo = client.get(f"/api/publico/profissionais/{c['prof'].id}").json()
    assert corpo["nota_media"] == 4.5
    assert corpo["total_avaliacoes"] == 2


def test_media_arredondada_para_uma_casa(client, db, c):
    for i, nota in enumerate((4, 4, 4, 5)):  # 4,25 -> 4,3
        consulta = criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"],
                                  local(f"{SEG} 10:0{i}"), status="realizada")
        _avaliar_direto(db, consulta, nota)
    corpo = client.get(f"/api/publico/profissionais/{c['prof'].id}").json()
    assert corpo["nota_media"] == 4.3
    assert corpo["total_avaliacoes"] == 4


def test_perfil_sem_avaliacoes_tem_nota_nula_e_total_zero(client, c):
    corpo = client.get(f"/api/publico/profissionais/{c['prof'].id}").json()
    assert corpo["nota_media"] is None
    assert corpo["total_avaliacoes"] == 0


def test_busca_preenche_nota_media_com_dados_reais(client, db, c):
    _avaliar_direto(db, c["consulta"], 5)
    itens = client.get("/api/publico/profissionais", params={"nome": "joao"}).json()["itens"]
    assert itens[0]["nota_media"] == 5.0


# ---------- listagens públicas ----------

def test_publicas_nao_revelam_dados_pessoais(client, db, c):
    avaliar(client, c["consulta"].id, c["paciente"], nota=4, comentario="Excelente.")
    r = client.get(f"/api/publico/profissionais/{c['prof'].id}/avaliacoes")
    assert r.status_code == 200
    item = r.json()["itens"][0]
    assert item["autor"] == "Paciente verificado"
    assert item["nota"] == 4 and item["comentario"] == "Excelente."
    assert "criado_em" in item
    assert not {"nome", "email", "telefone", "cpf", "paciente"} & set(item)


def test_publicas_vazias_devolvem_lista_vazia(client, c):
    corpo = client.get(f"/api/publico/profissionais/{c['prof'].id}/avaliacoes").json()
    assert corpo == {"itens": [], "total": 0, "pagina": 1, "paginas": 1}


def test_publicas_sao_paginadas_da_mais_recente_para_a_antiga(client, db, c):
    for i in range(12):
        consulta = criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"],
                                  local(f"{SEG} 10:{i:02d}"), status="realizada")
        _avaliar_direto(db, consulta, 5)
    p1 = client.get(f"/api/publico/profissionais/{c['prof'].id}/avaliacoes", params={"pagina": 1}).json()
    p2 = client.get(f"/api/publico/profissionais/{c['prof'].id}/avaliacoes", params={"pagina": 2}).json()
    assert (len(p1["itens"]), len(p2["itens"]), p1["total"], p1["paginas"]) == (10, 2, 12, 2)
    ids = [i["id"] for i in p1["itens"]]
    assert ids == sorted(ids, reverse=True)


# ---------- avaliações recebidas (profissional) ----------

def test_profissional_consulta_as_proprias_avaliacoes(client, db, c):
    _avaliar_direto(db, c["consulta"], 5, "Muito bom.")
    r = client.get("/api/avaliacoes/minhas", headers=auth(c["prof_usuario"]))
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["nota_media"] == 5.0
    assert corpo["total_avaliacoes"] == 1
    assert corpo["itens"][0]["nota"] == 5
    assert corpo["itens"][0]["comentario"] == "Muito bom."
    assert corpo["itens"][0]["consulta_inicio"]
    assert "paciente" not in corpo["itens"][0]


def test_profissional_nao_ve_avaliacoes_de_outro(client, db, c):
    _avaliar_direto(db, c["consulta"], 5)
    outro_usuario = criar_usuario(db, "profissional", nome="Dra. Outra")
    criar_profissional(db, nome="Dra. Outra", especialidades=[c["esp"]], unidades=[c["centro"]],
                       usuario=outro_usuario)
    corpo = client.get("/api/avaliacoes/minhas", headers=auth(outro_usuario)).json()
    assert corpo["nota_media"] is None
    assert corpo["total_avaliacoes"] == 0
    assert corpo["itens"] == []


def test_usuario_sem_cadastro_de_profissional_nao_acessa_minhas_avaliacoes(client, db):
    usuario = criar_usuario(db, "profissional")
    r = client.get("/api/avaliacoes/minhas", headers=auth(usuario))
    assert r.status_code == 404


def test_paciente_nao_acessa_minhas_avaliacoes(client, c):
    r = client.get("/api/avaliacoes/minhas", headers=auth(c["paciente"]))
    assert r.status_code == 403


# ---------- flag avaliada em minhas consultas ----------

def test_minhas_consultas_marcam_consulta_avaliada(client, db, c):
    def a_da_consulta():
        corpo = client.get("/api/consultas/minhas", headers=auth(c["paciente"])).json()
        todas = corpo["proximas"] + corpo["passadas"]
        return next(item for item in todas if item["id"] == c["consulta"].id)

    assert a_da_consulta()["avaliada"] is False
    avaliar(client, c["consulta"].id, c["paciente"], nota=5)
    assert a_da_consulta()["avaliada"] is True


# ---------- notificação ao concluir o atendimento ----------

def test_finalizar_atendimento_notifica_convite_para_avaliar(client, db, c):
    Relogio.atual = local(f"{SEG} 08:30")
    consulta = criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"],
                              local(f"{SEG} 09:00"))
    assert client.post(f"/api/consultas/{consulta.id}/check-in", headers=auth(c["paciente"])).status_code == 200
    assert client.post(f"/api/consultas/{consulta.id}/chamar", headers=auth(c["prof_usuario"])).status_code == 200
    r = client.post(f"/api/consultas/{consulta.id}/finalizar",
                    json={"anotacao": "Orientações passadas."}, headers=auth(c["prof_usuario"]))
    assert r.status_code == 200
    notificacao = db.query(Notificacao).filter_by(consulta_id=consulta.id).one()
    assert notificacao.tipo == "consulta_realizada"
    assert notificacao.usuario_id == c["paciente"].id
    assert "avalie" in notificacao.texto


# ---------- redes de segurança no banco ----------

def test_banco_recusa_duas_avaliacoes_da_mesma_consulta(db, c):
    db.add(Avaliacao(consulta_id=c["consulta"].id, nota=5))
    db.commit()
    db.add(Avaliacao(consulta_id=c["consulta"].id, nota=4))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


@pytest.mark.parametrize("campo", [
    {"nota": 6},
    {"nota": 0},
    {"comentario": "x" * 1001},
])
def test_banco_recusa_nota_invalida_e_comentario_longo(db, c, campo):
    db.add(Avaliacao(consulta_id=c["consulta"].id, **{"nota": 5, **campo}))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
