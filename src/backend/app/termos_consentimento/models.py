"""Termos de consentimento: modelos, versões imutáveis e solicitações de aceite."""
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
    Index,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.clinicas.models import Unidade
from app.core.db import Base

STATUS_SOLICITACAO = ("pendente", "aceito", "recusado", "expirado")


class TermoConsentimento(Base):
    """Cabeçalho do modelo de termo de consentimento."""

    __tablename__ = "termos_consentimento"

    id: Mapped[int] = mapped_column(primary_key=True)
    # FK para versoes_termos_consentimento.id adicionada na migration
    # (referência cíclica resolvida via op.create_foreign_key).
    versao_atual_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    ativo: Mapped[bool] = mapped_column(default=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id", ondelete="CASCADE"), index=True)
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    unidade: Mapped[Unidade] = relationship(lazy="joined")
    versao_atual: Mapped["VersaoTermoConsentimento | None"] = relationship(
        "VersaoTermoConsentimento",
        lazy="joined",
        primaryjoin="TermoConsentimento.versao_atual_id == VersaoTermoConsentimento.id",
        foreign_keys=[versao_atual_id],
    )


class VersaoTermoConsentimento(Base):
    """Versão imutável de um termo de consentimento."""

    __tablename__ = "versoes_termos_consentimento"
    __table_args__ = (
        CheckConstraint("char_length(numero_versao) >= 1", name="ck_versoes_numero_versao"),
        CheckConstraint("char_length(titulo) >= 1", name="ck_versoes_titulo"),
        CheckConstraint("char_length(categoria) >= 1", name="ck_versoes_categoria"),
        CheckConstraint("char_length(conteudo) >= 1", name="ck_versoes_conteudo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    termo_id: Mapped[int] = mapped_column(
        ForeignKey("termos_consentimento.id", ondelete="CASCADE"), index=True
    )
    numero_versao: Mapped[str] = mapped_column(String(20))
    titulo: Mapped[str] = mapped_column(String(200))
    categoria: Mapped[str] = mapped_column(String(50))
    conteudo: Mapped[str] = mapped_column(Text)
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    termo: Mapped[TermoConsentimento] = relationship(lazy="joined")


class SolicitacaoAceite(Base):
    """Solicitação de aceite/recusa de um termo por um paciente."""

    __tablename__ = "solicitacoes_aceite"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pendente','aceito','recusado','expirado')", name="ck_solicitacoes_status"
        ),
        Index(
            "uq_solicitacao_pendente_por_paciente_versao",
            "paciente_id",
            "versao_termo_id",
            unique=True,
            postgresql_where=text("status = 'pendente'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    paciente_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    versao_termo_id: Mapped[int] = mapped_column(
        ForeignKey("versoes_termos_consentimento.id"), index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="pendente")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    data_expiracao: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    data_resposta: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    nome_declarado: Mapped[str | None] = mapped_column(String(120), nullable=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"), index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    paciente: Mapped["Usuario"] = relationship(foreign_keys=[paciente_id], lazy="joined")
    versao_termo: Mapped[VersaoTermoConsentimento] = relationship(lazy="joined")
    unidade: Mapped[Unidade] = relationship(lazy="joined")
