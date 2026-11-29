from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

TIPOS_LEMBRETE = ("24h", "2h")


class LembreteConsulta(Base):
    """Registro append-only de lembrete enviado; a unique (consulta, tipo) impede duplicidade."""

    __tablename__ = "lembretes_consulta"
    __table_args__ = (
        CheckConstraint(f"tipo IN {TIPOS_LEMBRETE}", name="ck_lembretes_tipo"),
        UniqueConstraint("consulta_id", "tipo", name="uq_lembretes_consulta"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    consulta_id: Mapped[int] = mapped_column(ForeignKey("consultas.id", ondelete="CASCADE"))
    tipo: Mapped[str] = mapped_column(String(3))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
