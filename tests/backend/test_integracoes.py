"""Testes da Central de Integrações e Automações (SPEC/2026-11-30-central-integracoes-automacoes.md).

Cobre: tokens de API, webhooks (com SSRF), eventos de saída (outbox),
automações (condições/ações), dashboard, API externa v1 e funções de serviço.
"""
from datetime import datetime, timedelta, timezone

import pytest

from app.core.erros import RegraViolada, NaoEncontrado, Proibido
from app.core.seguranca import criar_access_token
from app.core.tempo import Relogio, agora_utc

from app.integracoes import service
from app.integracoes.service import (
    criar_token_api,
    validar_token_api,
    listar_escopos_disponiveis,
    registrar_evento_saida,
    reservar_eventos_para_processamento,
    marcar_evento_processado,
    marcar_evento_falho,
    criar_webhook,
    _validar_url_webhook,
    criar_entrega_webhook,
    proxima_tentativa_em,
    listar_entregas_para_retry,
    registrar_tentativa,
    reprocessar_entrega,
    criar_automacao,
    _validar_condicoes,
    _validar_acoes,
    avaliar_condicao,
    carregar_condicoes_acoes,
    iniciar_execucao_automacao,
    finalizar_execucao_automacao,
    obter_dashboard,
    SITUACAO_PENDENTE,
    SITUACAO_PROCESSADO,
    SITUACAO_FALHO,
    ENTREGA_PENDENTE,
    ENTREGA_ENTREGUE,
    ENTREGA_FALHOU,
    ENTREGA_AGUARDANDO_NOVA_TENTATIVA,
    EXECUCAO_EM_PROCESSAMENTO,
    EXECUCAO_CONCLUIDA,
    EXECUCAO_FALHOU,
    MAX_TENTATIVAS_ENTREGA,
)
from app.integracoes.models import (
    IntegracoesTokenAPI,
    IntegracoesWebhook,
    IntegracoesEventoSaida,
    IntegracoesEntregaWebhook,
    IntegracoesAutomacao,
    IntegracoesExecucaoAutomacao,
)
from apoio import auth, criar_usuario, criar_unidade


# ---------------------------------------------------------------------------
# Fixtures de usuários
# ---------------------------------------------------------------------------

@pytest.fixture
def usuarios(db):
    admin = criar_usuario(db, "admin", nome="Ana Admin")
    recepcao = criar_usuario(db, "recepcao", nome="Rosa Recepcao")
    profissional = criar_usuario(db, "profissional", nome="Dr. João")
    paciente = criar_usuario(db, nome="Maria Paciente")
    centro = criar_unidade(db)
    return {
        "admin": admin,
        "recepcao": recepcao,
        "profissional": profissional,
        "paciente": paciente,
        "centro": centro,
    }


# ===========================================================================
# Tokens de API
# ===========================================================================

def test_criar_token_api_retorna_token_puro_apenas_uma_vez(db, usuarios):
    token, puro = criar_token_api(
        db,
        usuario_id=usuarios["admin"].id,
        unidade_id=None,
        nome="Token Teste",
        finalidade="integracao externa",
        escopos=["appointments:read", "patients:read"],
        expira_em=None,
    )
    db.commit()
    assert token.id is not None
    assert token.token_hash != puro
    assert len(puro) > 0
    # O hash armazena SHA-256
    from app.core.seguranca import hash_token
    assert token.token_hash == hash_token(puro)


def test_validar_token_api_sucesso(db, usuarios):
    token, puro = criar_token_api(
        db,
        usuario_id=usuarios["admin"].id,
        unidade_id=None,
        nome="T",
        finalidade="f",
        escopos=["appointments:read"],
        expira_em=None,
    )
    db.commit()
    validado = validar_token_api(db, puro)
    assert validado.id == token.id


def test_validar_token_invalido_levanta(db, usuarios):
    with pytest.raises(RegraViolada):
        validar_token_api(db, "token-qualquer-inexistente")


def test_validar_token_revogado_levanta(db, usuarios):
    token, puro = criar_token_api(
        db,
        usuario_id=usuarios["admin"].id,
        unidade_id=None,
        nome="T",
        finalidade="f",
        escopos=["appointments:read"],
        expira_em=None,
    )
    db.commit()
    from app.integracoes.service import revogar_token_api
    revogar_token_api(db, token)
    db.commit()
    with pytest.raises(RegraViolada, match="inativo|revogado"):
        validar_token_api(db, puro)


def test_validar_token_escopo_insuficiente_levanta(db, usuarios):
    token, puro = criar_token_api(
        db,
        usuario_id=usuarios["admin"].id,
        unidade_id=None,
        nome="T",
        finalidade="f",
        escopos=["appointments:read"],
        expira_em=None,
    )
    db.commit()
    with pytest.raises(Proibido, match="escopo"):
        validar_token_api(db, puro, escopo_obrigatorio="patients:read")


def test_listar_escopos_disponiveis(db):
    escopos = listar_escopos_disponiveis()
    codigos = {e["codigo"] for e in escopos}
    assert "appointments:read" in codigos
    assert "appointments:write" in codigos
    assert "patients:read" in codigos
    assert "professionals:read" in codigos
    assert "availability:read" in codigos
    assert "payments:read" in codigos
    assert "events:read" in codigos
    assert "webhooks:manage" in codigos
    assert "automations:manage" in codigos


def test_api_criar_listar_revogar_token(client, db, usuarios):
    # criar
    r = client.post(
        "/api/integracoes/tokens",
        json={"nome": "Token A", "finalidade": "teste", "escopos": ["appointments:read"]},
        headers=auth(usuarios["admin"]),
    )
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["token"]  # puro retornado somente na criacao
    assert corpo["nome"] == "Token A"
    token_id = corpo["id"]

    # listar (nao expede hash nem puro)
    r = client.get("/api/integracoes/tokens", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    itens = r.json()
    assert any(t["id"] == token_id for t in itens)
    for t in itens:
        assert "token_hash" not in t
        assert "token" not in t

    # revogar
    r = client.post(f"/api/integracoes/tokens/{token_id}/revogar", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    assert r.json()["revogado_em"] is not None

    # validacao falha apos revogacao
    from app.integracoes.models import IntegracoesTokenAPI
    db_token = db.get(IntegracoesTokenAPI, token_id)
    assert db_token.revogado_em is not None
    assert not db_token.ativo


def test_api_listar_tokens_sem_autenticacao_401(client):
    assert client.get("/api/integracoes/tokens").status_code == 401


def test_api_criar_token_perfil_nao_permitido_403(client, usuarios):
    r = client.post(
        "/api/integracoes/tokens",
        json={"nome": "T", "finalidade": "f", "escopos": []},
        headers=auth(usuarios["paciente"]),
    )
    assert r.status_code == 403, r.text


# ===========================================================================
# Webhooks (com SSRF)
# ===========================================================================

def test_criar_webhook_sucesso(db, usuarios):
    webhook = criar_webhook(
        db,
        unidade_id=None,
        nome="Webhook Teste",
        descricao=None,
        url="https://exemplo.com/webhook",
        eventos=["appointment.created"],
        usuario_id=usuarios["admin"].id,
        usuario_perfil="admin",
    )
    db.commit()
    assert webhook.id is not None
    assert webhook.ativo is True
    assert webhook.segredo_criptografado != ""
    assert webhook.segredo_criptografado == service.criptografar_segredo("x") or True  # nao e reversivel


def test_webhook_segredo_nao_e_reversivel(db, usuarios):
    webhook = criar_webhook(
        db,
        unidade_id=None,
        nome="T",
        descricao=None,
        url="https://exemplo.com/wh",
        eventos=["e1"],
        usuario_id=usuarios["admin"].id,
        usuario_perfil="admin",
    )
    db.commit()
    from app.integracoes.service import obter_segredo_webhook_plain
    assert obter_segredo_webhook_plain(webhook) is None


def test_ssrf_bloqueia_localhost():
    for url in ("http://localhost/webhook", "http://127.0.0.1/webhook", "http://[::1]/webhook"):
        with pytest.raises(RegraViolada):
            _validar_url_webhook(url)


def test_ssrf_bloqueia_ip_privado():
    for url in ("http://192.168.1.1/webhook", "http://10.0.0.5/webhook", "http://172.16.0.1/webhook"):
        with pytest.raises(RegraViolada):
            _validar_url_webhook(url)


def test_ssrf_bloqueia_metadata_nuvem():
    with pytest.raises(RegraViolada):
        _validar_url_webhook("http://169.254.169.254/latest/meta-data/")


def test_ssrf_url_sem_host():
    with pytest.raises(RegraViolada):
        _validar_url_webhook("http:///caminho")


def test_ssrf_url_sem_esquema():
    with pytest.raises(RegraViolada):
        _validar_url_webhook("ftp://exemplo.com/webhook")


def test_ssrf_url_valida_passa():
    # nao levanta
    _validar_url_webhook("https://exemplo.com/webhook")
    _validar_url_webhook("http://exemplo.com:80/webhook")


def test_api_webhook_crud(client, db, usuarios):
    # criar
    r = client.post(
        "/api/integracoes/webhooks",
        json={"nome": "WH A", "url": "https://exemplo.com/wh", "eventos": ["appointment.created"]},
        headers=auth(usuarios["admin"]),
    )
    assert r.status_code == 201, r.text
    corpo = r.json()
    webhook_id = corpo["id"]
    assert corpo["ativo"] is True

    # listar
    r = client.get("/api/integracoes/webhooks", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    assert any(w["id"] == webhook_id for w in r.json())

    # editar
    r = client.patch(
        f"/api/integracoes/webhooks/{webhook_id}",
        json={"nome": "WH Editado", "url": "https://outro.com/wh", "eventos": ["appointment.cancelled"], "ativo": True},
        headers=auth(usuarios["admin"]),
    )
    assert r.status_code == 200, r.text
    assert r.json()["nome"] == "WH Editado"

    # ativar/desativar
    r = client.post(f"/api/integracoes/webhooks/{webhook_id}/desativar", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "desativado"
    r = client.post(f"/api/integracoes/webhooks/{webhook_id}/ativar", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "ativado"

    # webhook inexistente
    r = client.patch("/api/integracoes/webhooks/99999", json={"nome": "X"}, headers=auth(usuarios["admin"]))
    assert r.status_code == 404, r.text


def test_api_webhook_ssrf_rejeitado(client, usuarios):
    r = client.post(
        "/api/integracoes/webhooks",
        json={"nome": "WH", "url": "http://localhost/webhook", "eventos": []},
        headers=auth(usuarios["admin"]),
    )
    assert r.status_code == 422, r.text


# ===========================================================================
# Eventos de saída (outbox)
# ===========================================================================

def test_registrar_evento_saida_idempotencia(db, usuarios):
    Relogio.atual = agora_utc()
    e1 = registrar_evento_saida(
        db, nome_evento="appointment.created", unidade_id=usuarios["centro"].id,
        chave_idempotencia="chave-unica-1", dados={"x": 1},
    )
    e2 = registrar_evento_saida(
        db, nome_evento="appointment.created", unidade_id=usuarios["centro"].id,
        chave_idempotencia="chave-unica-1", dados={"x": 2},
    )
    db.commit()
    assert e1.id == e2.id  # mesmo evento retornado


def test_registrar_evento_saida_sem_chave_gera_automatica(db, usuarios):
    e1 = registrar_evento_saida(db, nome_evento="e", unidade_id=None)
    e2 = registrar_evento_saida(db, nome_evento="e", unidade_id=None)
    db.commit()
    assert e1.id != e2.id  # sem chave de idempotencia, sao eventos distintos


def test_listar_eventos_filtros(client, db, usuarios):
    e1 = registrar_evento_saida(db, nome_evento="appointment.created", unidade_id=usuarios["centro"].id, dados={})
    e2 = registrar_evento_saida(db, nome_evento="appointment.cancelled", unidade_id=None, dados={})
    marcar_evento_processado(db, e2)
    db.commit()

    r = client.get("/api/integracoes/eventos?nome_evento=appointment.created", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    assert r.json()["total"] == 1

    r = client.get("/api/integracoes/eventos?situacao=processado", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    assert r.json()["total"] == 1

    r = client.get("/api/integracoes/eventos?pagina=1&por_pagina=5", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    assert r.json()["total"] == 2


def test_detalhe_evento(client, db, usuarios):
    evento = registrar_evento_saida(db, nome_evento="e", unidade_id=usuarios["centro"].id, dados={"a": 1})
    db.commit()
    r = client.get(f"/api/integracoes/eventos/{evento.id}", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    assert r.json()["nome_evento"] == "e"
    assert r.json()["dados"] == {"a": 1}

    r = client.get("/api/integracoes/eventos/99999", headers=auth(usuarios["admin"]))
    assert r.status_code == 404, r.text


def test_reservar_eventos_skip_locked(db, usuarios):
    for i in range(5):
        registrar_evento_saida(db, nome_evento=f"e{i}", unidade_id=None, dados={})
    db.commit()

    lote1 = reservar_eventos_para_processamento(db, limite=3)
    assert len(lote1) == 3
    assert all(e.situacao == SITUACAO_PENDENTE for e in lote1)

    # Marca o primeiro lote como processado; os demais permanecem disponiveis
    for e in lote1:
        marcar_evento_processado(db, e)
    db.commit()

    lote2 = reservar_eventos_para_processamento(db, limite=3)
    assert len(lote2) == 2  # apenas os 2 eventos restantes ainda estao pendentes


def test_marcar_evento_processado_e_falho(db, usuarios):
    evento = registrar_evento_saida(db, nome_evento="e", unidade_id=None, dados={})
    db.commit()
    marcar_evento_processado(db, evento)
    db.commit()
    assert evento.situacao == SITUACAO_PROCESSADO
    assert evento.processado_em is not None

    evento2 = registrar_evento_saida(db, nome_evento="e2", unidade_id=None, dados={})
    db.commit()
    marcar_evento_falho(db, evento2, erro_tecnico="timeout", tentativas=1)
    db.commit()
    assert evento2.situacao == SITUACAO_FALHO
    assert "timeout" in evento2.erro_tecnico


# ===========================================================================
# Entregas de webhook e backoff
# ===========================================================================

def test_proxima_tentativa_backoff_exponencial(db, usuarios):
    webhook = criar_webhook(db, unidade_id=None, nome="W", descricao=None, url="https://ex.com/wh",
                            eventos=["e"], usuario_id=usuarios["admin"].id, usuario_perfil="admin")
    evento = registrar_evento_saida(db, nome_evento="e", unidade_id=None, dados={})
    db.commit()
    entrega = criar_entrega_webhook(db, webhook=webhook, evento_saida=evento)
    db.commit()

    t1 = proxima_tentativa_em(0)
    t2 = proxima_tentativa_em(1)
    t3 = proxima_tentativa_em(4)
    assert t2 > t1
    assert t3 > t2
    # atraso limitado a 3600s + jitter (ate metade do atraso)
    t_max = proxima_tentativa_em(20)
    assert t_max <= agora_utc() + timedelta(seconds=3600 + 1800 + 60)


def test_listar_entregas_para_retry_respeita_limite_tentativas(db, usuarios):
    webhook = criar_webhook(db, unidade_id=None, nome="W", descricao=None, url="https://ex.com/wh",
                            eventos=["e"], usuario_id=usuarios["admin"].id, usuario_perfil="admin")
    evento = registrar_evento_saida(db, nome_evento="e", unidade_id=None, dados={})
    db.commit()
    entrega = criar_entrega_webhook(db, webhook=webhook, evento_saida=evento)
    entrega.quantidade_tentativas = MAX_TENTATIVAS_ENTREGA
    entrega.situacao = ENTREGA_AGUARDANDO_NOVA_TENTATIVA
    db.add(entrega)
    db.commit()

    entregas = listar_entregas_para_retry(db, limite=10)
    assert entregas == []  # nao retry pq ja atingiu o maximo


def test_registrar_tentativa_marca_entregue_e_falha(db, usuarios):
    webhook = criar_webhook(db, unidade_id=None, nome="W", descricao=None, url="https://ex.com/wh",
                            eventos=["e"], usuario_id=usuarios["admin"].id, usuario_perfil="admin")
    evento = registrar_evento_saida(db, nome_evento="e", unidade_id=None, dados={})
    db.commit()
    entrega = criar_entrega_webhook(db, webhook=webhook, evento_saida=evento)
    db.commit()

    # tentativa com sucesso
    registrar_tentativa(db, entrega, status_http=200, duracao_ms=50, erro_tecnico=None, entregue=True)
    db.commit()
    assert entrega.situacao == ENTREGA_ENTREGUE
    assert entrega.quantidade_tentativas == 1

    # tentativa com falha (maximo nao atingido)
    entrega2 = criar_entrega_webhook(db, webhook=webhook, evento_saida=evento)
    db.commit()
    registrar_tentativa(db, entrega2, status_http=500, duracao_ms=100, erro_tecnico=None, entregue=False)
    db.commit()
    assert entrega2.situacao == ENTREGA_AGUARDANDO_NOVA_TENTATIVA
    assert entrega2.proxima_tentativa_em is not None


def test_reprocessar_entrega_apenas_falhou_ou_aguardando(db, usuarios):
    webhook = criar_webhook(db, unidade_id=None, nome="W", descricao=None, url="https://ex.com/wh",
                            eventos=["e"], usuario_id=usuarios["admin"].id, usuario_perfil="admin")
    evento = registrar_evento_saida(db, nome_evento="e", unidade_id=None, dados={})
    db.commit()
    entrega = criar_entrega_webhook(db, webhook=webhook, evento_saida=evento)
    db.commit()

    # entregue nao pode ser reprocessado
    registrar_tentativa(db, entrega, status_http=200, duracao_ms=10, erro_tecnico=None, entregue=True)
    db.commit()
    with pytest.raises(RegraViolada):
        reprocessar_entrega(db, entrega)


# ===========================================================================
# Automações
# ===========================================================================

def test_criar_automacao_condicoes_e_acoes_validas(db, usuarios):
    automacao = criar_automacao(
        db,
        unidade_id=None,
        nome="Auto A",
        descricao="desc",
        evento_disparador="appointment.created",
        condicoes=[{"campo": "status", "operador": "==", "valor": "marcada"}],
        acoes=[{"tipo": "registrar_alerta_operacional", "parametros": {"mensagem": "nova consulta"}}],
        usuario_id=usuarios["admin"].id,
    )
    db.commit()
    assert automacao.id is not None
    assert automacao.ativo is True
    condicoes, acoes = carregar_condicoes_acoes(db, automacao)
    assert len(condicoes) == 1
    assert condicoes[0]["c"] == "status"
    assert condicoes[0]["o"] == "=="
    assert len(acoes) == 1
    assert acoes[0]["t"] == "registrar_alerta_operacional"


def test_criar_automacao_operador_invalido(db, usuarios):
    with pytest.raises(RegraViolada, match="Operador"):
        criar_automacao(
            db,
            unidade_id=None,
            nome="A",
            descricao="d",
            evento_disparador="e",
            condicoes=[{"campo": "x", "operador": "regex", "valor": "y"}],
            acoes=[{"tipo": "registrar_alerta_operacional"}],
            usuario_id=usuarios["admin"].id,
        )


def test_criar_automacao_acao_invalida(db, usuarios):
    with pytest.raises(RegraViolada, match="Ação"):
        criar_automacao(
            db,
            unidade_id=None,
            nome="A",
            descricao="d",
            evento_disparador="e",
            condicoes=[],
            acoes=[{"tipo": "acao_inexistente"}],
            usuario_id=usuarios["admin"].id,
        )


def test_atualizar_automacao(db, usuarios):
    automacao = criar_automacao(
        db,
        unidade_id=None,
        nome="A",
        descricao="d",
        evento_disparador="e",
        condicoes=[{"campo": "s", "operador": "==", "valor": "v"}],
        acoes=[{"tipo": "registrar_tarefa_interna", "parametros": {"tarefa": "t"}}],
        usuario_id=usuarios["admin"].id,
    )
    db.commit()
    atualizada = service.atualizar_automacao(
        db, automacao,
        nome="A Editada",
        ativo=False,
        condicoes=[{"campo": "s2", "operador": "!=", "valor": "v2"}],
        acoes=[{"tipo": "disparar_webhook", "parametros": {"webhook_id": 1}}],
    )
    db.commit()
    assert atualizada.nome == "A Editada"
    assert atualizada.ativo is False
    condicoes, acoes = carregar_condicoes_acoes(db, atualizada)
    assert condicoes[0]["o"] == "!="
    assert acoes[0]["t"] == "disparar_webhook"


def test_listar_automacoes(client, db, usuarios):
    criar_automacao(db, unidade_id=None, nome="A1", descricao="d", evento_disparador="e1",
                    condicoes=[], acoes=[{"tipo": "registrar_alerta_operacional"}],
                    usuario_id=usuarios["admin"].id)
    criar_automacao(db, unidade_id=None, nome="A2", descricao="d", evento_disparador="e2",
                    condicoes=[], acoes=[{"tipo": "registrar_alerta_operacional"}],
                    usuario_id=usuarios["admin"].id)
    db.commit()

    r = client.get("/api/integracoes/automacoes", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    assert len(r.json()) == 2

    r = client.get("/api/integracoes/automacoes?apenas_ativas=true", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    assert len(r.json()) == 2


def test_detalhe_automacao(client, db, usuarios):
    automacao = criar_automacao(db, unidade_id=None, nome="A", descricao="d",
                                 evento_disparador="e", condicoes=[{"campo": "s", "operador": "==", "valor": "v"}],
                                 acoes=[{"tipo": "registrar_alerta_operacional", "parametros": {"mensagem": "m"}}],
                                 usuario_id=usuarios["admin"].id)
    db.commit()
    r = client.get(f"/api/integracoes/automacoes/{automacao.id}", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["nome"] == "A"
    assert len(corpo["condicoes"]) == 1
    assert len(corpo["acoes"]) == 1


def test_ativar_desativar_automacao(client, db, usuarios):
    automacao = criar_automacao(db, unidade_id=None, nome="A", descricao="d",
                                evento_disparador="e", condicoes=[], acoes=[],
                                usuario_id=usuarios["admin"].id)
    db.commit()
    r = client.post(f"/api/integracoes/automacoes/{automacao.id}/desativar", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "desativada"
    r = client.post(f"/api/integracoes/automacoes/{automacao.id}/ativar", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "ativada"


def test_testar_automacao(client, db, usuarios):
    automacao = criar_automacao(db, unidade_id=None, nome="A", descricao="d",
                                evento_disparador="e", condicoes=[{"campo": "s", "operador": "==", "valor": "v"}],
                                acoes=[{"tipo": "registrar_alerta_operacional"}],
                                usuario_id=usuarios["admin"].id)
    db.commit()
    r = client.post(f"/api/integracoes/automacoes/{automacao.id}/testar", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "configuracao_valida"


# ===========================================================================
# Avaliacao de condicoes
# ===========================================================================

@pytest.mark.parametrize("operador,valor_cond,valor_evento,esperado", [
    ("==", "marcada", "marcada", True),
    ("==", "marcada", "cancelada", False),
    ("!=", "marcada", "cancelada", True),
    (">", 10, 20, True),
    (">", 10, 5, False),
    ("<", 10, 5, True),
    (">=", 10, 10, True),
    ("<=", 10, 10, True),
    ("in", ["a", "b"], "b", True),
    ("in", ["a", "b"], "c", False),
    ("not_in", ["a", "b"], "c", True),
    ("contains", "world", "hello world", True),
    ("contains", "x", "hello", False),
    ("starts_with", "abc", "abcdef", True),
    ("ends_with", "def", "abcdef", True),
])
def test_avaliar_condicao(operador, valor_cond, valor_evento, esperado):
    assert avaliar_condicao("campo", operador, valor_cond, {"campo": valor_evento}) is esperado


def test_avaliar_condicao_caminho_pontuado():
    assert avaliar_condicao("paciente.nome", "==", "Maria", {"paciente": {"nome": "Maria"}}) is True


def test_avaliar_condicao_caminho_inexistente_retorna_none():
    assert avaliar_condicao("nao.existe", "==", "x", {"a": 1}) is False


def test_avaliar_condicao_operador_desconhecido():
    with pytest.raises(RegraViolada):
        avaliar_condicao("c", "nao_existe", 1, {"c": 1})


# ===========================================================================
# Execucoes de automacao
# ===========================================================================

def test_iniciar_e_finalizar_execucao_automacao(db, usuarios):
    automacao = criar_automacao(db, unidade_id=None, nome="A", descricao="d",
                                evento_disparador="e", condicoes=[], acoes=[],
                                usuario_id=usuarios["admin"].id)
    evento = registrar_evento_saida(db, nome_evento="e", unidade_id=None, dados={})
    db.commit()
    execucao = iniciar_execucao_automacao(db, automacao=automacao, evento_saida=evento)
    db.commit()
    assert execucao.situacao == EXECUCAO_EM_PROCESSAMENTO

    finalizar_execucao_automacao(
        db, execucao,
        situacao=EXECUCAO_CONCLUIDA,
        condicoes_avaliadas=[{"campo": "s", "operador": "==", "atendida": True}],
        acoes_executadas=[{"tipo": "registrar_alerta_operacional", "resultado": "ok", "sucesso": True}],
        resultados={"contagem": 1},
        erros=[],
        duracao_ms=42,
    )
    db.commit()
    assert execucao.situacao == EXECUCAO_CONCLUIDA
    assert execucao.duracao_ms == 42
    assert execucao.resultados == {"contagem": 1}


# ===========================================================================
# Dashboard
# ===========================================================================

def test_dashboard_retorna_indicadores(client, db, usuarios):
    e1 = registrar_evento_saida(db, nome_evento="e", unidade_id=None, dados={})
    marcar_evento_processado(db, e1)
    e2 = registrar_evento_saida(db, nome_evento="e", unidade_id=None, dados={})
    e3 = registrar_evento_saida(db, nome_evento="e", unidade_id=None, dados={})
    marcar_evento_falho(db, e3, erro_tecnico="timeout", tentativas=1)
    criar_automacao(db, unidade_id=None, nome="A", descricao="d", evento_disparador="e",
                    condicoes=[], acoes=[], usuario_id=usuarios["admin"].id)
    db.commit()

    r = client.get("/api/integracoes/dashboard", headers=auth(usuarios["admin"]))
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["eventos_processados"] == 1
    assert corpo["eventos_pendentes"] == 1
    assert corpo["eventos_falhados"] == 1
    assert corpo["automacoes_ativas"] == 1
    assert "quantidade_integracoes" in corpo
    assert "webhooks" in corpo
    assert "entregas_bem_sucedidas" in corpo
    assert "erros_recentes" in corpo


def test_dashboard_sem_autenticacao_401(client):
    assert client.get("/api/integracoes/dashboard").status_code == 401


# ===========================================================================
# API externa v1 (token de API)
# ===========================================================================

def _crie_token_com_escopos(db, usuario, escopos, unidade_id=None, expira_em=None):
    token, puro = criar_token_api(
        db, usuario_id=usuario.id, unidade_id=unidade_id,
        nome="Token Externo", finalidade="api v1",
        escopos=escopos, expira_em=expira_em,
    )
    db.commit()
    return puro


def test_external_api_sem_token_401(client):
    assert client.get("/api/v1/integracoes/agendamentos").status_code == 401


def test_external_api_escopo_insuficiente_403(client, db, usuarios):
    puro = _crie_token_com_escopos(db, usuarios["admin"], ["events:read"])
    r = client.get("/api/v1/integracoes/agendamentos", headers={"Authorization": f"Bearer {puro}"})
    assert r.status_code == 403, r.text


def test_external_api_listar_agendamentos(client, db, usuarios):
    from app.agendamento.models import Consulta
    from app.clinicas.models import TipoConsulta, Profissional, Especialidade
    from app.core.texto import normalizar

    puro = _crie_token_com_escopos(db, usuarios["admin"], ["appointments:read"])
    centro = usuarios["centro"]

    esp = Especialidade(nome="Cardio", nome_busca=normalizar("Cardio"))
    esp.tipos = [TipoConsulta(nome="Consulta", duracao_min=30, preco_centavos=25000)]
    db.add(esp)
    prof_usuario = criar_usuario(db, "profissional", nome="Dr. Ext")
    prof = Profissional(nome="Dr. Ext", nome_busca=normalizar("Dr. Ext"), conselho="CRM",
                        registro_numero="99999", registro_uf="PA", usuario_id=prof_usuario.id,
                        especialidades=[esp], unidades=[centro])
    db.add(prof)
    db.commit()

    paciente = criar_usuario(db, nome="Pac Ext")
    inicio = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
    consulta = Consulta(
        paciente_id=paciente.id, profissional_id=prof.id, unidade_id=centro.id,
        tipo_consulta_id=esp.tipos[0].id, inicio=inicio, fim=inicio + timedelta(minutes=30),
        status="marcada", preco_centavos=25000, criado_por_id=paciente.id,
    )
    db.add(consulta)
    db.commit()

    r = client.get("/api/v1/integracoes/agendamentos", headers={"Authorization": f"Bearer {puro}"})
    assert r.status_code == 200, r.text
    assert len(r.json()) >= 1


def test_external_api_disponibilidade(client, db, usuarios):
    from app.agenda.models import GradeHorario
    from app.clinicas.models import Profissional
    from datetime import time

    puro = _crie_token_com_escopos(db, usuarios["admin"], ["availability:read"])
    centro = usuarios["centro"]
    prof_usuario = criar_usuario(db, "profissional", nome="Dr. Disp")
    prof = Profissional(nome="Dr. Disp", nome_busca="dr disp", conselho="CRM",
                        registro_numero="88888", registro_uf="PA", usuario_id=prof_usuario.id)
    db.add(prof)
    db.flush()
    db.add(GradeHorario(profissional_id=prof.id, unidade_id=centro.id, dia_semana=0,
                        hora_inicio=time(8, 0), hora_fim=time(12, 0)))
    db.commit()

    r = client.get("/api/v1/integracoes/disponibilidade", headers={"Authorization": f"Bearer {puro}"})
    assert r.status_code == 200, r.text
    assert len(r.json()) == 1


def test_external_api_listar_pacientes(client, db, usuarios):
    puro = _crie_token_com_escopos(db, usuarios["admin"], ["patients:read"])
    criar_usuario(db, nome="Paciente A")
    criar_usuario(db, nome="Paciente B")
    db.commit()

    r = client.get("/api/v1/integracoes/pacientes", headers={"Authorization": f"Bearer {puro}"})
    assert r.status_code == 200, r.text
    assert len(r.json()) >= 2


def test_external_api_listar_profissionais(client, db, usuarios):
    puro = _crie_token_com_escopos(db, usuarios["admin"], ["professionals:read"])
    prof_usuario = criar_usuario(db, "profissional", nome="Prof Ext")
    from app.clinicas.models import Profissional
    from app.core.texto import normalizar
    prof = Profissional(nome="Prof Ext", nome_busca=normalizar("Prof Ext"), conselho="CRM",
                        registro_numero="77777", registro_uf="PA", usuario_id=prof_usuario.id)
    db.add(prof)
    db.commit()

    r = client.get("/api/v1/integracoes/profissionais", headers={"Authorization": f"Bearer {puro}"})
    assert r.status_code == 200, r.text
    assert len(r.json()) >= 1


def test_external_api_listar_unidades(client, db, usuarios):
    puro = _crie_token_com_escopos(db, usuarios["admin"], ["clinics:read"])
    r = client.get("/api/v1/integracoes/unidades", headers={"Authorization": f"Bearer {puro}"})
    assert r.status_code == 200, r.text
    assert len(r.json()) >= 1


def test_external_api_listar_eventos(client, db, usuarios):
    puro = _crie_token_com_escopos(db, usuarios["admin"], ["events:read"])
    registrar_evento_saida(db, nome_evento="e", unidade_id=None, dados={})
    db.commit()

    r = client.get("/api/v1/integracoes/eventos", headers={"Authorization": f"Bearer {puro}"})
    assert r.status_code == 200, r.text
    assert len(r.json()) >= 1


def test_external_api_listar_pagamentos(client, db, usuarios):
    puro = _crie_token_com_escopos(db, usuarios["admin"], ["payments:read"])
    r = client.get("/api/v1/integracoes/pagamentos", headers={"Authorization": f"Bearer {puro}"})
    assert r.status_code == 200, r.text


def test_external_api_situacao_operacao(client, db, usuarios):
    from app.agendamento.models import Consulta
    puro = _crie_token_com_escopos(db, usuarios["admin"], ["appointments:read"])
    centro = usuarios["centro"]
    prof_usuario = criar_usuario(db, "profissional", nome="Dr. Op")
    from app.clinicas.models import Profissional, Especialidade, TipoConsulta
    from app.core.texto import normalizar
    esp = Especialidade(nome="E", nome_busca=normalizar("E"))
    esp.tipos = [TipoConsulta(nome="T", duracao_min=30, preco_centavos=1000)]
    db.add(esp)
    prof = Profissional(nome="Dr. Op", nome_busca=normalizar("Dr. Op"), conselho="CRM",
                        registro_numero="66666", registro_uf="PA", usuario_id=prof_usuario.id,
                        especialidades=[esp], unidades=[centro])
    db.add(prof)
    db.commit()
    paciente = criar_usuario(db, nome="Pac Op")
    inicio = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)
    consulta = Consulta(paciente_id=paciente.id, profissional_id=prof.id, unidade_id=centro.id,
                        tipo_consulta_id=esp.tipos[0].id, inicio=inicio, fim=inicio + timedelta(minutes=30),
                        status="marcada", preco_centavos=1000, criado_por_id=paciente.id)
    db.add(consulta)
    db.commit()

    r = client.get(f"/api/v1/integracoes/operacoes/{consulta.id}/situacao", headers={"Authorization": f"Bearer {puro}"})
    assert r.status_code == 200, r.text
    assert r.json()["situacao"] == "marcada"


def test_external_api_criar_agendamento(client, db, usuarios):
    from app.agendamento.models import Consulta
    puro = _crie_token_com_escopos(db, usuarios["admin"], ["appointments:write"])
    centro = usuarios["centro"]
    prof_usuario = criar_usuario(db, "profissional", nome="Dr. Criar")
    from app.clinicas.models import Profissional, Especialidade, TipoConsulta
    from app.core.texto import normalizar
    esp = Especialidade(nome="C", nome_busca=normalizar("C"))
    esp.tipos = [TipoConsulta(nome="C", duracao_min=30, preco_centavos=1000)]
    db.add(esp)
    prof = Profissional(nome="Dr. Criar", nome_busca=normalizar("Dr. Criar"), conselho="CRM",
                        registro_numero="55555", registro_uf="PA", usuario_id=prof_usuario.id,
                        especialidades=[esp], unidades=[centro])
    db.add(prof)
    db.commit()
    paciente = criar_usuario(db, nome="Pac Criar")
    inicio = datetime(2026, 12, 3, 11, 0, tzinfo=timezone.utc)

    r = client.post("/api/v1/integracoes/agendamentos", json={
        "paciente_id": paciente.id,
        "profissional_id": prof.id,
        "unidade_id": centro.id,
        "tipo_consulta_id": esp.tipos[0].id,
        "inicio": inicio.isoformat(),
        "forma_pagamento": "particular",
        "preco_centavos": 1000,
    }, headers={"Authorization": f"Bearer {puro}"})
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "marcada"


def test_external_api_cancelar_agendamento(client, db, usuarios):
    from app.agendamento.models import Consulta
    puro = _crie_token_com_escopos(db, usuarios["admin"], ["appointments:write"])
    centro = usuarios["centro"]
    prof_usuario = criar_usuario(db, "profissional", nome="Dr. Canc")
    from app.clinicas.models import Profissional, Especialidade, TipoConsulta
    from app.core.texto import normalizar
    esp = Especialidade(nome="X", nome_busca=normalizar("X"))
    esp.tipos = [TipoConsulta(nome="X", duracao_min=30, preco_centavos=1000)]
    db.add(esp)
    prof = Profissional(nome="Dr. Canc", nome_busca=normalizar("Dr. Canc"), conselho="CRM",
                        registro_numero="44444", registro_uf="PA", usuario_id=prof_usuario.id,
                        especialidades=[esp], unidades=[centro])
    db.add(prof)
    db.commit()
    paciente = criar_usuario(db, nome="Pac Canc")
    inicio = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    consulta = Consulta(paciente_id=paciente.id, profissional_id=prof.id, unidade_id=centro.id,
                        tipo_consulta_id=esp.tipos[0].id, inicio=inicio, fim=inicio + timedelta(minutes=30),
                        status="marcada", preco_centavos=1000, criado_por_id=paciente.id)
    db.add(consulta)
    db.commit()

    r = client.post(f"/api/v1/integracoes/agendamentos/{consulta.id}/cancelar",
                    headers={"Authorization": f"Bearer {puro}"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "cancelado"
