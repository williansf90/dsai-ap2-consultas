"""Relatórios financeiros (SPEC/2026-11-28-relatorios-financeiros.md)."""
import json

import pytest

from app.atendimento.models import recepcao_unidade
from app.convenios.models import Pagamento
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

INICIO, FIM = "2026-10-01", "2026-10-31"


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


def pagamento(db, consulta, *, forma="pix", status="pago", valor=25000,
              criado="2026-10-05 08:00", pago=None, estornado=None) -> Pagamento:
    registro = Pagamento(
        consulta_id=consulta.id, forma=forma, status=status, valor_centavos=valor,
        criado_em=local(criado), pago_em=local(pago) if pago else None,
        estornado_em=local(estornado) if estornado else None,
    )
    db.add(registro)
    db.commit()
    return registro


def consulta(db, c, profissional="prof_a", unidade="centro", inicio="2026-10-12 09:00"):
    return criar_consulta(db, c["paciente"], c[profissional], c[unidade], c["tipo"], local(inicio))


def financeiro(client, usuario, **params):
    qs = {"data_inicio": INICIO, "data_fim": FIM, **params}
    return client.get("/api/relatorios/financeiro", params=qs, headers=auth(usuario))


# ---------- cálculos ----------

def test_recebido_pendente_estornado_e_liquida(client, db, c):
    pagamento(db, consulta(db, c), forma="pix", status="pago", valor=25000, pago="2026-10-12 10:00")
    pagamento(db, consulta(db, c, inicio="2026-10-12 10:00"), forma="dinheiro", status="pendente",
              valor=30000, criado="2026-10-12 09:00")
    # pago em 10-05 e estornado em 10-12: o recebimento conta no período (pago_em), mesmo
    # com o status mutado para estornado — e a devolução também entra no período.
    pagamento(db, consulta(db, c, inicio="2026-10-12 11:00"), forma="cartao", status="estornado",
              valor=15000, pago="2026-10-05 09:00", estornado="2026-10-12 11:30")
    corpo = financeiro(client, c["admin"]).json()["indicadores"]
    assert corpo["recebido_centavos"] == 40000  # 25000 + 15000 (recebido mesmo estornado depois)
    assert corpo["pendente_centavos"] == 30000  # pendente não é receita
    assert corpo["estornado_centavos"] == 15000
    assert corpo["receita_liquida_centavos"] == 25000  # recebido − estornado
    assert (corpo["pagos"], corpo["pendentes"], corpo["estornados"]) == (2, 1, 1)


def test_datas_fora_do_periodo_ficam_de_fora(client, db, c):
    pagamento(db, consulta(db, c), status="pago", pago="2026-09-30 23:00")  # antes
    pagamento(db, consulta(db, c, inicio="2026-10-12 10:00"), status="pago", pago="2026-11-01 00:00")  # depois
    pagamento(db, consulta(db, c, inicio="2026-10-12 11:00"), status="pendente", criado="2026-11-01 09:00")
    # estornado fora do período: a devolução fica de fora, mas o recebimento (pago_em em
    # outubro) permanece no período do pagamento.
    pagamento(db, consulta(db, c, inicio="2026-10-12 12:00"), status="estornado",
              pago="2026-10-05 09:00", estornado="2026-11-02 09:00")
    corpo = financeiro(client, c["admin"]).json()["indicadores"]
    assert corpo["recebido_centavos"] == 25000 and corpo["pagos"] == 1
    assert corpo["pendente_centavos"] == 0 and corpo["estornado_centavos"] == 0
    assert corpo["receita_liquida_centavos"] == 25000


def test_limites_do_periodo_inclusivos(client, db, c):
    pagamento(db, consulta(db, c), status="pago", pago="2026-10-01 00:00")
    pagamento(db, consulta(db, c, inicio="2026-10-12 10:00"), status="pago", pago="2026-10-31 23:59")
    corpo = financeiro(client, c["admin"]).json()["indicadores"]
    assert corpo["recebido_centavos"] == 50000 and corpo["pagos"] == 2


# ---------- agrupamentos ----------

def test_agrupamentos_por_forma_unidade_e_profissional(client, db, c):
    pagamento(db, consulta(db, c), forma="pix", status="pago", valor=25000, pago="2026-10-12 10:00")
    pagamento(db, consulta(db, c, inicio="2026-10-12 10:00"), forma="dinheiro", status="pago",
              valor=10000, pago="2026-10-12 10:30")
    pagamento(db, consulta(db, c, profissional="prof_b", unidade="sul", inicio="2026-10-12 11:00"),
              forma="cartao", status="pago", valor=40000, pago="2026-10-12 11:30")
    # pendente não aparece nos agrupamentos (que refletem recebidos)
    pagamento(db, consulta(db, c, inicio="2026-10-12 12:00"), forma="pix", status="pendente",
              valor=99999, criado="2026-10-12 11:00")
    corpo = financeiro(client, c["admin"]).json()
    assert corpo["por_forma"] == [{"forma": "cartao", "valor_centavos": 40000},
                                  {"forma": "pix", "valor_centavos": 25000},
                                  {"forma": "dinheiro", "valor_centavos": 10000}]
    assert corpo["por_unidade"] == [{"unidade_id": c["centro"].id, "nome": "Unidade Centro", "valor_centavos": 35000},
                                    {"unidade_id": c["sul"].id, "nome": "Unidade Sul", "valor_centavos": 40000}]
    assert corpo["por_profissional"] == [{"profissional_id": c["prof_a"].id, "nome": "Dr. João Souza", "valor_centavos": 35000},
                                         {"profissional_id": c["prof_b"].id, "nome": "Dra. Sul", "valor_centavos": 40000}]


def test_evolucao_diaria_cobre_o_periodo_inteiro(client, db, c):
    pagamento(db, consulta(db, c), status="pago", valor=25000, pago="2026-10-12 10:00")
    pagamento(db, consulta(db, c, inicio="2026-10-12 10:00"), status="pago", valor=10000, pago="2026-10-13 09:00")
    pagamento(db, consulta(db, c, inicio="2026-10-12 11:00"), status="estornado", valor=15000,
              pago="2026-10-12 10:30", estornado="2026-10-12 11:30")
    por_dia = financeiro(client, c["admin"]).json()["por_dia"]
    assert len(por_dia) == 31  # outubro inteiro, dias sem movimento zerados
    assert por_dia[0]["data"] == "2026-10-01" and por_dia[0]["recebido_centavos"] == 0
    dia12 = next(d for d in por_dia if d["data"] == "2026-10-12")
    # o estornado também foi pago em 10-12: entra no recebido e no estornado do mesmo dia
    assert dia12 == {"data": "2026-10-12", "recebido_centavos": 40000, "estornado_centavos": 15000}
    dia13 = next(d for d in por_dia if d["data"] == "2026-10-13")
    assert dia13["recebido_centavos"] == 10000 and dia13["estornado_centavos"] == 0


# ---------- estornos (SPEC: RF1/RF2) ----------

def test_pago_e_estornado_no_mesmo_periodo_liquida_zero(client, db, c):
    """R$ 100 pagos e estornados dentro do mesmo período: líquida deve ser R$ 0."""
    pagamento(db, consulta(db, c), status="estornado", valor=10000,
              pago="2026-10-12 10:00", estornado="2026-10-12 11:00")
    corpo = financeiro(client, c["admin"]).json()["indicadores"]
    assert corpo["recebido_centavos"] == 10000  # o recebimento não pode sumir
    assert corpo["estornado_centavos"] == 10000
    assert corpo["receita_liquida_centavos"] == 0  # entra e sai no mesmo período


def test_pago_em_periodo_anterior_estornado_no_atual_registra_devolucao(client, db, c):
    """R$ 100 pagos em setembro e estornados em outubro: o período atual registra o estorno."""
    pagamento(db, consulta(db, c), status="estornado", valor=10000,
              pago="2026-09-12 10:00", estornado="2026-10-12 11:00")
    setembro = client.get("/api/relatorios/financeiro", params={
        "data_inicio": "2026-09-01", "data_fim": "2026-09-30",
    }, headers=auth(c["admin"])).json()["indicadores"]
    assert setembro["recebido_centavos"] == 10000  # dinheiro entrou em setembro
    assert setembro["estornado_centavos"] == 0
    assert setembro["receita_liquida_centavos"] == 10000
    outubro = financeiro(client, c["admin"]).json()["indicadores"]
    assert outubro["recebido_centavos"] == 0  # nada foi recebido em outubro
    assert outubro["estornado_centavos"] == 10000  # fluxo atual registra a devolução
    assert outubro["receita_liquida_centavos"] == -10000


def test_estorno_de_pendente_nao_gera_saida_de_caixa(client, db, c):
    """Pendente cancelado vira estornado com pago_em nulo: não é recebido nem saída."""
    pagamento(db, consulta(db, c), status="estornado", valor=10000,
              criado="2026-10-10 09:00", pago=None, estornado="2026-10-12 11:00")
    corpo = financeiro(client, c["admin"]).json()["indicadores"]
    assert corpo["recebido_centavos"] == 0
    assert corpo["pendente_centavos"] == 0
    assert corpo["estornado_centavos"] == 0  # nunca houve dinheiro para devolver
    assert corpo["receita_liquida_centavos"] == 0


# ---------- filtros e isolamento ----------

def test_filtro_por_profissional(client, db, c):
    pagamento(db, consulta(db, c), status="pago", valor=25000, pago="2026-10-12 10:00")
    pagamento(db, consulta(db, c, profissional="prof_b", unidade="sul", inicio="2026-10-12 11:00"),
              status="pago", valor=40000, pago="2026-10-12 11:30")
    corpo = financeiro(client, c["admin"], profissional_id=c["prof_a"].id).json()
    assert corpo["indicadores"]["recebido_centavos"] == 25000
    assert len(corpo["por_profissional"]) == 1
    assert financeiro(client, c["admin"], profissional_id=999999).status_code == 404


def test_isolamento_por_unidade_da_recepcao(client, db, c):
    db.execute(recepcao_unidade.insert().values(usuario_id=c["recepcao"].id, unidade_id=c["centro"].id))
    db.commit()
    pagamento(db, consulta(db, c), status="pago", valor=25000, pago="2026-10-12 10:00")
    pagamento(db, consulta(db, c, profissional="prof_b", unidade="sul", inicio="2026-10-12 11:00"),
              status="pago", valor=40000, pago="2026-10-12 11:30")
    # admin sem unidade: todas; admin com unidade: uma
    assert financeiro(client, c["admin"]).json()["indicadores"]["recebido_centavos"] == 65000
    assert financeiro(client, c["admin"], unidade_id=c["sul"].id).json()["indicadores"]["recebido_centavos"] == 40000
    # recepção: unidade obrigatória e apenas vinculada
    assert financeiro(client, c["recepcao"]).status_code == 422
    corpo = financeiro(client, c["recepcao"], unidade_id=c["centro"].id).json()
    assert corpo["indicadores"]["recebido_centavos"] == 25000
    assert [u["unidade_id"] for u in corpo["por_unidade"]] == [c["centro"].id]
    assert financeiro(client, c["recepcao"], unidade_id=c["sul"].id).status_code == 403


# ---------- permissões e privacidade ----------

def test_perfis_sem_acesso_e_sem_autenticacao(client, c):
    assert financeiro(client, c["paciente"], unidade_id=c["centro"].id).status_code == 403
    assert financeiro(client, c["prof_usuario"], unidade_id=c["centro"].id).status_code == 403
    r = client.get(f"/api/relatorios/financeiro?data_inicio={INICIO}&data_fim={FIM}")
    assert r.status_code == 401


def test_resposta_nao_expoe_dados_de_pacientes(client, db, c):
    pagamento(db, consulta(db, c), status="pago", pago="2026-10-12 10:00")
    bruto = financeiro(client, c["admin"]).json()
    assert "Maria" not in json.dumps(bruto, ensure_ascii=False)
    assert "paciente" not in json.dumps(bruto, ensure_ascii=False)
