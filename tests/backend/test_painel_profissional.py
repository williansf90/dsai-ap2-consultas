"""Painel do profissional: cálculos, janela de 30 dias, anonimato e permissões."""
import pytest

from app.avaliacoes.models import Avaliacao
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

HOJE = "2026-11-20"  # Relogio: janela = 2026-10-22 .. 2026-11-20


@pytest.fixture
def c(db):
    Relogio.atual = local(f"{HOJE} 08:00")
    centro = criar_unidade(db)
    esp = criar_especialidade(db, tipos=(("Consulta", 30, 25000),))
    prof_usuario = criar_usuario(db, "profissional", nome="Dr. João Souza")
    prof = criar_profissional(db, especialidades=[esp], unidades=[centro], usuario=prof_usuario)
    paciente = criar_usuario(db, nome="Maria Paciente")
    tipo = esp.tipos[0]
    # dentro da janela
    realizada_1 = criar_consulta(db, paciente, prof, centro, tipo, local("2026-11-05 09:00"), status="realizada")
    realizada_2 = criar_consulta(db, paciente, prof, centro, tipo, local("2026-11-06 09:00"), status="realizada")
    criar_consulta(db, paciente, prof, centro, tipo, local("2026-11-07 09:00"), status="faltou")
    criar_consulta(db, paciente, prof, centro, tipo, local("2026-11-08 09:00"), status="cancelada_paciente")
    criar_consulta(db, paciente, prof, centro, tipo, local("2026-11-09 09:00"), status="marcada")
    criar_consulta(db, paciente, prof, centro, tipo, local("2026-11-10 09:00"), status="cancelada_clinica")
    # fora da janela (não contam nos indicadores)
    antiga = criar_consulta(db, paciente, prof, centro, tipo, local("2026-10-01 09:00"), status="realizada")
    criar_consulta(db, paciente, prof, centro, tipo, local("2026-11-21 09:00"), status="realizada")
    # avaliações: 2 na janela, 1 antiga (fora dos indicadores, mas "recente" na lista)
    db.add_all([
        Avaliacao(consulta_id=realizada_1.id, nota=5, comentario="Ótimo atendimento.",
                  criado_em=local("2026-11-06 12:00")),
        Avaliacao(consulta_id=realizada_2.id, nota=4, comentario="Muito atencioso.",
                  criado_em=local("2026-11-07 10:00")),
        Avaliacao(consulta_id=antiga.id, nota=2, comentario=None, criado_em=local("2026-10-02 09:00")),
    ])
    # outro profissional com dados no período: não pode vazar
    outro_usuario = criar_usuario(db, "profissional", nome="Dra. Bia Beta")
    outro = criar_profissional(db, especialidades=[esp], unidades=[centro], usuario=outro_usuario)
    criar_consulta(db, paciente, outro, centro, tipo, local("2026-11-05 10:00"), status="realizada")
    db.commit()
    return {"prof": prof, "prof_usuario": prof_usuario, "outro": outro,
            "outro_usuario": outro_usuario, "paciente": paciente, "centro": centro, "tipo": tipo}


def painel(client, usuario):
    return client.get("/api/painel-profissional", headers=auth(usuario))


# ---------- cálculos ----------

def test_indicadores_dos_ultimos_30_dias(client, c):
    r = painel(client, c["prof_usuario"])
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["nome"] == "Dr. João Souza"
    assert corpo["indicadores"] == {
        "total": 6, "realizadas": 2, "canceladas": 2, "faltas": 1,
        "taxa_comparecimento": 66.7, "nota_media": 4.5, "total_avaliacoes": 2,
    }


def test_evolucao_diaria_cobre_30_dias_so_com_realizadas(client, c):
    r = painel(client, c["prof_usuario"])
    por_dia = r.json()["por_dia"]
    assert len(por_dia) == 30
    assert por_dia[0]["data"] == "2026-10-22"
    assert por_dia[-1]["data"] == "2026-11-20"
    realizadas = {d["data"]: d["realizadas"] for d in por_dia}
    assert realizadas["2026-11-05"] == 1 and realizadas["2026-11-06"] == 1
    assert realizadas["2026-11-07"] == 0 and realizadas["2026-10-22"] == 0
    assert sum(realizadas.values()) == 2


def test_profissional_sem_consultas_ou_avaliacoes(client, db, c):
    vazio_usuario = criar_usuario(db, "profissional", nome="Dr. Sem Dados")
    criar_profissional(db, especialidades=[], unidades=[], usuario=vazio_usuario)
    r = painel(client, vazio_usuario)
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["indicadores"] == {
        "total": 0, "realizadas": 0, "canceladas": 0, "faltas": 0,
        "taxa_comparecimento": None, "nota_media": None, "total_avaliacoes": 0,
    }
    assert all(d["realizadas"] == 0 for d in corpo["por_dia"])
    assert corpo["avaliacoes_recentes"] == []


def test_avaliacoes_recentes_sao_anonimas_e_ordenadas(client, c):
    r = painel(client, c["prof_usuario"])
    recentes = r.json()["avaliacoes_recentes"]
    assert [a["nota"] for a in recentes] == [4, 5, 2]  # mais recentes primeiro
    assert recentes[0]["comentario"] == "Muito atencioso."
    for avaliacao in recentes:
        assert set(avaliacao) == {"id", "nota", "comentario", "criado_em"}  # sem paciente/consulta


def test_no_maximo_cinco_avaliacoes_recentes(client, db, c):
    for i in range(4):
        consulta = criar_consulta(db, c["paciente"], c["prof"], c["centro"], c["tipo"],
                                  local("2026-11-1%d 09:00" % (i + 1)), status="realizada")
        db.add(Avaliacao(consulta_id=consulta.id, nota=3, criado_em=local(f"2026-11-1{i + 1} 10:00")))
    db.commit()
    r = painel(client, c["prof_usuario"])
    assert len(r.json()["avaliacoes_recentes"]) == 5


# ---------- segurança ----------

def test_profissional_nao_ve_dados_de_outro_nem_por_parametro(client, c):
    r = painel(client, c["prof_usuario"])
    assert r.json()["indicadores"]["total"] == 6  # consultas da Dra. Bia não vazam
    # profissional_id na query é ignorado: os dados continuam sendo os da sessão
    r = client.get(f"/api/painel-profissional?profissional_id={c['outro'].id}", headers=auth(c["prof_usuario"]))
    assert r.status_code == 200
    assert r.json()["nome"] == "Dr. João Souza"
    assert r.json()["indicadores"]["total"] == 6


@pytest.mark.parametrize("perfil", ["admin", "recepcao", "paciente"])
def test_outros_perfis_nao_acessam_o_painel(client, db, c, perfil):
    usuario = c["paciente"] if perfil == "paciente" else criar_usuario(db, perfil)
    assert painel(client, usuario).status_code == 403


def test_sem_autenticacao_devolve_401(client):
    assert client.get("/api/painel-profissional").status_code == 401


def test_profissional_sem_cadastro_devolve_404(client, db, c):
    solto = criar_usuario(db, "profissional")  # sem linha em profissionais
    assert painel(client, solto).status_code == 404
