"""Testes de backend — termos de consentimento e aceite eletrônico.

Cobre os critérios de aceitação 1–16 da SPEC:
cadastro, versionamento imutável, disponibilização com token, leitura pública,
aceite/recusa com uso único, expiração preguiçosa, pendente duplicado (409),
isolamento de paciente e de unidade, vínculo paciente↔unidade via Consulta,
PDF do termo aceito e auditoria dos 8 eventos.
"""
import hashlib
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.auditoria.models import RegistroAuditoria
from app.core.tempo import Relogio
from app.main import _TokenPathRedactFilter
from app.termos_consentimento.models import (
    SolicitacaoAceite,
    TermoConsentimento,
    VersaoTermoConsentimento,
)
from apoio import (
    auth,
    criar_consulta,
    criar_especialidade,
    criar_profissional,
    criar_unidade,
    criar_usuario,
    local,
)


@pytest.fixture
def c(db):
    """Cenário: admin, recepção (vinculada ao Centro), profissional (vinculado ao
    Centro), paciente com consulta no Centro, outro paciente sem consulta no Centro,
    unidade Centro e unidade Outra."""
    Relogio.atual = local("2026-11-20 08:00")
    centro = criar_unidade(db, nome="Centro")
    outra = criar_unidade(db, nome="Outra")

    admin = criar_usuario(db, "admin", nome="Admin", email="admin@teste.com", cpf="10000000000")
    recepcao = criar_usuario(db, "recepcao", nome="Recepcao", email="recep@teste.com", cpf="20000000000")
    prof_user = criar_usuario(db, "profissional", nome="Profissional", email="prof@teste.com", cpf="30000000000")
    profissional = criar_profissional(db, unidades=[centro], usuario=prof_user)

    # vincula recepção ao Centro (tabela recepcao_unidade)
    from app.atendimento.models import recepcao_unidade
    db.execute(
        recepcao_unidade.insert().values(usuario_id=recepcao.id, unidade_id=centro.id)
    )
    db.commit()

    paciente = criar_usuario(db, "paciente", nome="Maria", email="maria@teste.com", cpf="40000000000")
    paciente2 = criar_usuario(db, "paciente", nome="Jose", email="jose@teste.com", cpf="50000000000")

    esp = criar_especialidade(db, nome="Cardio", tipos=(("Consulta", 30, 25000),))
    tipo = esp.tipos[0]
    consulta = criar_consulta(
        db, paciente, profissional, centro, tipo, local("2026-11-02 09:00"), status="realizada"
    )

    return {
        "admin": admin,
        "recepcao": recepcao,
        "profissional": profissional,
        "prof_usuario": prof_user,
        "centro": centro,
        "outra": outra,
        "paciente": paciente,
        "paciente2": paciente2,
        "consulta": consulta,
    }


# ---------- helpers de API ----------

def criar_termo_api(client, usuario, unidade_id, **override):
    dados = {
        "categoria": "consentimento",
        "unidade_id": unidade_id,
        "numero_versao": "1.0",
        "titulo": "Termo de Uso de Imagem",
        "conteudo": "Conteúdo do termo de consentimento.",
        "ativo": True,
    }
    dados.update(override)
    return client.post("/api/termos-consentimento", headers=auth(usuario), json=dados)


def disponibilizar_api(client, usuario, termo_id, paciente_id, expiracao_str):
    return client.post(
        "/api/termos-consentimento/disponibilizar",
        headers=auth(usuario),
        json={
            "termo_id": termo_id,
            "paciente_id": paciente_id,
            "data_expiracao": expiracao_str,
        },
    )


def ler_termo_api(client, token, headers=None):
    h = headers or {}
    return client.get(f"/api/termos-consentimento/aceitar/{token}", headers=h)


def aceitar_api(client, token, nome="Maria Silva", headers=None):
    h = headers or {}
    return client.post(
        f"/api/termos-consentimento/aceitar/{token}", headers=h, json={"nome_declarado": nome}
    )


def recusar_api(client, token, nome="Maria Silva", headers=None):
    h = headers or {}
    return client.post(
        f"/api/termos-consentimento/recusar/{token}", headers=h, json={"nome_declarado": nome}
    )


def registros(db, acao=None):
    consulta = select(RegistroAuditoria)
    if acao:
        consulta = consulta.where(RegistroAuditoria.acao == acao)
    return list(db.scalars(consulta))


# ---------- critério 1: cadastro de modelo ----------

def test_cadastro_de_modelo_cria_termo_e_versao(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["ativo"] is True
    assert corpo["unidade_id"] == c["centro"].id

    termo = db.get(TermoConsentimento, corpo["id"])
    assert termo is not None
    assert termo.versao_atual_id is not None
    versao = db.get(VersaoTermoConsentimento, termo.versao_atual_id)
    assert versao.numero_versao == "1.0"
    assert versao.titulo == "Termo de Uso de Imagem"

    regs = registros(db, acao="termo.criar")
    assert len(regs) == 1
    assert regs[0].entidade == "termo_consentimento"
    assert regs[0].entidade_id == termo.id
    assert regs[0].usuario_id == c["admin"].id
    assert regs[0].perfil == "admin"
    assert regs[0].unidade_id == c["centro"].id
    assert "conteudo" not in regs[0].detalhes


def test_listagem_apenas_unidades_autorizadas(client, c, db):
    criar_termo_api(client, c["admin"], c["centro"].id)
    criar_termo_api(client, c["admin"], c["outra"].id)

    # admin vê todos
    r = client.get("/api/termos-consentimento", headers=auth(c["admin"]))
    assert r.status_code == 200
    assert r.json()["total"] == 2

    # recepção vinculada ao Centro vê só o Centro
    r = client.get(f"/api/termos-consentimento?unidade_id={c['centro'].id}", headers=auth(c["recepcao"]))
    assert r.status_code == 200
    assert r.json()["total"] == 1

    # recepção tenta unidade não vinculada -> 403
    r = client.get(f"/api/termos-consentimento?unidade_id={c['outra'].id}", headers=auth(c["recepcao"]))
    assert r.status_code == 403


def test_profissional_pode_listar_e_editar_suas_unidades(client, c, db):
    criar_termo_api(client, c["prof_usuario"], c["centro"].id)
    r = client.get("/api/termos-consentimento", headers=auth(c["prof_usuario"]))
    assert r.status_code == 200
    assert r.json()["total"] == 1

    termo_id = r.json()["itens"][0]["id"]
    r = client.patch(
        f"/api/termos-consentimento/{termo_id}",
        headers=auth(c["prof_usuario"]),
        json={"titulo": "Novo Título"},
    )
    assert r.status_code == 200, r.text


def test_paciente_nao_pode_gerenciar_modelos(client, c, db):
    r = criar_termo_api(client, c["paciente"], c["centro"].id)
    assert r.status_code == 403


def test_sem_autenticacao_devolve_401(client):
    r = client.post("/api/termos-consentimento", json={})
    assert r.status_code == 401


# ---------- critério 2: edição cria nova versão imutável ----------

def test_edicao_cria_nova_versao_imutavel(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]
    v1_id = db.get(TermoConsentimento, termo_id).versao_atual_id

    r = client.patch(
        f"/api/termos-consentimento/{termo_id}",
        headers=auth(c["admin"]),
        json={"titulo": "Título Atualizado", "numero_versao": "1.1"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["versao_atual"]["numero_versao"] == "1.1"
    assert r.json()["versao_atual"]["titulo"] == "Título Atualizado"

    # versão anterior preservada no banco
    v1 = db.get(VersaoTermoConsentimento, v1_id)
    assert v1.titulo == "Termo de Uso de Imagem"
    assert v1.numero_versao == "1.0"

    # nova versão existe
    v2 = db.get(VersaoTermoConsentimento, r.json()["versao_atual_id"])
    assert v2.id != v1_id
    assert v2.titulo == "Título Atualizado"

    regs = registros(db, acao="termo.editar")
    assert len(regs) == 1
    assert regs[0].entidade == "termo_consentimento"


# ---------- critérios 3, 4: disponibilização ----------

def test_disponibilizacao_gera_token_somente_ativo(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]

    expiracao = (local("2026-11-20 08:00") + timedelta(days=7)).isoformat()
    r = disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao)
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert "token" in corpo
    assert corpo["status"] == "pendente"
    assert corpo["paciente_id"] == c["paciente"].id
    assert corpo["unidade_id"] == c["centro"].id

    # hash armazenado, token em texto claro não persiste
    sol = db.get(SolicitacaoAceite, corpo["id"])
    assert sol.token_hash != corpo["token"]
    assert sol.token_hash == hashlib.sha256(corpo["token"].encode()).hexdigest()

    regs = registros(db, acao="termo.disponibilizar")
    assert len(regs) == 1
    assert regs[0].entidade == "solicitacao_aceite"


def test_nao_disponibiliza_termo_inativo(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id, ativo=False)
    termo_id = r.json()["id"]
    expiracao = (local("2026-11-20 08:00") + timedelta(days=7)).isoformat()
    r = disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao)
    assert r.status_code == 422, r.text


def test_nao_disponibiliza_paciente_sem_consulta_na_unidade(client, c, db):
    # paciente2 não tem consulta no Centro
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]
    expiracao = (local("2026-11-20 08:00") + timedelta(days=7)).isoformat()
    r = disponibilizar_api(client, c["admin"], termo_id, c["paciente2"].id, expiracao)
    assert r.status_code == 422, r.text


def test_disponibilizacao_respeita_isolamento_unidade(client, c, db):
    r = criar_termo_api(client, c["admin"], c["outra"].id)
    termo_id = r.json()["id"]
    expiracao = (local("2026-11-20 08:00") + timedelta(days=7)).isoformat()
    # recepção só vinculada ao Centro, não à Outra
    r = disponibilizar_api(client, c["recepcao"], termo_id, c["paciente"].id, expiracao)
    assert r.status_code == 403


# ---------- critérios 5, 6, 7: leitura, aceite, recusa ----------

def test_leitura_publica_por_token_sem_autenticacao(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    expiracao = (local("2026-11-20 08:00") + timedelta(days=7)).isoformat()
    r = disponibilizar_api(client, c["admin"], r.json()["id"], c["paciente"].id, expiracao)
    token = r.json()["token"]

    r = ler_termo_api(client, token)
    assert r.status_code == 200, r.text
    assert r.json()["titulo"] == "Termo de Uso de Imagem"
    assert r.json()["conteudo"] == "Conteúdo do termo de consentimento."
    assert r.json()["status"] == "pendente"


def test_token_invalido_devolve_404(client):
    r = ler_termo_api(client, "token-inexistente")
    assert r.status_code == 404


def test_leitura_publica_token_expirado_devolve_404(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    r = disponibilizar_api(client, c["admin"], r.json()["id"], c["paciente"].id,
                           (local("2026-11-20 08:00") + timedelta(days=7)).isoformat())
    token = r.json()["token"]

    Relogio.atual = local("2026-11-28 08:00")  # expirou

    r = ler_termo_api(client, token)
    assert r.status_code == 404, r.text


def test_aceitar_token_invalido_devolve_404(client):
    r = aceitar_api(client, "token-inexistente", nome="Maria Silva")
    assert r.status_code == 404, r.text


def test_recusar_token_invalido_devolve_404(client):
    r = recusar_api(client, "token-inexistente", nome="Maria Silva")
    assert r.status_code == 404, r.text


def test_disponibilizar_expira_pendente_vencido_antes_de_criar_novo(client, c, db):
    """disponibilizar expira solicitação pendente vencida antes de criar nova (critério 1)."""
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]
    expiracao_passada = (local("2026-11-20 08:00") + timedelta(days=1)).isoformat()

    r1 = disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao_passada)
    assert r1.status_code == 201, r1.text
    id1 = r1.json()["id"]

    # avança além da expiração da primeira
    Relogio.atual = local("2026-11-22 08:00")

    # novo link para mesmo paciente e versão: disponibilizar deve expirar o vencido e criar novo
    expiracao_nova = (local("2026-11-22 08:00") + timedelta(days=7)).isoformat()
    r2 = disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao_nova)
    assert r2.status_code == 201, r2.text
    assert r2.json()["id"] != id1

    # primeira solicitação agora está expirada e registra termo.expirar
    sol1 = db.get(SolicitacaoAceite, id1)
    assert sol1.status == "expirado"
    regs = registros(db, acao="termo.expirar")
    assert len(regs) == 1
    assert regs[0].usuario_id is None
    assert regs[0].perfil == "sistema"


def test_pendente_valido_bloqueia_nova_disponibilizacao(client, c, db):
    """Pendente válido (não vencido) ainda retorna 409 (critério 9)."""
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]
    expiracao_futura = (local("2026-11-20 08:00") + timedelta(days=30)).isoformat()

    disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao_futura)
    r = disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao_futura)
    assert r.status_code == 409, r.text


def test_aceite_atualiza_status_e_data_resposta(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    r = disponibilizar_api(client, c["admin"], r.json()["id"], c["paciente"].id,
                           (local("2026-11-20 08:00") + timedelta(days=7)).isoformat())
    token = r.json()["token"]

    r = aceitar_api(client, token, nome="Maria Silva", headers=auth(c["paciente"]))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "aceito"
    assert r.json()["nome_declarado"] == "Maria Silva"
    assert r.json()["data_resposta"] is not None

    sol = db.get(SolicitacaoAceite, r.json()["id"])
    assert sol.status == "aceito"
    assert sol.data_resposta is not None

    regs = registros(db, acao="termo.aceitar")
    assert len(regs) == 1
    assert regs[0].entidade == "solicitacao_aceite"
    assert regs[0].usuario_id == c["paciente"].id


def test_recusa_atualiza_status(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    r = disponibilizar_api(client, c["admin"], r.json()["id"], c["paciente"].id,
                           (local("2026-11-20 08:00") + timedelta(days=7)).isoformat())
    token = r.json()["token"]

    r = recusar_api(client, token, nome="Maria Silva", headers=auth(c["paciente"]))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "recusado"

    regs = registros(db, acao="termo.recusar")
    assert len(regs) == 1


# ---------- critério 6: uso único do token ----------

def test_token_nao_pode_ser_reutilizado_apos_aceite(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    r = disponibilizar_api(client, c["admin"], r.json()["id"], c["paciente"].id,
                           (local("2026-11-20 08:00") + timedelta(days=7)).isoformat())
    token = r.json()["token"]

    aceitar_api(client, token, nome="Maria Silva", headers=auth(c["paciente"]))

    r = aceitar_api(client, token, nome="Maria Silva", headers=auth(c["paciente"]))
    assert r.status_code == 409, r.text


# ---------- critério 8: expiração ----------

def test_link_expirado_devolve_404_em_acao(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    r = disponibilizar_api(client, c["admin"], r.json()["id"], c["paciente"].id,
                           (local("2026-11-20 08:00") + timedelta(days=7)).isoformat())
    token = r.json()["token"]

    # avança o relógio além da expiração
    Relogio.atual = local("2026-11-28 08:00")

    r = aceitar_api(client, token, nome="Maria Silva", headers=auth(c["paciente"]))
    assert r.status_code == 404, r.text

    # status no banco é expirado
    hash_token = hashlib.sha256(token.encode()).hexdigest()
    sol = db.scalar(select(SolicitacaoAceite).where(SolicitacaoAceite.token_hash == hash_token))
    assert sol.status == "expirado"

    regs = registros(db, acao="termo.expirar")
    assert len(regs) == 1


def test_expiracao_registra_uma_unica_vez(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    r = disponibilizar_api(client, c["admin"], r.json()["id"], c["paciente"].id,
                           (local("2026-11-20 08:00") + timedelta(days=7)).isoformat())
    token = r.json()["token"]

    Relogio.atual = local("2026-11-28 08:00")
    aceitar_api(client, token, nome="Maria Silva", headers=auth(c["paciente"]))  # expiram + 404
    aceitar_api(client, token, nome="Maria Silva", headers=auth(c["paciente"]))  # já expirado, ainda 404

    regs = registros(db, acao="termo.expirar")
    assert len(regs) == 1  # apenas uma expiração registrada


def test_novo_link_apos_expiracao(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]
    expiracao = (local("2026-11-20 08:00") + timedelta(days=7)).isoformat()

    r1 = disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao)
    token1 = r1.json()["token"]

    Relogio.atual = local("2026-11-28 08:00")  # expira

    # novo link para o mesmo paciente e versão (disponibilizar expira o vencido)
    r2 = disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id,
                            (local("2026-11-28 08:00") + timedelta(days=7)).isoformat())
    assert r2.status_code == 201, r2.text
    assert r2.json()["id"] != r1.json()["id"]  # solicitação diferente

    # a solicitação antiga foi expirada, não reutilizável
    hash_token = hashlib.sha256(token1.encode()).hexdigest()
    sol = db.scalar(select(SolicitacaoAceite).where(SolicitacaoAceite.token_hash == hash_token))
    assert sol.status == "expirado"


# ---------- critério 9: pendente duplicado -> 409 ----------

def test_pendente_duplicado_devolve_409(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]
    expiracao = (local("2026-11-20 08:00") + timedelta(days=7)).isoformat()

    disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao)
    r = disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao)
    assert r.status_code == 409, r.text


# ---------- critério 10: isolamento de paciente ----------

def test_token_de_outro_paciente_devolve_404(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    r = disponibilizar_api(client, c["admin"], r.json()["id"], c["paciente"].id,
                           (local("2026-11-20 08:00") + timedelta(days=7)).isoformat())
    token = r.json()["token"]

    # paciente2 tenta aceitar o token do paciente1
    r = aceitar_api(client, token, nome="Jose", headers=auth(c["paciente2"]))
    assert r.status_code == 404, r.text


# ---------- critério 11: prontuário com filtro por status ----------

def test_prontuario_lista_termos_com_filtro_status(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]
    expiracao = (local("2026-11-20 08:00") + timedelta(days=7)).isoformat()

    # disponibiliza e aceita
    r = disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao)
    token = r.json()["token"]
    aceitar_api(client, token, nome="Maria Silva", headers=auth(c["paciente"]))

    # profissional vê no prontuário
    r = client.get(f"/api/prontuario/pacientes/{c['paciente'].id}/termos", headers=auth(c["prof_usuario"]))
    assert r.status_code == 200, r.text
    itens = r.json()["itens"]
    assert len(itens) == 1
    assert itens[0]["status"] == "aceito"
    assert itens[0]["categoria"] == "consentimento"

    # filtro por status
    r = client.get(f"/api/prontuario/pacientes/{c['paciente'].id}/termos?status=pendente",
                   headers=auth(c["prof_usuario"]))
    assert r.status_code == 200
    assert r.json()["total"] == 0


def test_paciente_nao_ve_termos_de_outro_no_prontuario(client, c, db):
    r = client.get(f"/api/prontuario/pacientes/{c['paciente2'].id}/termos",
                   headers=auth(c["paciente"]))
    assert r.status_code == 403


# ---------- critério 12: PDF ----------

def test_pdf_do_termo_aceito(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]
    expiracao = (local("2026-11-20 08:00") + timedelta(days=7)).isoformat()

    r = disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao)
    token = r.json()["token"]
    aceitar_api(client, token, nome="Maria Silva", headers=auth(c["paciente"]))

    sol = db.scalar(select(SolicitacaoAceite).where(SolicitacaoAceite.paciente_id == c["paciente"].id))

    r = client.get(f"/api/termos-consentimento/solicitacoes/{sol.id}/pdf", headers=auth(c["paciente"]))
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    # reportlab comprime os fluxos, então o texto não está legível nos bytes brutos;
    # valida que é um PDF gerado e não vazio.
    assert r.content.startswith(b"%PDF-")
    assert len(r.content) > 1000


def test_pdf_somente_para_aceito(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]
    expiracao = (local("2026-11-20 08:00") + timedelta(days=7)).isoformat()

    r = disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao)
    sol_id = r.json()["id"]

    # solicitação pendente não tem PDF
    r = client.get(f"/api/termos-consentimento/solicitacoes/{sol_id}/pdf", headers=auth(c["paciente"]))
    assert r.status_code == 422, r.text


# ---------- critério 13: auditoria dos 8 eventos ----------

def test_auditoria_registra_eventos(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]

    expiracao = (local("2026-11-20 08:00") + timedelta(days=7)).isoformat()
    r = disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao)
    token = r.json()["token"]

    aceitar_api(client, token, nome="Maria Silva", headers=auth(c["paciente"]))

    acoes = {reg.acao for reg in registros(db)}
    for esperado in ("termo.criar", "termo.disponibilizar", "termo.aceitar"):
        assert esperado in acoes, f"falta evento {esperado}"


def test_auditoria_sem_conteudo_do_termo(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]
    reg = registros(db, acao="termo.criar")[-1]
    assert "conteudo" not in reg.detalhes
    assert "ip" not in reg.detalhes
    assert "user_agent" not in reg.detalhes


def test_termo_expirar_usuario_sistema(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    r = disponibilizar_api(client, c["admin"], r.json()["id"], c["paciente"].id,
                           (local("2026-11-20 08:00") + timedelta(days=7)).isoformat())
    token = r.json()["token"]

    Relogio.atual = local("2026-11-28 08:00")
    aceitar_api(client, token, nome="Maria Silva", headers=auth(c["paciente"]))

    reg = registros(db, acao="termo.expirar")[-1]
    assert reg.usuario_id is None
    assert reg.perfil == "sistema"


# ---------- segurança: ocultação de token nos logs ----------

def test_filtro_redacao_token_logs():
    """_TokenPathRedactFilter oculta o token em rotas públicas, preserva demais rotas."""
    filtro = _TokenPathRedactFilter()

    def _record(path: str):
        return logging.LogRecord(
            "uvicorn.access", logging.INFO, "pathname", 1, "msg",
            ("127.0.0.1", "GET", path, "HTTP/1.1", 200), None,
        )

    # aceitar: token ocultado
    rec = _record("/api/termos-consentimento/aceitar/TOKEN_SECRETO")
    assert filtro.filter(rec) is True
    assert rec.args[2] == "/api/termos-consentimento/aceitar/[TOKEN]"
    assert "TOKEN_SECRETO" not in rec.args[2]

    # recusar: token ocultado
    rec = _record("/api/termos-consentimento/recusar/TOKEN_SECRETO")
    filtro.filter(rec)
    assert rec.args[2] == "/api/termos-consentimento/recusar/[TOKEN]"

    # outras rotas mantêm caminho completo
    rec = _record("/api/termos-consentimento/1")
    filtro.filter(rec)
    assert rec.args[2] == "/api/termos-consentimento/1"

    # rota de listagem mantém caminho completo
    rec = _record("/api/termos-consentimento")
    filtro.filter(rec)
    assert rec.args[2] == "/api/termos-consentimento"

    # token não aparece na linha de requisição formatada
    rec = _record("/api/termos-consentimento/aceitar/TOKEN_SECRETO")
    filtro.filter(rec)
    linha = f"{rec.args[1]} {rec.args[2]} HTTP/{rec.args[3]}"
    assert "TOKEN_SECRETO" not in linha
    assert "[TOKEN]" in linha

    # informações necessárias do registro são preservadas
    rec = _record("/api/termos-consentimento/aceitar/TOKEN_SECRETO")
    filtro.filter(rec)
    assert rec.args[0] == "127.0.0.1"
    assert rec.args[1] == "GET"
    assert rec.args[3] == "HTTP/1.1"
    assert rec.args[4] == 200


# ---------- cabeçalhos HTTP de cache ----------

def test_leitura_publica_nao_eh_cacheavel(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    r = disponibilizar_api(client, c["admin"], r.json()["id"], c["paciente"].id,
                           (local("2026-11-20 08:00") + timedelta(days=7)).isoformat())
    token = r.json()["token"]

    r = ler_termo_api(client, token)
    assert r.status_code == 200, r.text
    assert "no-store" in r.headers.get("cache-control", "")
    assert r.headers.get("pragma") == "no-cache"


def test_pdf_nao_eh_cacheavel(client, c, db):
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]
    expiracao = (local("2026-11-20 08:00") + timedelta(days=7)).isoformat()
    r = disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao)
    token = r.json()["token"]
    aceitar_api(client, token, nome="Maria Silva", headers=auth(c["paciente"]))

    sol = db.scalar(select(SolicitacaoAceite).where(SolicitacaoAceite.paciente_id == c["paciente"].id))

    r = client.get(f"/api/termos-consentimento/solicitacoes/{sol.id}/pdf", headers=auth(c["paciente"]))
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert "no-store" in r.headers.get("cache-control", "")
    assert r.headers.get("pragma") == "no-cache"


# ---------- concorrência real (PostgreSQL) ----------

def test_decisoes_concorrentes_mesmo_token(client, c, db):
    """Duas decisões concorrentes sobre o mesmo token: apenas uma prevalece."""
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    r = disponibilizar_api(client, c["admin"], r.json()["id"], c["paciente"].id,
                           (local("2026-11-20 08:00") + timedelta(days=7)).isoformat())
    token = r.json()["token"]

    def aceitar():
        return aceitar_api(client, token, nome="Maria Silva", headers=auth(c["paciente"]))

    with ThreadPoolExecutor(max_workers=2) as executor:
        resultados = list(executor.map(lambda _: aceitar(), range(2)))

    statuses = sorted([res.status_code for res in resultados])
    assert statuses == [200, 409], statuses

    # uso único: apenas um registro de auditoria
    regs = registros(db, acao="termo.aceitar")
    assert len(regs) == 1


def test_disponibilizacoes_concorrentes_mesmo_paciente_versao(client, c, db):
    """Duas disponibilizações concorrentes mesmo paciente+versão: apenas uma prevalece."""
    r = criar_termo_api(client, c["admin"], c["centro"].id)
    termo_id = r.json()["id"]
    expiracao = (local("2026-11-20 08:00") + timedelta(days=7)).isoformat()

    def disponibilizar():
        return disponibilizar_api(client, c["admin"], termo_id, c["paciente"].id, expiracao)

    with ThreadPoolExecutor(max_workers=2) as executor:
        resultados = list(executor.map(lambda _: disponibilizar(), range(2)))

    statuses = sorted([res.status_code for res in resultados])
    assert statuses == [201, 409], statuses

    # índice parcial: apenas uma solicitação pendente criada
    regs = registros(db, acao="termo.disponibilizar")
    assert len(regs) == 1
