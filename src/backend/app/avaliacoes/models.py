"""Avaliações das consultas realizadas. Paciente e profissional derivam da consulta."""
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.agendamento.models import Consulta
from app.core.db import Base


class Avaliacao(Base):
    __tablename__ = "avaliacoes"
    __table_args__ = (
        # rede de segurança no banco: no máximo uma avaliação por consulta
        UniqueConstraint("consulta_id", name="uq_avaliacoes_consulta"),
        CheckConstraint("nota BETWEEN 1 AND 5", name="ck_avaliacoes_nota"),
        CheckConstraint("comentario IS NULL OR char_length(comentario) <= 1000",
                        name="ck_avaliacoes_comentario"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    consulta_id: Mapped[int] = mapped_column(ForeignKey("consultas.id", ondelete="CASCADE"))
    nota: Mapped[int] = mapped_column(Integer)
    comentario: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    consulta: Mapped[Consulta] = relationship(lazy="joined")
