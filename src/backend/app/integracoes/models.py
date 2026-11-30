"""Modelos da Central de Integrações e Automações.

Todas as tabelas sao prefixadas com `integracoes_*`. Campos de auditoria
(`criado_em`, `atualizado_em`) usam server_default now(). Isolamento por
clinica/unidade via chaves estrangeiras quando aplicavel.
"""
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class IntegracoesTokenAPI(Base):
    """Token de API externa. So o hash SHA-256 eh armazenado."""

    __tablename__ = "integracoes_token_api"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=True, index=True
    )
    unidade_id: Mapped[int | None] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=True, index=True
    )
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    finalidade: Mapped[str] = mapped_column(String(120), nullable=False)
    escopos: Mapped[list[str]] = mapped_column(JSONB, default=list)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    expira_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revogado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ultimo_uso_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ativo: Mapped[bool] = mapped_column(default=True, index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class IntegracoesWebhook(Base):
    """Webhook: destino externo que recebe eventos do MarcaConsulta."""

    __tablename__ = "integracoes_webhook"

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int | None] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=True, index=True
    )
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    descricao: Mapped[str | None] = mapped_column(String(255), nullable=True)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    eventos: Mapped[list[str]] = mapped_column(JSONB, default=list)
    segredo_criptografado: Mapped[str] = mapped_column(String(500), nullable=False)
    ativo: Mapped[bool] = mapped_column(default=True, index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    ultimo_envio_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class IntegracoesEventoSaida(Base):
    """Evento de saida/outbox. Registrado na mesma transacao do negocio."""

    __tablename__ = "integracoes_evento_saida"
    __table_args__ = (
        CheckConstraint(
            "situacao IN ('pendente','processado','falho')",
            name="ck_integracoes_evento_saida_situacao",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome_evento: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    versao_contrato: Mapped[str] = mapped_column(String(20), nullable=False, server_default="1.0")
    ocorrido_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    unidade_id: Mapped[int | None] = mapped_column(
        ForeignKey("unidades.id", ondelete="SET NULL"), nullable=True, index=True
    )
    entidade_origem_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tipo_entidade_origem: Mapped[str | None] = mapped_column(String(60), nullable=True)
    correlacao_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    causalidade_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    chave_idempotencia: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    dados: Mapped[dict] = mapped_column(JSONB, default=dict)
    metadados: Mapped[dict] = mapped_column(JSONB, default=dict)
    situacao: Mapped[str] = mapped_column(String(30), nullable=False, default="pendente", index=True)
    processado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tentativas: Mapped[int] = mapped_column(Integer, default=0)
    erro_tecnico: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class IntegracoesEntregaWebhook(Base):
    """Entrega de um evento de saida a um webhook."""

    __tablename__ = "integracoes_entrega_webhook"
    __table_args__ = (
        CheckConstraint(
            "situacao IN ('pendente','em_processamento','entregue','falhou','aguardando_nova_tentativa','suspenso','cancelado')",
            name="ck_integracoes_entrega_webhook_situacao",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    webhook_id: Mapped[int] = mapped_column(
        ForeignKey("integracoes_webhook.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evento_saida_id: Mapped[int] = mapped_column(
        ForeignKey("integracoes_evento_saida.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status_http: Mapped[int | None] = mapped_column(Integer, nullable=True)
    resposta_resumo: Mapped[str | None] = mapped_column(Text, nullable=True)
    duracao_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quantidade_tentativas: Mapped[int] = mapped_column(Integer, default=0)
    proxima_tentativa_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    erro_tecnico: Mapped[str | None] = mapped_column(Text, nullable=True)
    situacao: Mapped[str] = mapped_column(String(30), nullable=False, default="pendente", index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class IntegracoesTentativaEntrega(Base):
    """Tentativa individual de entrega de webhook."""

    __tablename__ = "integracoes_tentativa_entrega"

    id: Mapped[int] = mapped_column(primary_key=True)
    entrega_id: Mapped[int] = mapped_column(
        ForeignKey("integracoes_entrega_webhook.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status_http: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duracao_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    erro_tecnico: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class IntegracoesAutomacao(Base):
    """Regra de automação configurável via interface."""

    __tablename__ = "integracoes_automacao"

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int | None] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=True, index=True
    )
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    descricao: Mapped[str | None] = mapped_column(String(255), nullable=True)
    evento_disparador: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    ativo: Mapped[bool] = mapped_column(default=True, index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class IntegracoesCondicaoAutomacao(Base):
    """Condicao de uma automação, avaliada com operadores permitidos."""

    __tablename__ = "integracoes_condicao_automacao"

    id: Mapped[int] = mapped_column(primary_key=True)
    automacao_id: Mapped[int] = mapped_column(
        ForeignKey("integracoes_automacao.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campo: Mapped[str] = mapped_column(String(100), nullable=False)
    operador: Mapped[str] = mapped_column(String(30), nullable=False)
    valor: Mapped[dict] = mapped_column(JSONB, default=dict)
    ordenacao: Mapped[int] = mapped_column(Integer, default=0)


class IntegracoesAcaoAutomacao(Base):
    """Acao de uma automação, executada quando as condicoes sao atendidas."""

    __tablename__ = "integracoes_acao_automacao"

    id: Mapped[int] = mapped_column(primary_key=True)
    automacao_id: Mapped[int] = mapped_column(
        ForeignKey("integracoes_automacao.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tipo: Mapped[str] = mapped_column(String(60), nullable=False)
    parametros: Mapped[dict] = mapped_column(JSONB, default=dict)
    ordenacao: Mapped[int] = mapped_column(Integer, default=0)


class IntegracoesExecucaoAutomacao(Base):
    """Execucao de uma automação disparada por um evento de saida."""

    __tablename__ = "integracoes_execucao_automacao"
    __table_args__ = (
        CheckConstraint(
            "situacao IN ('em_processamento','concluida','falhou')",
            name="ck_integracoes_execucao_automacao_situacao",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    automacao_id: Mapped[int] = mapped_column(
        ForeignKey("integracoes_automacao.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evento_saida_id: Mapped[int | None] = mapped_column(
        ForeignKey("integracoes_evento_saida.id", ondelete="SET NULL"), nullable=True, index=True
    )
    inicio_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    fim_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    situacao: Mapped[str] = mapped_column(String(30), nullable=False, default="em_processamento", index=True)
    condicoes_avaliadas: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    acoes_executadas: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    resultados: Mapped[dict] = mapped_column(JSONB, default=dict)
    erros: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    tentativas: Mapped[int] = mapped_column(Integer, default=0)
    duracao_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    correlacao_id: Mapped[str | None] = mapped_column(String(100), nullable=True)


class IntegracoesTarefaAssincrona(Base):
    """Tarefa da fila duravel do worker (PostgreSQL)."""

    __tablename__ = "integracoes_tarefa_assincrona"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pendente','em_processamento','concluida','falhou')",
            name="ck_integracoes_tarefa_assincrona_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pendente", index=True)
    reservada_por: Mapped[str | None] = mapped_column(String(100), nullable=True)
    reservada_ate: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tentativas: Mapped[int] = mapped_column(Integer, default=0)
    proxima_execucao_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    erro: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class IntegracoesConfiguracao(Base):
    """Configuracao geral da Central de Integracoes (chave-valor)."""

    __tablename__ = "integracoes_configuracao"

    chave: Mapped[str] = mapped_column(String(100), primary_key=True)
    valor: Mapped[dict] = mapped_column(JSONB, default=dict)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
