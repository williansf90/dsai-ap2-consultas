from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

PERFIS_AUDITORIA = ("paciente", "profissional", "recepcao", "admin", "sistema")


class RegistroAuditoria(Base):
    """Registro imutável de uma ação sensível. Só detalhes objetivos; sem snapshots completos."""

    __tablename__ = "registros_auditoria"
    __table_args__ = (
        CheckConstraint(f"perfil IN {PERFIS_AUDITORIA}", name="ck_registros_auditoria_perfil"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # null = operação automática (responsável: sistema)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"), index=True)
    perfil: Mapped[str] = mapped_column(String(20))  # snapshot do perfil no momento
    acao: Mapped[str] = mapped_column(String(60), index=True)
    entidade: Mapped[str] = mapped_column(String(40), index=True)
    entidade_id: Mapped[int | None] = mapped_column(Integer)
    unidade_id: Mapped[int | None] = mapped_column(ForeignKey("unidades.id", ondelete="SET NULL"), index=True)
    detalhes: Mapped[dict] = mapped_column(JSONB, default=dict)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    usuario = relationship("Usuario", lazy="joined")
    unidade = relationship("Unidade", lazy="joined")
