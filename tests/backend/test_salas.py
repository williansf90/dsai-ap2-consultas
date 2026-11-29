"""Spec: gestão de salas — CRUD, alocação automática, concorrência, permissões e auditoria."""
import threading

import pytest
from fastapi.testclient import TestClient

from app.agendamento.models import Consulta
from app.atendimento.models import recepcao_unidade
from app.auditoria.models import RegistroAuditoria
from app.core.tempo import Relogio
from app.main import app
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


def criar_sala(db, unidade, nome="Consultório 1", codigo="C1", tipo="consultorio", ativa=True):
    sala = Sala(unidade_id=unidade.id, nome=nome, codigo=codigo, tipo=tipo, ativa=ativa)
    db.add(sala)
    db.commit()
    return sala


def vincular_recepcao(db, usuario, unidade):
    db.execute(recepcao_unidade.insert().values(usuario_id=usuario.id, unidade_id=unidade.id))
    db.commit()


@pytest.fixture
def c(db):
    """Seg 05/10 08:00. Três profissionais atendem seg 08–12 na Unidade Centro (2 salas)."""
    Relogio.atual = local("2026-10-05 08:00")
    centro = criar_unidade(db)
    esp = criar_especialidade(db, tipos=(("Consulta", 30, 25000), ("Avaliação", 60, 45000)))
    prof = criar_profissional(db, especialidades=[esp], unidades=[centro])
    outro = criar_profissional(db, "Dra. Outra", especialidades=[esp], unidades=[centro])
    terceiro = criar_profissional(db, "Dr. Terceiro", especialidades=[esp], unidades=[centro])
    for p in (prof, outro, terceiro):
        criar_faixa(db, p, centro, 0)
    s1 = criar_sala(db, centro, "Consultório 1", "C1")
    s2 = criar_sala(db, centro, "Consultório 2", "C2")
    return {"centro": centro, "tipo": esp.tipos[0], "tipo60": esp.tipos[1], "prof": prof,
            "outro": outro, "terceiro": terceiro, "s1": s1, "s2": s2,
            "paciente": criar_usuario(db, nome="Maria Paciente"),
            "recepcao": criar_usuario(db, "recepcao"),
            "admin": criar_usuario(db, "admin")}


def pedido(c, inicio, prof="prof", tipo="tipo", **extra):
    return {"profissional_id": c[prof].id, "unidade_id": c["centro"].id,
            "tipo_consulta_id": c[tipo].id, "inicio": local(inicio).isoformat(), **extra}


def marcar(client, c, inicio, usuario=None, prof="prof", **extra):
    return client.post("/api/consultas", json=pedido(c, inicio, prof=prof, **extra),
                       headers=auth(usuario or c["paciente"]))


def criar_paciente(c):
    from app.core.db import SessionLocal

    with SessionLocal() as s:
        return criar_usuario(s, nome="Outro Paciente")


# ---------- cadastro administrativo (RN1) ----------

def test_admin_cadastra_edita_desativa_e_reativa_sala(client, db, c):
    r = client.post("/api/salas", json={"unidade_id": c["centro"].id, "nome": "Procedimento A",
                                        "codigo": "PA", "tipo": "procedimento"}, headers=auth(c["admin"]))
    assert r.status_code == 201, r.text
    sala = r.json()
    assert sala["ativa"] is True and sala["codigo"] == "PA" and sala["tipo"] == "procedimento"
    r = client.patch(f"/api/salas/{sala['id']}", json={"nome": "Procedimento B", "tipo": "outro"},
                     headers=auth(c["admin"]))
    assert r.status_code == 200 and r.json()["nome"] == "Procedimento B"
    assert r.json()["codigo"] == "PA"  # intocado na edição parcial
    assert r.json()["tipo"] == "outro"
    r = client.post(f"/api/salas/{sala['id']}/desativar", headers=auth(c["admin"]))
    assert r.status_code == 200 and r.json()["ativa"] is False
    r = client.post(f"/api/salas/{sala['id']}/reativar", headers=auth(c["admin"]))
    assert r.status_code == 200 and r.json()["ativa"] is True
    assert client.post(f"/api/salas/{sala['id']}/reativar", headers=auth(c["admin"])).status_code == 422


def test_codigo_duplicado_na_mesma_unidade_409_e_em_outra_e_permitido(client, db, c):
    r = client.post("/api/salas", json={"unidade_id": c["centro"].id, "nome": "X", "codigo": "C1"},
                    headers=auth(c["admin"]))
    assert r.status_code == 409
    assert r.json()["detail"] == "Já existe uma sala com este código nesta unidade."
    outra = criar_unidade(db, nome="Unidade Leste")
    r = client.post("/api/salas", json={"unidade_id": outra.id, "nome": "X", "codigo": "C1"},
                    headers=auth(c["admin"]))
    assert r.status_code == 201


def test_dados_invalidos_de_sala_devolvem_422(client, db, c):
    base = {"unidade_id": c["centro"].id, "nome": "Sala", "codigo": "S9"}
    for corpo, trecho in [
        ({**base, "nome": " "}, "Informe o nome"),
        ({**base, "codigo": ""}, "Informe o código"),
        ({**base, "tipo": "aquario"}, "Tipo de sala inválido"),
        ({**base, "unidade_id": 9999}, "Unidade não encontrada"),
    ]:
        r = client.post("/api/salas", json=corpo, headers=auth(c["admin"]))
        assert r.status_code in (404, 422), r.text
        assert trecho in r.json()["detail"]


def test_desativar_sala_com_consultas_futuras_409(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00")
    assert r.status_code == 201 and r.json()["sala"]["codigo"] == "C1"
    r = client.post(f"/api/salas/{c['s1'].id}/desativar", headers=auth(c["admin"]))
    assert r.status_code == 409
    assert "consultas futuras" in r.json()["detail"]
    assert r.json()["consultas"][0]["paciente"] == "Maria Paciente"
    assert client.post(f"/api/salas/{c['s2'].id}/desativar", headers=auth(c["admin"])).status_code == 200
    assert db.get(Sala, c["s1"].id).ativa is True  # nada foi alterado


def test_desativacao_preserva_alocacoes_historicas(client, db, c):
    consulta = marcar(client, c, f"{SEG} 09:00").json()
    assert consulta["sala"]["codigo"] == "C1"
    assert client.post(f"/api/salas/{c['s1'].id}/desativar", headers=auth(c["admin"])).status_code == 409
    client.post(f"/api/consultas/{consulta['id']}/cancelar", headers=auth(c["paciente"]))
    assert client.post(f"/api/salas/{c['s1'].id}/desativar", headers=auth(c["admin"])).status_code == 200
    r = client.get(f"/api/consultas/{consulta['id']}", headers=auth(c["paciente"]))
    assert r.json()["sala"]["codigo"] == "C1"  # histórico preservado


# ---------- alocação automática (RN2) ----------

def test_consulta_recebe_sala_automaticamente(client, db, c):
    r = marcar(client, c, f"{SEG} 09:00")
    assert r.status_code == 201, r.text
    assert r.json()["sala"] == {"id": c["s1"].id, "nome": "Consultório 1", "codigo": "C1",
                                "tipo": "consultorio"}
    assert db.get(Consulta, r.json()["id"]).sala_id == c["s1"].id


def test_unidade_sem_salas_preserva_fluxo_sem_alocacao(client, db, c):
    outra_unidade = criar_unidade(db, nome="Unidade Norte")
    prof = criar_profissional(db, "Dr. Norte", especialidades=[c["tipo"].especialidade],
                              unidades=[outra_unidade])
    criar_faixa(db, prof, outra_unidade, 0)
    r = client.post("/api/consultas", json={
        "profissional_id": prof.id, "unidade_id": outra_unidade.id,
        "tipo_consulta_id": c["tipo"].id, "inicio": local(f"{SEG} 09:00").isoformat()},
        headers=auth(c["paciente"]))
    assert r.status_code == 201, r.text
    assert r.json()["sala"] is None


def test_sem_sala_disponivel_devolve_409(client, c):
    assert marcar(client, c, f"{SEG} 09:00", prof="prof", tipo="tipo60").status_code == 201  # C1 09–10
    p2 = criar_paciente(c)
    assert marcar(client, c, f"{SEG} 09:00", usuario=p2, prof="outro", tipo="tipo60").status_code == 201  # C2 09–10
    r = marcar(client, c, f"{SEG} 09:00", usuario=criar_paciente(c), prof="terceiro", tipo="tipo60")
    assert r.status_code == 409
    assert r.json()["detail"] == "Nenhuma sala disponível nesta unidade para o horário escolhido."
    # a consulta não foi criada
    assert db_sem_consulta(c, f"{SEG} 09:00")


def db_sem_consulta(c, inicio):
    from app.core.db import SessionLocal

    with SessionLocal() as s:
        return s.query(Consulta).filter(Consulta.profissional_id == c["terceiro"].id).count() == 0


def test_duracao_diferente_detecta_sobreposicao(client, c):
    assert marcar(client, c, f"{SEG} 09:00", prof="prof", tipo="tipo60").status_code == 201  # C1 09–10
    r = marcar(client, c, f"{SEG} 09:30", usuario=criar_paciente(c), prof="outro")  # 09:30–10:00 sobrepõe C1
    assert r.status_code == 201, r.text
    assert r.json()["sala"]["codigo"] == "C2"  # nunca C1
    # outra sala, mesmo início que C1: C2 está livre às 09:00 (09:30 começa depois)
    r = marcar(client, c, f"{SEG} 09:00", usuario=criar_paciente(c), prof="terceiro")
    assert r.status_code == 201 and r.json()["sala"]["codigo"] == "C2"


def test_sala_desativada_nao_e_alocada(client, db, c):
    assert client.post(f"/api/salas/{c['s2'].id}/desativar", headers=auth(c["admin"])).status_code == 200
    r = marcar(client, c, f"{SEG} 09:00")
    assert r.status_code == 201 and r.json()["sala"]["codigo"] == "C1"


# ---------- concorrência (RN3) ----------

def test_dois_pedidos_simultaneos_nao_reservam_a_mesma_sala(c):
    pacientes = [c["paciente"], criar_paciente(c)]
    barreira = threading.Barrier(2)
    respostas = []

    def tentar(paciente, prof):
        cliente = TestClient(app)
        barreira.wait()
        r = cliente.post("/api/consultas", json=pedido(c, f"{SEG} 10:00", prof=prof),
                         headers=auth(paciente))
        respostas.append(r.status_code if r.status_code != 201 else r.json()["sala"]["codigo"])

    threads = [threading.Thread(target=tentar, args=(p, prof)) for p, prof in
               zip(pacientes, ("prof", "outro"))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(respostas) == ["C1", "C2"]  # ambos aceitos, salas diferentes


def test_concorrencia_com_uma_sala_unica_um_ganha_outro_409(client, c, db):
    criar_sala(db, c["centro"], "Extra", "C3")
    client.post(f"/api/salas/{c['s1'].id}/desativar", headers=auth(c["admin"]))
    client.post(f"/api/salas/{c['s2'].id}/desativar", headers=auth(c["admin"]))
    pacientes = [c["paciente"], criar_paciente(c)]
    barreira = threading.Barrier(2)
    respostas = []

    def tentar(paciente, prof):
        cliente = TestClient(app)
        barreira.wait()
        r = cliente.post("/api/consultas", json=pedido(c, f"{SEG} 11:00", prof=prof),
                         headers=auth(paciente))
        respostas.append(r.status_code if r.status_code != 201 else r.json()["sala"]["codigo"])

    threads = [threading.Thread(target=tentar, args=(p, prof)) for p, prof in
               zip(pacientes, ("prof", "outro"))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(map(str, respostas)) == ["409", "C3"]  # só um reserva a sala; o outro recebe 409


# ---------- cancelamento e remarcação (RN4) ----------

def test_cancelamento_libera_a_sala(client, c):
    consulta = marcar(client, c, f"{SEG} 09:00").json()
    assert consulta["sala"]["codigo"] == "C1"
    r = client.post(f"/api/consultas/{consulta['id']}/cancelar", headers=auth(c["paciente"]))
    assert r.status_code == 200 and r.json()["status"] == "cancelada_paciente"
    r = marcar(client, c, f"{SEG} 09:00", usuario=criar_paciente(c), prof="outro")
    assert r.status_code == 201 and r.json()["sala"]["codigo"] == "C1"  # liberada e reusada


def test_remarcacao_libera_antiga_e_reserva_nova(client, c):
    consulta = marcar(client, c, f"{SEG} 09:00").json()
    assert consulta["sala"]["codigo"] == "C1"
    r = client.post(f"/api/consultas/{consulta['id']}/remarcar",
                    json={"inicio": local(f"{SEG} 09:30").isoformat()}, headers=auth(c["paciente"]))
    assert r.status_code == 201, r.text
    nova = r.json()
    assert nova["sala"]["codigo"] in ("C1", "C2")
    antiga = client.get(f"/api/consultas/{consulta['id']}", headers=auth(c["paciente"])).json()
    assert antiga["status"] == "cancelada_paciente" and antiga["sala"]["codigo"] == "C1"  # histórico
    r = marcar(client, c, f"{SEG} 09:00", usuario=criar_paciente(c), prof="outro")
    assert r.status_code == 201 and r.json()["sala"]["codigo"] == "C1"  # antiga liberada


def test_falha_na_remarcacao_mantem_alocacao_original(client, c):
    consulta = marcar(client, c, f"{SEG} 09:00", prof="prof", tipo="tipo60").json()  # C1 09–10
    assert consulta["sala"]["codigo"] == "C1"
    assert marcar(client, c, f"{SEG} 09:00", usuario=criar_paciente(c),
                  prof="outro", tipo="tipo60").status_code == 201  # C2 09–10
    # ocupa as duas salas às 10:00 (início válido para 60 min)
    assert marcar(client, c, f"{SEG} 10:00", usuario=criar_paciente(c),
                  prof="terceiro", tipo="tipo60").status_code == 201  # C1 10–11
    assert marcar(client, c, f"{SEG} 10:00", usuario=criar_paciente(c),
                  prof="outro", tipo="tipo60").status_code == 201  # C2 10–11
    r = client.post(f"/api/consultas/{consulta['id']}/remarcar",
                    json={"inicio": local(f"{SEG} 10:00").isoformat()}, headers=auth(c["paciente"]))
    assert r.status_code == 409  # 10:00–11:00: ambas as salas ocupadas → sem sala
    original = client.get(f"/api/consultas/{consulta['id']}", headers=auth(c["paciente"])).json()
    assert original["status"] == "marcada"
    assert original["sala"]["codigo"] == "C1"  # rollback completo preservou a alocação


def test_falta_libera_a_sala(client, db, c):
    consulta = criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"],
                              local("2026-10-05 09:00"))
    consulta.sala_id = c["s1"].id
    db.commit()
    Relogio.atual = local("2026-10-05 09:31")
    r = client.post(f"/api/consultas/{consulta.id}/faltou", headers=auth(c["recepcao"]))
    assert r.status_code == 200 and r.json()["status"] == "faltou"
    liberacoes = db.query(RegistroAuditoria).filter(RegistroAuditoria.acao == "sala.liberar").all()
    assert any(l.detalhes.get("motivo") == "falta" and l.entidade_id == c["s1"].id for l in liberacoes)


# ---------- isolamento por unidade e permissões (RN5) ----------

def test_salas_de_outra_unidade_nunca_sao_alocadas(client, db, c):
    outra_unidade = criar_unidade(db, nome="Unidade Leste")
    criar_sala(db, outra_unidade, "Leste 1", "L1")
    r = marcar(client, c, f"{SEG} 09:00")
    assert r.status_code == 201 and r.json()["sala"]["codigo"] == "C1"


def test_paciente_e_profissional_nao_acessam_gestao_de_salas(client, c):
    assert client.get("/api/salas", headers=auth(c["paciente"])).status_code == 403
    assert client.get("/api/salas", headers=auth(criar_profissional_usuario(c))).status_code == 403
    assert client.post("/api/salas", json={}, headers=auth(c["paciente"])).status_code == 403
    assert client.get("/api/salas/ocupacao?unidade_id=1&data=2026-10-12",
                      headers=auth(c["paciente"])).status_code == 403


def criar_profissional_usuario(c):
    from app.clinicas.models import Unidade
    from app.core.db import SessionLocal

    with SessionLocal() as s:
        usuario = criar_usuario(s, "profissional")
        centro = s.get(Unidade, c["centro"].id)
        criar_profissional(s, "Dra. Prof", unidades=[centro], usuario=usuario)
        return usuario


def test_recepcao_sem_vinculo_nao_ve_salas(client, db, c):
    r = client.get("/api/salas", headers=auth(c["recepcao"]))
    assert r.status_code == 200 and r.json()["total"] == 0
    r = client.get(f"/api/salas?unidade_id={c['centro'].id}", headers=auth(c["recepcao"]))
    assert r.status_code == 403
    r = client.get(f"/api/salas/ocupacao?unidade_id={c['centro'].id}&data=2026-10-12",
                   headers=auth(c["recepcao"]))
    assert r.status_code == 403


def test_recepcao_vinculada_ve_lista_e_ocupacao_da_unidade(client, db, c):
    vincular_recepcao(db, c["recepcao"], c["centro"])
    marcar(client, c, f"{SEG} 09:00")
    r = client.get(f"/api/salas?unidade_id={c['centro'].id}", headers=auth(c["recepcao"]))
    assert r.status_code == 200
    assert {s["codigo"] for s in r.json()["itens"]} == {"C1", "C2"}
    r = client.get(f"/api/salas/ocupacao?unidade_id={c['centro'].id}&data=2026-10-12",
                   headers=auth(c["recepcao"]))
    assert r.status_code == 200
    assert len(r.json()) == 1
    item = r.json()[0]
    assert item["sala"]["codigo"] == "C1" and item["paciente"]["nome"] == "Maria Paciente"
    assert item["profissional"]["nome"] == "Dr. João Souza"


def test_ocupacao_respeita_dia_e_tipo_de_sala(client, db, c):
    vincular_recepcao(db, c["recepcao"], c["centro"])
    marcar(client, c, f"{SEG} 09:00")
    marcar(client, c, f"{SEG} 10:00", usuario=criar_paciente(c), prof="outro")
    r = client.get(f"/api/salas/ocupacao?unidade_id={c['centro'].id}&data=2026-10-13",
                   headers=auth(c["admin"]))
    assert r.json() == []  # outro dia
    r = client.get(f"/api/salas/ocupacao?unidade_id={c['centro'].id}&data=2026-10-12&tipo=procedimento",
                   headers=auth(c["admin"]))
    assert r.json() == []  # nenhuma sala de procedimento alocada
    r = client.get(f"/api/salas/ocupacao?unidade_id={c['centro'].id}&data=2026-10-12",
                   headers=auth(c["admin"]))
    assert len(r.json()) == 2


def test_paciente_ve_a_sala_das_proprias_consultas(client, c):
    marcar(client, c, f"{SEG} 09:00")
    r = client.get("/api/consultas/minhas", headers=auth(c["paciente"]))
    assert r.status_code == 200
    assert r.json()["proximas"][0]["sala"]["codigo"] == "C1"


def test_profissional_ve_a_sala_na_agenda(client, db, c):
    usuario = criar_usuario(db, "profissional")
    c["prof"].usuario_id = usuario.id
    db.commit()
    marcar(client, c, f"{SEG} 09:00")
    r = client.get(f"/api/profissionais/{c['prof'].id}/agenda?de=2026-10-12&ate=2026-10-12",
                   headers=auth(usuario))
    assert r.status_code == 200
    assert r.json()[0]["sala"]["codigo"] == "C1"


def test_consulta_sem_sala_exibe_sala_nula(client, db, c):
    consulta = criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"], local(f"{SEG} 09:00"))
    r = client.get("/api/consultas/minhas", headers=auth(c["paciente"]))
    assert r.json()["proximas"][0]["sala"] is None


# ---------- auditoria (RN6) ----------

def test_auditoria_de_gestao_e_alocacao(client, db, c):
    r = client.post("/api/salas", json={"unidade_id": c["centro"].id, "nome": "Sala Audit",
                                        "codigo": "SA", "tipo": "consultorio"},
                    headers=auth(c["admin"]))
    sala_id = r.json()["id"]
    client.patch(f"/api/salas/{sala_id}", json={"nome": "Sala Audit 2"}, headers=auth(c["admin"]))
    client.post(f"/api/salas/{sala_id}/desativar", headers=auth(c["admin"]))
    client.post(f"/api/salas/{sala_id}/reativar", headers=auth(c["admin"]))
    consulta = marcar(client, c, f"{SEG} 09:00").json()
    client.post(f"/api/consultas/{consulta['id']}/cancelar", headers=auth(c["paciente"]))
    acoes = [r.acao for r in db.query(RegistroAuditoria).order_by(RegistroAuditoria.id)]
    for acao in ("sala.criar", "sala.editar", "sala.desativar", "sala.reativar",
                 "sala.alocar", "sala.liberar"):
        assert acao in acoes
    alocar = db.query(RegistroAuditoria).filter(RegistroAuditoria.acao == "sala.alocar").one()
    assert alocar.entidade == "sala" and alocar.unidade_id == c["centro"].id
    assert alocar.detalhes["consulta_id"] == consulta["id"]
    liberar = db.query(RegistroAuditoria).filter(RegistroAuditoria.acao == "sala.liberar").one()
    assert liberar.detalhes["motivo"] == "cancelamento"


def test_rollback_da_marcacao_nao_deixa_registro_de_alocacao(client, db, c):
    # a alocação falha (sem sala) e o registro de sala.alocar não pode persistir
    marcar(client, c, f"{SEG} 09:00", prof="prof", tipo="tipo60")
    marcar(client, c, f"{SEG} 09:00", usuario=criar_paciente(c), prof="outro", tipo="tipo60")
    r = marcar(client, c, f"{SEG} 09:00", usuario=criar_paciente(c), prof="terceiro", tipo="tipo60")
    assert r.status_code == 409
    assert db.query(RegistroAuditoria).filter(RegistroAuditoria.acao == "sala.alocar").count() == 2
