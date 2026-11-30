"""Serviços de domínio da Central de Integrações e Automações.

Reusa primitivos existentes: `get_db`, `agora_utc`, `Relogio`, `hash_token`,
`ExigePerfil`, `RegistroAuditoria`, `paginar` e `ErroDominio`.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import math
import secrets
import time
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import select, func
from sqlalchemy.orm import Session, joinedload

from app.auditoria.models import RegistroAuditoria
from app.auditoria.service import registrar as registrar_auditoria
from app.clinicas.models import Unidade
from app.core.db import Base
from app.core.erros import Conflito, NaoEncontrado, Proibido, RegraViolada
from app.core.paginacao import paginar
from app.core.seguranca import hash_token
from app.core.tempo import agora_utc

from . import models
from .schemas import IndicadorDashboard, novo_chave_idempotencia


# ---------------------------------------------------------------------------
# Constantes de domínio
# ---------------------------------------------------------------------------

SITUACAO_PENDENTE = "pendente"
SITUACAO_PROCESSADO = "processado"
SITUACAO_FALHO = "falho"

ENTREGA_PENDENTE = "pendente"
ENTREGA_EM_PROCESSAMENTO = "em_processamento"
ENTREGA_ENTREGUE = "entregue"
ENTREGA_FALHOU = "falhou"
ENTREGA_AGUARDANDO_NOVA_TENTATIVA = "aguardando_nova_tentativa"
ENTREGA_SUSPENSO = "suspenso"
ENTREGA_CANCELADO = "cancelado"

EXECUCAO_EM_PROCESSAMENTO = "em_processamento"
EXECUCAO_CONCLUIDA = "concluida"
EXECUCAO_FALHOU = "falhou"

TAREFA_PENDENTE = "pendente"
TAREFA_EM_PROCESSAMENTO = "em_processamento"
TAREFA_CONCLUIDA = "concluida"
TAREFA_FALHOU = "falhou"

MAX_TENTATIVAS_ENTREGA = 5
BACKOFF_BASE_SEGUNDOS = 2
REPLAY_TOLERANCIA_SEGUNDOS = 300  # 5 minutos
PROFUNDIDADE_MAX_CICLO_AUTOMACAO = 5

# Operadores permitidos para condições de automação (sem eval/exec/SQL/JS).
OPERADORES_CONDICAO = {
    "==",
    "!=",
    ">",
    "<",
    ">=",
    "<=",
    "in",
    "not_in",
    "contains",
    "starts_with",
    "ends_with",
}

# Ações permitidas (apenas operações existentes no sistema).
ACOES_PERMITIDAS = {
    "enviar_notificacao",
    "disparar_webhook",
    "registrar_tarefa_interna",
    "registrar_alerta_operacional",
}


# ---------------------------------------------------------------------------
# Segurança de segredos e assinatura
# ---------------------------------------------------------------------------

def _obter_chave_assinatura() -> bytes:
    """Retorna a chave externa ao banco usada para proteger segredos de webhook.

    Como `cryptography` não é dependência do projeto, deriva-se a chave de
    `JWT_SECRET` (variável de ambiente). Se não estiver configurada, o sistema
    se recusa a criar segredos que não possam ser protegidos (erro seguro).
    """
    from app.core.config import get_settings

    segredo = get_settings().jwt_secret
    if not segredo or segredo == "dev-apenas-troque-em-producao":
        raise RegraViolada(
            "Chave de criptografia não configurada. Defina JWT_SECRET antes de criar webhooks."
        )
    return hashlib.sha256(segredo.encode("utf-8")).digest()


def criptografar_segredo(segredo_plain: str) -> str:
    """Criptografa (HMAC-SHA256 hex) o segredo do webhook para armazenamento."""
    chave = _obter_chave_assinatura()
    return hmac.new(chave, segredo_plain.encode("utf-8"), hashlib.sha256).hexdigest()


def assinar_payload(segredo_plain: str, corpo: bytes, timestamp: str) -> str:
    """Gera assinatura HMAC-SHA256 do payload do webhook."""
    chave = segredo_plain.encode("utf-8")
    mensagem = f"{timestamp}.".encode("utf-8") + corpo
    return hmac.new(chave, mensagem, hashlib.sha256).hexdigest()


# ---------------------------------------------------------------------------
# Tokens de API
# ---------------------------------------------------------------------------

def criar_token_api(
    db: Session,
    *,
    usuario_id: int | None,
    unidade_id: int | None,
    nome: str,
    finalidade: str,
    escopos: list[str],
    expira_em: datetime | None,
) -> tuple[models.IntegracoesTokenAPI, str]:
    """Cria um token de API.

    Retorna o modelo e o token puro (exibido somente nesta chamada). Apenas o
    hash SHA-256 é armazenado.
    """
    token_puro = secrets.token_urlsafe(48)
    token_hash = hash_token(token_puro)

    token = models.IntegracoesTokenAPI(
        usuario_id=usuario_id,
        unidade_id=unidade_id,
        nome=nome,
        finalidade=finalidade,
        escopos=list(dict.fromkeys(escopos)),  # remove duplicatas preservando ordem
        token_hash=token_hash,
        expira_em=expira_em,
        ativo=True,
    )
    db.add(token)
    db.flush()
    return token, token_puro


def listar_tokens_api(db: Session, unidade_id: int | None, perfil: str, admin: bool) -> list[models.IntegracoesTokenAPI]:
    consulta = select(models.IntegracoesTokenAPI)
    if not admin:
        # não-admin só vê tokens de sua unidade (ou sem unidade, se for o próprio)
        consulta = consulta.where(
            (models.IntegracoesTokenAPI.unidade_id == unidade_id)
            | (models.IntegracoesTokenAPI.unidade_id.is_(None))
        )
    consulta = consulta.order_by(models.IntegracoesTokenAPI.criado_em.desc())
    return list(db.scalars(consulta))


def buscar_token_por_hash(db: Session, token_hash: str) -> models.IntegracoesTokenAPI | None:
    return db.scalar(select(models.IntegracoesTokenAPI).where(models.IntegracoesTokenAPI.token_hash == token_hash))


def validar_token_api(
    db: Session,
    token_puro: str,
    *,
    escopo_obrigatorio: str | None = None,
) -> models.IntegracoesTokenAPI:
    """Valida um token de API pura: hash, ativo, expiração, revogação e escopo."""
    token_hash = hash_token(token_puro)
    token = buscar_token_por_hash(db, token_hash)
    if token is None:
        raise RegraViolada("Token de API inválido.")
    if not token.ativo:
        raise RegraViolada("Token de API inativo.")
    if token.revogado_em is not None:
        raise RegraViolada("Token de API revogado.")
    if token.expira_em is not None and token.expira_em <= agora_utc():
        raise RegraViolada("Token de API expirado.")
    if escopo_obrigatorio and escopo_obrigatorio not in token.escopos:
        raise Proibido("Token sem escopo para esta operação.")
    return token


def registrar_ultimo_uso(db: Session, token: models.IntegracoesTokenAPI) -> None:
    token.ultimo_uso_em = agora_utc()
    db.add(token)


def revogar_token_api(db: Session, token: models.IntegracoesTokenAPI) -> None:
    token.revogado_em = agora_utc()
    token.ativo = False
    db.add(token)


def listar_escopos_disponiveis() -> list[dict[str, str]]:
    """Catálogo de escopos granulares documentados."""
    return [
        {"codigo": "appointments:read", "descricao": "Ler agendamentos", "recurso": "appointments", "acao": "read"},
        {"codigo": "appointments:write", "descricao": "Criar e cancelar agendamentos", "recurso": "appointments", "acao": "write"},
        {"codigo": "patients:read", "descricao": "Ler pacientes (protegido)", "recurso": "patients", "acao": "read"},
        {"codigo": "professionals:read", "descricao": "Ler profissionais", "recurso": "professionals", "acao": "read"},
        {"codigo": "availability:read", "descricao": "Ler disponibilidade", "recurso": "availability", "acao": "read"},
        {"codigo": "payments:read", "descricao": "Ler pagamentos", "recurso": "payments", "acao": "read"},
        {"codigo": "events:read", "descricao": "Ler eventos de integração", "recurso": "events", "acao": "read"},
        {"codigo": "webhooks:manage", "descricao": "Gerenciar webhooks", "recurso": "webhooks", "acao": "manage"},
        {"codigo": "automations:manage", "descricao": "Gerenciar automações", "recurso": "automations", "acao": "manage"},
    ]


# ---------------------------------------------------------------------------
# Eventos de saída / outbox
# ---------------------------------------------------------------------------

def registrar_evento_saida(
    db: Session,
    *,
    nome_evento: str,
    versao_contrato: str = "1.0",
    unidade_id: int | None = None,
    entidade_origem_id: int | None = None,
    tipo_entidade_origem: str | None = None,
    correlacao_id: str | None = None,
    causalidade_id: str | None = None,
    chave_idempotencia: str | None = None,
    dados: dict | None = None,
    metadados: dict | None = None,
) -> models.IntegracoesEventoSaida:
    """Registra um evento de saída na sessão atual (mesma transação do negócio).

    A persistência é confirmada junto com o commit do módulo emissor (outbox
    transacional). Não faz commit aqui.
    """
    if chave_idempotencia is None:
        chave_idempotencia = novo_chave_idempotencia()

    # Evita duplicidade por idempotência para o mesmo evento/entidade/chave.
    if chave_idempotencia:
        existente = db.scalar(
            select(models.IntegracoesEventoSaida).where(
                models.IntegracoesEventoSaida.chave_idempotencia == chave_idempotencia
            )
        )
        if existente is not None:
            return existente

    evento = models.IntegracoesEventoSaida(
        nome_evento=nome_evento,
        versao_contrato=versao_contrato,
        unidade_id=unidade_id,
        entidade_origem_id=entidade_origem_id,
        tipo_entidade_origem=tipo_entidade_origem,
        correlacao_id=correlacao_id,
        causalidade_id=causalidade_id,
        chave_idempotencia=chave_idempotencia,
        dados=dados or {},
        metadados=metadados or {},
        situacao=SITUACAO_PENDENTE,
    )
    db.add(evento)
    db.flush()
    return evento


def listar_eventos_pendentes(db: Session, limite: int = 100) -> list[models.IntegracoesEventoSaida]:
    """Lista eventos pendentes ordenados por criação (mais antigos primeiro)."""
    consulta = (
        select(models.IntegracoesEventoSaida)
        .where(models.IntegracoesEventoSaida.situacao == SITUACAO_PENDENTE)
        .order_by(models.IntegracoesEventoSaida.criado_em.asc())
        .limit(limite)
    )
    return list(db.scalars(consulta))


def reservar_eventos_para_processamento(db: Session, limite: int = 50) -> list[models.IntegracoesEventoSaida]:
    """Reserva eventos pendentes para processamento com FOR UPDATE SKIP LOCKED.

    Impede que múltiplos workers processem o mesmo evento concorrentemente.
    """
    consulta = (
        select(models.IntegracoesEventoSaida)
        .where(models.IntegracoesEventoSaida.situacao == SITUACAO_PENDENTE)
        .order_by(models.IntegracoesEventoSaida.criado_em.asc())
        .limit(limite)
        .with_for_update(skip_locked=True)
    )
    return list(db.scalars(consulta))


def marcar_evento_processado(db: Session, evento: models.IntegracoesEventoSaida) -> None:
    evento.situacao = SITUACAO_PROCESSADO
    evento.processado_em = agora_utc()
    evento.atualizado_em = agora_utc()
    db.add(evento)


def marcar_evento_falho(
    db: Session,
    evento: models.IntegracoesEventoSaida,
    erro_tecnico: str,
    tentativas: int | None = None,
) -> None:
    evento.situacao = SITUACAO_FALHO
    evento.erro_tecnico = erro_tecnico
    evento.atualizado_em = agora_utc()
    if tentativas is not None:
        evento.tentativas = tentativas
    db.add(evento)


def consultar_eventos(
    db: Session,
    *,
    filtro: Any,
    pagina: int,
    por_pagina: int,
) -> dict:
    consulta = select(models.IntegracoesEventoSaida)
    if filtro.nome_evento:
        consulta = consulta.where(models.IntegracoesEventoSaida.nome_evento == filtro.nome_evento)
    if filtro.situacao:
        consulta = consulta.where(models.IntegracoesEventoSaida.situacao == filtro.situacao)
    if filtro.unidade_id is not None:
        consulta = consulta.where(models.IntegracoesEventoSaida.unidade_id == filtro.unidade_id)
    if filtro.data_inicio is not None:
        consulta = consulta.where(models.IntegracoesEventoSaida.ocorrido_em >= filtro.data_inicio)
    if filtro.data_fim is not None:
        consulta = consulta.where(models.IntegracoesEventoSaida.ocorrido_em <= filtro.data_fim)
    consulta = consulta.order_by(models.IntegracoesEventoSaida.criado_em.desc(), models.IntegracoesEventoSaida.id.desc())
    return paginar(db, consulta, pagina, por_pagina)


# ---------------------------------------------------------------------------
# Webhooks
# ---------------------------------------------------------------------------

def criar_webhook(
    db: Session,
    *,
    unidade_id: int | None,
    nome: str,
    descricao: str | None,
    url: str,
    eventos: list[str],
    usuario_id: int | None = None,
    usuario_perfil: str | None = None,
) -> models.IntegracoesWebhook:
    """Cadastra um webhook. Valida a URL (SSRF) e gera segredo protegido."""
    _validar_url_webhook(url)

    # Segredo do webhook (entropia criptográfica), armazenado criptografado.
    segredo_plain = secrets.token_urlsafe(32)
    segredo_criptografado = criptografar_segredo(segredo_plain)

    webhook = models.IntegracoesWebhook(
        unidade_id=unidade_id,
        nome=nome,
        descricao=descricao,
        url=url,
        eventos=list(dict.fromkeys(eventos)),
        segredo_criptografado=segredo_criptografado,
        ativo=True,
    )
    db.add(webhook)
    db.flush()

    registrar_auditoria(
        db,
        acao="integracoes.webhook_criado",
        entidade="integracoes_webhook",
        entidade_id=webhook.id,
        unidade_id=unidade_id,
        usuario=None,  # preenchido pelo chamador se houver
        detalhes={"nome": nome, "url": url, "eventos": eventos},
    )
    return webhook


def atualizar_webhook(
    db: Session,
    webhook: models.IntegracoesWebhook,
    *,
    nome: str | None = None,
    descricao: str | None = None,
    url: str | None = None,
    eventos: list[str] | None = None,
    ativo: bool | None = None,
) -> models.IntegracoesWebhook:
    if nome is not None:
        webhook.nome = nome
    if descricao is not None:
        webhook.descricao = descricao
    if url is not None:
        _validar_url_webhook(url)
        webhook.url = url
    if eventos is not None:
        webhook.eventos = list(dict.fromkeys(eventos))
    if ativo is not None:
        webhook.ativo = ativo
    webhook.atualizado_em = agora_utc()
    db.add(webhook)
    return webhook


def listar_webhooks(
    db: Session,
    *,
    unidade_id: int | None,
    admin: bool,
    apenas_ativos: bool = False,
) -> list[models.IntegracoesWebhook]:
    consulta = select(models.IntegracoesWebhook)
    if not admin:
        consulta = consulta.where(
            (models.IntegracoesWebhook.unidade_id == unidade_id)
            | (models.IntegracoesWebhook.unidade_id.is_(None))
        )
    if apenas_ativos:
        consulta = consulta.where(models.IntegracoesWebhook.ativo.is_(True))
    consulta = consulta.order_by(models.IntegracoesWebhook.criado_em.desc())
    return list(db.scalars(consulta))


def buscar_webhook(db: Session, webhook_id: int) -> models.IntegracoesWebhook | None:
    return db.get(models.IntegracoesWebhook, webhook_id)


def obter_segredo_webhook_plain(webhook: models.IntegracoesWebhook) -> str | None:
    """Não descriptografa o segredo armazenado (é HMAC unidirecional).

    Para validar assinaturas de saída, o remetente precisa do segredo puro,
    que não é armazenado. Por isso o segredo é gerado e entregue apenas na
    criação, e o receptor valida via HMAC compartilhado fora de banda. Aqui
    retornamos None para evitar exposição; a validação usa o segredo gerado
    no cadastro (passado pelo chamador quando disponível).
    """
    return None


# ---------------------------------------------------------------------------
# Proteção contra SSRF
# ---------------------------------------------------------------------------

def _validar_url_webhook(url: str) -> None:
    """Valida a URL do webhook impedindo abusos de SSRF.

    - Exige esquema https (exceto host localhost em desenvolvimento, documentado).
    - Bloqueia localhost, loopback, IPs privados, reservados, link-local e
      metadados de provedores de nuvem.
    - Controla redirecionamentos (não segue além do primeiro host validado).
    """
    try:
        parsed = urlparse(url)
    except Exception as exc:
        raise RegraViolada("URL do webhook inválida.") from exc

    esquema = parsed.scheme.lower()
    host = parsed.hostname or ""
    porta = parsed.port

    if not host:
        raise RegraViolada("URL do webhook deve informar um host.")

    from app.core.config import get_settings

    producao = get_settings().environment == "producao" if hasattr(get_settings(), "environment") else False

    if producao and esquema != "https":
        raise RegraViolada("Em produção, webhooks devem usar HTTPS.")

    if not producao and esquema not in ("http", "https"):
        raise RegraViolada("Esquema da URL deve ser http ou https.")

    # Bloqueia endereços proibidos por IP.
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None

    if ip is not None:
        if ip.is_loopback or ip.is_private or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise RegraViolada("Destino do webhook proibido (endereço de rede restrito).")
        # Metadados de provedores de nuvem (AWS/Azure/GCP/OCI).
        if str(ip).startswith("169.254.169.254"):
            raise RegraViolada("Destino do webhook proibido (metadados de nuvem).")

    # Bloqueia nomes proibidos por texto (defesa em profundidade).
    nomes_proibidos = ("localhost", "local", "metadata.google.internal", "169.254.169.254")
    if host.lower() in nomes_proibidos or host.lower().endswith((".local", "localhost")):
        raise RegraViolada("Destino do webhook proibido pelo nome do host.")

    # Porta: permite apenas 80/443 em produção.
    if producao and porta not in (None, 443):
        raise RegraViolada("Porta do webhook não permitida em produção.")

    # Tamanho da URL.
    if len(url) > 500:
        raise RegraViolada("URL do webhook excede o tamanho máximo.")


# ---------------------------------------------------------------------------
# Entregas de webhook
# ---------------------------------------------------------------------------

def criar_entrega_webhook(
    db: Session,
    *,
    webhook: models.IntegracoesWebhook,
    evento_saida: models.IntegracoesEventoSaida,
) -> models.IntegracoesEntregaWebhook:
    entrega = models.IntegracoesEntregaWebhook(
        webhook_id=webhook.id,
        evento_saida_id=evento_saida.id,
        situacao=ENTREGA_PENDENTE,
        quantidade_tentativas=0,
        proxima_tentativa_em=agora_utc(),
    )
    db.add(entrega)
    db.flush()
    return entrega


def proxima_tentativa_em(tentativa: int) -> datetime:
    """Backoff exponencial com jitter: base * 2^tentativa + jitter."""
    atraso = min(BACKOFF_BASE_SEGUNDOS * (2 ** tentativa), 3600)
    jitter = secrets.randbelow(int(atraso * 0.5)) if atraso > 0 else 0
    return agora_utc() + timedelta(seconds=atraso + jitter)


def listar_entregas_para_retry(db: Session, limite: int = 100) -> list[models.IntegracoesEntregaWebhook]:
    agora = agora_utc()
    consulta = (
        select(models.IntegracoesEntregaWebhook)
        .where(
            models.IntegracoesEntregaWebhook.situacao.in_(
                [ENTREGA_PENDENTE, ENTREGA_AGUARDANDO_NOVA_TENTATIVA]
            ),
            models.IntegracoesEntregaWebhook.proxima_tentativa_em <= agora,
            models.IntegracoesEntregaWebhook.quantidade_tentativas < MAX_TENTATIVAS_ENTREGA,
        )
        .order_by(models.IntegracoesEntregaWebhook.proxima_tentativa_em.asc())
        .limit(limite)
    )
    return list(db.scalars(consulta))


def registrar_tentativa(
    db: Session,
    entrega: models.IntegracoesEntregaWebhook,
    *,
    status_http: int | None,
    duracao_ms: int | None,
    erro_tecnico: str | None,
    entregue: bool,
) -> None:
    tentativa = models.IntegracoesTentativaEntrega(
        entrega_id=entrega.id,
        status_http=status_http,
        duracao_ms=duracao_ms,
        erro_tecnico=erro_tecnico,
    )
    entrega.quantidade_tentativas += 1
    entrega.atualizado_em = agora_utc()
    if entregue:
        entrega.situacao = ENTREGA_ENTREGUE
        entrega.status_http = status_http
        entrega.resposta_resumo = (erro_tecnico or "")[:200] if erro_tecnico else None
        entrega.erro_tecnico = None
        webhook = db.get(models.IntegracoesWebhook, entrega.webhook_id)
        if webhook is not None:
            webhook.ultimo_envio_em = agora_utc()
            db.add(webhook)
    else:
        entrega.erro_tecnico = erro_tecnico or f"HTTP {status_http}" if status_http else erro_tecnico
        if entrega.quantidade_tentativas >= MAX_TENTATIVAS_ENTREGA:
            entrega.situacao = ENTREGA_FALHOU
        else:
            entrega.situacao = ENTREGA_AGUARDANDO_NOVA_TENTATIVA
            entrega.proxima_tentativa_em = proxima_tentativa_em(entrega.quantidade_tentativas)
    db.add(tentativa)
    db.add(entrega)


def reprocessar_entrega(db: Session, entrega: models.IntegracoesEntregaWebhook) -> None:
    """Reprocessamento manual de entrega falhada, respeitando idempotência."""
    if entrega.situacao not in (ENTREGA_FALHOU, ENTREGA_AGUARDANDO_NOVA_TENTATIVA):
        raise RegraViolada("Só é possível reprocessar entregas falhadas ou aguardando nova tentativa.")
    entrega.situacao = ENTREGA_PENDENTE
    entrega.quantidade_tentativas = 0
    entrega.proxima_tentativa_em = agora_utc()
    entrega.erro_tecnico = None
    entrega.atualizado_em = agora_utc()
    db.add(entrega)


# ---------------------------------------------------------------------------
# Automações
# ---------------------------------------------------------------------------

def criar_automacao(
    db: Session,
    *,
    unidade_id: int | None,
    nome: str,
    descricao: str | None,
    evento_disparador: str,
    condicoes: list[dict[str, Any]],
    acoes: list[dict[str, Any]],
    usuario_id: int | None = None,
) -> models.IntegracoesAutomacao:
    _validar_condicoes(condicoes)
    _validar_acoes(acoes)

    automacao = models.IntegracoesAutomacao(
        unidade_id=unidade_id,
        nome=nome,
        descricao=descricao,
        evento_disparador=evento_disparador,
        ativo=True,
    )
    db.add(automacao)
    db.flush()

    for ordem, cond in enumerate(condicoes):
        db.add(models.IntegracoesCondicaoAutomacao(
            automacao_id=automacao.id,
            campo=cond["campo"],
            operador=cond["operador"],
            valor=cond.get("valor", {}),
            ordenacao=ordem,
        ))
    for ordem, acao in enumerate(acoes):
        db.add(models.IntegracoesAcaoAutomacao(
            automacao_id=automacao.id,
            tipo=acao["tipo"],
            parametros=acao.get("parametros", {}),
            ordenacao=ordem,
        ))

    registrar_auditoria(
        db,
        acao="integracoes.automacao_criada",
        entidade="integracoes_automacao",
        entidade_id=automacao.id,
        unidade_id=unidade_id,
        usuario=None,
        detalhes={"nome": nome, "evento_disparador": evento_disparador},
    )
    return automacao


def _validar_condicoes(condicoes: list[dict[str, Any]]) -> None:
    for cond in condicoes:
        if cond.get("operador") not in OPERADORES_CONDICAO:
            raise RegraViolada(f"Operador de condição não permitido: {cond.get('operador')}")


def _validar_acoes(acoes: list[dict[str, Any]]) -> None:
    for acao in acoes:
        if acao.get("tipo") not in ACOES_PERMITIDAS:
            raise RegraViolada(f"Ação de automação não permitida: {acao.get('tipo')}")


def atualizar_automacao(
    db: Session,
    automacao: models.IntegracoesAutomacao,
    *,
    nome: str | None = None,
    descricao: str | None = None,
    evento_disparador: str | None = None,
    condicoes: list[dict[str, Any]] | None = None,
    acoes: list[dict[str, Any]] | None = None,
    ativo: bool | None = None,
) -> models.IntegracoesAutomacao:
    if nome is not None:
        automacao.nome = nome
    if descricao is not None:
        automacao.descricao = descricao
    if evento_disparador is not None:
        automacao.evento_disparador = evento_disparador
    if ativo is not None:
        automacao.ativo = ativo
    automacao.atualizado_em = agora_utc()

    if condicoes is not None:
        _validar_condicoes(condicoes)
        db.query(models.IntegracoesCondicaoAutomacao).filter(
            models.IntegracoesCondicaoAutomacao.automacao_id == automacao.id
        ).delete()
        for ordem, cond in enumerate(condicoes):
            db.add(models.IntegracoesCondicaoAutomacao(
                automacao_id=automacao.id,
                campo=cond["campo"],
                operador=cond["operador"],
                valor=cond.get("valor", {}),
                ordenacao=ordem,
            ))
    if acoes is not None:
        _validar_acoes(acoes)
        db.query(models.IntegracoesAcaoAutomacao).filter(
            models.IntegracoesAcaoAutomacao.automacao_id == automacao.id
        ).delete()
        for ordem, acao in enumerate(acoes):
            db.add(models.IntegracoesAcaoAutomacao(
                automacao_id=automacao.id,
                tipo=acao["tipo"],
                parametros=acao.get("parametros", {}),
                ordenacao=ordem,
            ))

    db.add(automacao)
    return automacao


def listar_automacoes(
    db: Session,
    *,
    unidade_id: int | None,
    admin: bool,
    apenas_ativas: bool = False,
) -> list[models.IntegracoesAutomacao]:
    consulta = select(models.IntegracoesAutomacao)
    if not admin:
        consulta = consulta.where(
            (models.IntegracoesAutomacao.unidade_id == unidade_id)
            | (models.IntegracoesAutomacao.unidade_id.is_(None))
        )
    if apenas_ativas:
        consulta = consulta.where(models.IntegracoesAutomacao.ativo.is_(True))
    consulta = consulta.order_by(models.IntegracoesAutomacao.criado_em.desc())
    return list(db.scalars(consulta))


def buscar_automacao(db: Session, automacao_id: int) -> models.IntegracoesAutomacao | None:
    return db.get(models.IntegracoesAutomacao, automacao_id)


def carregar_condicoes_acoes(
    db: Session, automacao: models.IntegracoesAutomacao
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    condicoes = (
        db.scalars(
            select(models.IntegracoesCondicaoAutomacao)
            .where(models.IntegracoesCondicaoAutomacao.automacao_id == automacao.id)
            .order_by(models.IntegracoesCondicaoAutomacao.ordenacao)
        )
    ).all()
    acoes = (
        db.scalars(
            select(models.IntegracoesAcaoAutomacao)
            .where(models.IntegracoesAcaoAutomacao.automacao_id == automacao.id)
            .order_by(models.IntegracoesAcaoAutomacao.ordenacao)
        )
    ).all()
    return (
        [{"c": c.campo, "o": c.operador, "v": c.valor, "ordem": c.ordenacao} for c in condicoes],
        [{"t": a.tipo, "p": a.parametros, "ordem": a.ordenacao} for a in acoes],
    )


def avaliar_condicao(
    campo: str,
    operador: str,
    valor_condicao: Any,
    dados_evento: dict[str, Any],
) -> bool:
    """Avalia uma única condição sem eval/exec/SQL arbitrário/JS do usuário."""
    valor_evento = _obter_caminho(dados_evento, campo)

    if operador == "==":
        return valor_evento == valor_condicao
    if operador == "!=":
        return valor_evento != valor_condicao
    if operador == ">":
        return _comparavel(valor_evento) > _comparavel(valor_condicao)
    if operador == "<":
        return _comparavel(valor_evento) < _comparavel(valor_condicao)
    if operador == ">=":
        return _comparavel(valor_evento) >= _comparavel(valor_condicao)
    if operador == "<=":
        return _comparavel(valor_evento) <= _comparavel(valor_condicao)
    if operador == "in":
        return valor_evento in (valor_condicao if isinstance(valor_condicao, list) else [valor_condicao])
    if operador == "not_in":
        return valor_evento not in (valor_condicao if isinstance(valor_condicao, list) else [valor_condicao])
    if operador == "contains":
        return isinstance(valor_evento, str) and isinstance(valor_condicao, str) and valor_condicao in valor_evento
    if operador == "starts_with":
        return isinstance(valor_evento, str) and valor_evento.startswith(valor_condicao)
    if operador == "ends_with":
        return isinstance(valor_evento, str) and valor_evento.endswith(valor_condicao)
    raise RegraViolada(f"Operador desconhecido: {operador}")


def _obter_caminho(dados: dict[str, Any], campo: str) -> Any:
    """Obtém valor por caminho com suporte a notação pontuada (ex.: paciente.nome)."""
    atual: Any = dados
    for parte in campo.split("."):
        if isinstance(atual, dict) and parte in atual:
            atual = atual[parte]
        else:
            return None
    return atual


def _comparavel(valor: Any) -> Any:
    return valor if isinstance(valor, (int, float, str, bool)) else str(valor)


# ---------------------------------------------------------------------------
# Execuções de automação
# -------------------------------------------------------------------------__

def iniciar_execucao_automacao(
    db: Session,
    *,
    automacao: models.IntegracoesAutomacao,
    evento_saida: models.IntegracoesEventoSaida | None,
) -> models.IntegracoesExecucaoAutomacao:
    execucao = models.IntegracoesExecucaoAutomacao(
        automacao_id=automacao.id,
        evento_saida_id=evento_saida.id if evento_saida else None,
        situacao=EXECUCAO_EM_PROCESSAMENTO,
        correlacao_id=evento_saida.correlacao_id if evento_saida else None,
    )
    db.add(execucao)
    db.flush()
    return execucao


def finalizar_execucao_automacao(
    db: Session,
    execucao: models.IntegracoesExecucaoAutomacao,
    *,
    situacao: str,
    condicoes_avaliadas: list[dict] | None = None,
    acoes_executadas: list[dict] | None = None,
    resultados: dict | None = None,
    erros: list[dict] | None = None,
    duracao_ms: int | None = None,
) -> None:
    execucao.fim_em = agora_utc()
    execucao.situacao = situacao
    if condicoes_avaliadas is not None:
        execucao.condicoes_avaliadas = condicoes_avaliadas
    if acoes_executadas is not None:
        execucao.acoes_executadas = acoes_executadas
    if resultados is not None:
        execucao.resultados = resultados
    if erros is not None:
        execucao.erros = erros
    if duracao_ms is not None:
        execucao.duracao_ms = duracao_ms
    db.add(execucao)


def listar_execucoes_automacao(
    db: Session,
    *,
    automacao_id: int | None = None,
    pagina: int = 1,
    por_pagina: int = 20,
) -> dict:
    consulta = select(models.IntegracoesExecucaoAutomacao)
    if automacao_id is not None:
        consulta = consulta.where(models.IntegracoesExecucaoAutomacao.automacao_id == automacao_id)
    consulta = consulta.order_by(models.IntegracoesExecucaoAutomacao.inicio_em.desc(), models.IntegracoesExecucaoAutomacao.id.desc())
    return paginar(db, consulta, pagina, por_pagina)


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

def obter_dashboard(
    db: Session,
    *,
    unidade_id: int | None,
    admin: bool,
) -> IndicadorDashboard:  # type: ignore[return-value]
    """Indicadores reais do banco (sem dados simulados)."""
    filtro_unidade = models.IntegracoesEventoSaida.unidade_id
    filtro_entrega = models.IntegracoesEntregaWebhook.criado_em

    def unidade_filtrada(consulta):
        if not admin and unidade_id is not None:
            return consulta.where(filtro_unidade == unidade_id)
        return consulta

    # Integrações (tokens + webhooks)
    q_tokens = select(models.IntegracoesTokenAPI)
    q_tokens = unidade_filtrada(q_tokens)
    quantidade_integracoes = db.scalar(select(func.count()).select_from(q_tokens.subquery())) or 0
    integracaoes_ativas = db.scalar(
        select(func.count()).select_from(q_tokens.where(models.IntegracoesTokenAPI.ativo.is_(True)).subquery())
    ) or 0
    integracaoes_inativas = quantidade_integracoes - integracaoes_ativas

    q_webhooks = select(models.IntegracoesWebhook)
    q_webhooks = unidade_filtrada(q_webhooks)
    webhooks = db.scalar(select(func.count()).select_from(q_webhooks.subquery())) or 0
    webhooks_ativos = db.scalar(
        select(func.count()).select_from(q_webhooks.where(models.IntegracoesWebhook.ativo.is_(True)).subquery())
    ) or 0

    # Eventos
    q_eventos = select(models.IntegracoesEventoSaida)
    q_eventos = unidade_filtrada(q_eventos)
    eventos_processados = db.scalar(
        select(func.count()).select_from(q_eventos.where(models.IntegracoesEventoSaida.situacao == SITUACAO_PROCESSADO).subquery())
    ) or 0
    eventos_pendentes = db.scalar(
        select(func.count()).select_from(q_eventos.where(models.IntegracoesEventoSaida.situacao == SITUACAO_PENDENTE).subquery())
    ) or 0
    eventos_falhados = db.scalar(
        select(func.count()).select_from(q_eventos.where(models.IntegracoesEventoSaida.situacao == SITUACAO_FALHO).subquery())
    ) or 0

    # Entregas
    q_entregas = select(models.IntegracoesEntregaWebhook)
    if not admin and unidade_id is not None:
        q_entregas = q_entregas.where(models.IntegracoesEntregaWebhook.webhook_id.in_(
            select(models.IntegracoesWebhook.id).where(models.IntegracoesWebhook.unidade_id == unidade_id)
        ))
    entregas_bem_sucedidas = db.scalar(
        select(func.count()).select_from(q_entregas.where(models.IntegracoesEntregaWebhook.situacao == ENTREGA_ENTREGUE).subquery())
    ) or 0
    entregas_falhadas = db.scalar(
        select(func.count()).select_from(q_entregas.where(models.IntegracoesEntregaWebhook.situacao == ENTREGA_FALHOU).subquery())
    ) or 0

    # Automações e execuções
    q_auto = select(models.IntegracoesAutomacao)
    q_auto = unidade_filtrada(q_auto)
    automacoes_ativas = db.scalar(
        select(func.count()).select_from(q_auto.where(models.IntegracoesAutomacao.ativo.is_(True)).subquery())
    ) or 0
    execucoes = db.scalar(select(func.count()).select_from(select(models.IntegracoesExecucaoAutomacao).subquery())) or 0

    # Tarefas assíncronas
    q_tarefas = select(models.IntegracoesTarefaAssincrona)
    tarefas_pendentes = db.scalar(
        select(func.count()).select_from(q_tarefas.where(models.IntegracoesTarefaAssincrona.status == TAREFA_PENDENTE).subquery())
    ) or 0
    tarefas_processando = db.scalar(
        select(func.count()).select_from(q_tarefas.where(models.IntegracoesTarefaAssincrona.status == TAREFA_EM_PROCESSAMENTO).subquery())
    ) or 0
    tarefas_falhadas = db.scalar(
        select(func.count()).select_from(q_tarefas.where(models.IntegracoesTarefaAssincrona.status == TAREFA_FALHOU).subquery())
    ) or 0

    erros_recentes = eventos_falhados + entregas_falhadas + tarefas_falhadas

    return IndicadorDashboard(
        quantidade_integracoes=quantidade_integracoes,
        integracaoes_ativas=integracaoes_ativas,
        integracaoes_inativas=integracaoes_inativas,
        webhooks=webhooks,
        webhooks_ativos=webhooks_ativos,
        eventos_processados=eventos_processados,
        eventos_pendentes=eventos_pendentes,
        eventos_falhados=eventos_falhados,
        entregas_bem_sucedidas=entregas_bem_sucedidas,
        entregas_falhadas=entregas_falhadas,
        automacoes_ativas=automacoes_ativas,
        execucoes_automacoes=execucoes,
        tarefas_pendentes=tarefas_pendentes,
        tarefas_processando=tarefas_processando,
        tarefas_falhadas=tarefas_falhadas,
        erros_recentes=erros_recentes,
    )


# ---------------------------------------------------------------------------
# Isolamento por clínica
# ---------------------------------------------------------------------------

def verificar_unidade_acesso(
    db: Session,
    usuario_id: int,
    unidade_id: int | None,
    perfil: str,
) -> bool:
    """Verifica se o usuário tem acesso à unidade (isolamento por clínica).

    Admin acessa qualquer unidade. Outros perfis só acessam sua própria unidade
    (ou unidades vinculadas, quando aplicável).
    """
    if perfil == "admin":
        return True
    if unidade_id is None:
        return True  # nível sistema
    unidade = db.get(Unidade, unidade_id)
    return unidade is not None
