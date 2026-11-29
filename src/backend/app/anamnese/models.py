"""Anamnese digital pré-consulta: uma linha por versão; versões submetidas são imutáveis.

SPEC/2026-11-29-anamnese-pre-consulta.md — `respostas` é autodeclarado pelo paciente e
nunca se mistura com `consultas.anotacao`; um único rascunho por consulta (índice parcial).
"""
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.auth.models import Usuario
from app.core.db import Base

STATUS_ANAMNESE = ("rascunho", "submetida")


class Anamnese(Base):
    __tablename__ = "anamneses"
    __table_args__ = (
        CheckConstraint("status IN ('rascunho','submetida')", name="ck_anamneses_status"),
        CheckConstraint("versao >= 1", name="ck_anamneses_versao"),
        CheckConstraint("jsonb_typeof(respostas) = 'object'", name="ck_anamneses_respostas_obj"),
        UniqueConstraint("consulta_id", "versao", name="uq_anamneses_consulta_versao"),
        # rede de segurança no banco: no máximo um rascunho por consulta
        Index(
            "uq_anamneses_consulta_rascunho",
            "consulta_id",
            unique=True,
            postgresql_where=text("status = 'rascunho'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    consulta_id: Mapped[int] = mapped_column(ForeignKey("consultas.id", ondelete="CASCADE"), index=True)
    versao: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="rascunho")
    respostas: Mapped[dict] = mapped_column(JSONB)
    respondido_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    atualizado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submetida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revisada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revisada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))

    respondido_por: Mapped[Usuario] = relationship(foreign_keys=[respondido_por_id], lazy="joined")
    revisada_por: Mapped[Usuario | None] = relationship(foreign_keys=[revisada_por_id], lazy="joined")
