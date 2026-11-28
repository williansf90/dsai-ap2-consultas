"""Relatórios e indicadores de gestão: cálculos, filtros, permissões e agregações."""
import pytest

from app.atendimento.models import recepcao_unidade
from apoio import (
    auth,
    criar_consulta,
    criar_especialidade,
    criar_profissional,
    criar_unidade,
    criar_usuario,
    local,
)

INICIO = "2026-10-12"  # segunda-feira
FIM = "2026-10-18"


@pytest.fixture
def cenario(db):
    """Duas unidades, dois profissionais e consultas de vários status no período 12–18/10.

    As consultas são criadas "hoje" (criado_em = relógio do banco), fora do período:
    se o relatório considerasse a data de cadastro, não contaria nenhuma.
    """
    centro = criar_unidade(db, nome="Unidade Centro")
    sul = criar_unidade(db, nome="Unidade Sul")
    esp = criar_especialidade(db, tipos=(("Consulta", 30, 25000),))
    prof_a = criar_profissional(db, nome="Dr. André Alfa", especialidades=[esp], unidades=[centro])
    prof_b = criar_profissional(db, nome="Dra. Bia Beta", especialidades=[esp], unidades=[centro, sul])
    paciente = criar_usuario(db, nome="Maria Paciente")
    tipo = esp.tipos[0]
    criar_consulta(db, paciente, prof_a, centro, tipo, local(f"{INICIO} 09:00"), status="realizada")
    criar_consulta(db, paciente, prof_a, centro, tipo, local(f"{INICIO} 10:00"), status="faltou")
    criar_consulta(db, paciente, prof_b, centro, tipo, local("2026-10-13 09:00"), status="cancelada_paciente")
    criar_consulta(db, paciente, prof_b, centro, tipo, local("2026-10-14 09:00"), status="marcada")
    criar_consulta(db, paciente, prof_b, sul, tipo, local("2026-10-15 09:00"), status="realizada")
    criar_consulta(db, paciente, prof_b, centro, tipo, local("2026-10-18 18:00"), status="realizada")
    criar_consulta(db, paciente, prof_a, centro, tipo, local("2026-10-19 09:00"), status="realizada")  # fora
    admin = criar_usuario(db, "admin")
    recepcao = criar_usuario(db, "recepcao")
    db.execute(recepcao_unidade.insert().values(usuario_id=recepcao.id, unidade_id=centro.id))
    db.commit()
    return {"centro": centro, "sul": sul, "prof_a": prof_a, "prof_b": prof_b,
            "admin": admin, "recepcao": recepcao, "paciente": paciente}


def indicadores(client, usuario, unidade_id=None, profissional_id=None, inicio=INICIO, fim=FIM):
    params = {"data_inicio": inicio, "data_fim": fim}
    if unidade_id is not None:
        params["unidade_id"] = unidade_id
    if profissional_id is not None:
        params["profissional_id"] = profissional_id
    return client.get("/api/relatorios/indicadores", params=params, headers=auth(usuario))


# ---------- cálculos e filtros ----------

def test_indicadores_usam_a_data_da_consulta_e_nao_a_do_cadastro(client, cenario):
    """Criadas fora do período, todas as consultas do período entram nos totais."""
    r = indicadores(client, cenario["admin"])
    assert r.status_code == 200, r.text
    ind = r.json()["indicadores"]
    assert ind == {
        "total": 6, "realizadas": 3, "agendadas": 1, "canceladas": 1, "faltas": 1,
        "taxa_comparecimento": 75.0, "taxa_cancelamento": 16.7,
    }


def test_filtro_por_unidade(client, cenario):
    r = indicadores(client, cenario["admin"], unidade_id=cenario["centro"].id)
    assert r.status_code == 200, r.text
    ind = r.json()["indicadores"]
    assert ind["total"] == 5
    assert ind["realizadas"] == 2 and ind["agendadas"] == 1
    assert ind["canceladas"] == 1 and ind["faltas"] == 1
    assert ind["taxa_comparecimento"] == pytest.approx(66.7)
    assert ind["taxa_cancelamento"] == 20.0


def test_filtro_por_profissional(client, cenario):
    r = indicadores(client, cenario["admin"], profissional_id=cenario["prof_b"].id)
    assert r.status_code == 200, r.text
    ind = r.json()["indicadores"]
    assert ind == {
        "total": 4, "realizadas": 2, "agendadas": 1, "canceladas": 1, "faltas": 0,
        "taxa_comparecimento": 100.0, "taxa_cancelamento": 25.0,
    }


def test_filtro_combinado_de_unidade_e_profissional(client, cenario):
    r = indicadores(client, cenario["admin"], unidade_id=cenario["centro"].id,
                    profissional_id=cenario["prof_a"].id)
    assert r.status_code == 200, r.text
    assert r.json()["indicadores"]["total"] == 2


def test_evolucao_diaria_cobre_o_periodo_inteiro_com_dias_zerados(client, cenario):
    r = indicadores(client, cenario["admin"])
    por_dia = r.json()["por_dia"]
    assert [d["data"] for d in por_dia] == [
        "2026-10-12", "2026-10-13", "2026-10-14", "2026-10-15", "2026-10-16", "2026-10-17", "2026-10-18",
    ]
    primeiro = por_dia[0]
    assert primeiro["total"] == 2 and primeiro["realizadas"] == 1 and primeiro["faltas"] == 1
    assert por_dia[1] == {"data": "2026-10-13", "total": 1, "realizadas": 0, "agendadas": 0, "canceladas": 1, "faltas": 0}
    assert por_dia[2]["agendadas"] == 1  # 2026-10-14, consulta marcada
    assert por_dia[3] == {"data": "2026-10-15", "total": 1, "realizadas": 1, "agendadas": 0, "canceladas": 0, "faltas": 0}
    assert por_dia[4] == {"data": "2026-10-16", "total": 0, "realizadas": 0, "agendadas": 0, "canceladas": 0, "faltas": 0}
    assert por_dia[6] == {"data": "2026-10-18", "total": 1, "realizadas": 1, "agendadas": 0, "canceladas": 0, "faltas": 0}


def test_resumo_por_profissional_sem_dados_de_pacientes(client, cenario):
    r = indicadores(client, cenario["admin"])
    por_profissional = r.json()["por_profissional"]
    assert por_profissional == [
        {"profissional_id": cenario["prof_a"].id, "nome": "Dr. André Alfa",
         "total": 2, "realizadas": 1, "canceladas": 0, "faltas": 1},
        {"profissional_id": cenario["prof_b"].id, "nome": "Dra. Bia Beta",
         "total": 4, "realizadas": 2, "canceladas": 1, "faltas": 0},
    ]
    assert "paciente" not in r.text


def test_periodo_sem_consultas_devolve_zeros_e_taxas_nulas(client, cenario):
    r = indicadores(client, cenario["admin"], inicio="2026-11-01", fim="2026-11-07")
    assert r.status_code == 200, r.text
    ind = r.json()["indicadores"]
    assert ind["total"] == 0 and ind["taxa_comparecimento"] is None and ind["taxa_cancelamento"] is None
    assert r.json()["por_profissional"] == []


def test_periodo_invalido_devolve_422(client, cenario):
    r = indicadores(client, cenario["admin"], inicio=FIM, fim=INICIO)
    assert r.status_code == 422
    assert "data inicial" in r.json()["detail"]


def test_unidade_e_profissional_inexistentes_devolvem_404(client, cenario):
    assert indicadores(client, cenario["admin"], unidade_id=999999).status_code == 404
    assert indicadores(client, cenario["admin"], profissional_id=999999).status_code == 404


# ---------- permissões ----------

def test_recepcao_consulta_unidade_vinculada(client, cenario):
    r = indicadores(client, cenario["recepcao"], unidade_id=cenario["centro"].id)
    assert r.status_code == 200, r.text
    assert r.json()["indicadores"]["total"] == 5


def test_recepcao_nao_acessa_unidade_nao_vinculada(client, cenario):
    r = indicadores(client, cenario["recepcao"], unidade_id=cenario["sul"].id)
    assert r.status_code == 403
    assert "acesso" in r.json()["detail"]


def test_recepcao_sem_unidade_devolve_422(client, cenario):
    assert indicadores(client, cenario["recepcao"]).status_code == 422


def test_recepcao_sem_vinculo_nao_acessa_nenhuma_unidade(client, db, cenario):
    solta = criar_usuario(db, "recepcao")
    assert indicadores(client, solta, unidade_id=cenario["centro"].id).status_code == 403


@pytest.mark.parametrize("chave", ["profissional", "paciente"])
def test_profissional_e_paciente_nao_tem_acesso(client, db, cenario, chave):
    usuario = criar_usuario(db, chave) if chave == "profissional" else cenario["paciente"]
    assert indicadores(client, usuario, unidade_id=cenario["centro"].id).status_code == 403


def test_sem_autenticacao_devolve_401(client, cenario):
    params = {"data_inicio": INICIO, "data_fim": FIM, "unidade_id": cenario["centro"].id}
    assert client.get("/api/relatorios/indicadores", params=params).status_code == 401


# ---------- filtros de profissionais ----------

def profissionais(client, usuario, unidade_id=None):
    params = {"unidade_id": unidade_id} if unidade_id is not None else {}
    return client.get("/api/relatorios/profissionais", params=params, headers=auth(usuario))


def test_profissionais_do_filtro_seguem_a_unidade(client, cenario):
    r = profissionais(client, cenario["admin"])
    assert [p["nome"] for p in r.json()] == ["Dr. André Alfa", "Dra. Bia Beta"]
    r = profissionais(client, cenario["admin"], unidade_id=cenario["sul"].id)
    assert [p["nome"] for p in r.json()] == ["Dra. Bia Beta"]


def test_profissionais_do_filtro_respeitam_o_acesso_da_recepcao(client, cenario):
    r = profissionais(client, cenario["recepcao"], unidade_id=cenario["centro"].id)
    assert r.status_code == 200
    assert profissionais(client, cenario["recepcao"], unidade_id=cenario["sul"].id).status_code == 403
    assert profissionais(client, cenario["recepcao"]).status_code == 422
