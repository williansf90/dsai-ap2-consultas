"""Agendamentos recorrentes: séries de consultas e ocorrências individuais."""
from datetime import datetime, time

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
    func,
    Index,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.auth.models import Usuario
from app.clinicas.models import Profissional, TipoConsulta, Unidade
from app.core.db import Base
from app.salas.models import Sala

STATUS_SERIE = ("ativa", "encerrada")


class SerieRecorrente(Base):
    """Cabeçalho de uma série de consultas recorrentes."""

    __tablename__ = "series_recorrentes"
    __table_args__ = (
        CheckConstraint(
            "periodicidade IN ('diaria','semanal','quinzenal','mensal')",
            name="ck_series_periodicidade",
        ),
        CheckConstraint(
            "quantidade_sessoes IS NULL OR quantidade_sessoes >= 1",
            name="ck_series_quantidade_sessoes",
        ),
        CheckConstraint(
            "data_final IS NULL OR quantidade_sessoes IS NOT NULL OR data_final IS NOT NULL",
            name="ck_series_encerramento",
        ),
        CheckConstraint(
            "(periodicidade NOT IN ('semanal','quinzenal')) "
            "OR (dias_semana IS NOT NULL AND array_length(dias_semana, 1) > 0)",
            name="ck_series_dias_semana_semanal_quinzenal",
        ),
        Index("ix_series_recorrentes_paciente_id", "paciente_id"),
        Index("ix_series_recorrentes_profissional_id", "profissional_id"),
        Index("ix_series_recorrentes_unidade_id", "unidade_id"),
        Index("ix_series_recorrentes_ativa", "ativa"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    paciente_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    profissional_id: Mapped[int] = mapped_column(
        ForeignKey("profissionais.id"), index=True
    )
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"), index=True)
    tipo_consulta_id: Mapped[int] = mapped_column(ForeignKey("tipos_consulta.id"))
    sala_id: Mapped[int | None] = mapped_column(
        ForeignKey("salas.id", ondelete="SET NULL"), nullable=True, index=True
    )
    data_inicial: Mapped[datetime] = mapped_column(Date)
    data_final: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    quantidade_sessoes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    periodicidade: Mapped[str] = mapped_column(String(20))
    dias_semana: Mapped[list[int] | None] = mapped_column(ARRAY(Integer), nullable=True)
    horario: Mapped[time] = mapped_column(Time)
    duracao_min: Mapped[int] = mapped_column(Integer)
    observacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    ativa: Mapped[bool] = mapped_column(default=True)
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    paciente: Mapped[Usuario] = relationship(foreign_keys=[paciente_id], lazy="joined")
    profissional: Mapped[Profissional] = relationship(lazy="joined")
    unidade: Mapped[Unidade] = relationship(lazy="joined")
    tipo_consulta: Mapped[TipoConsulta] = relationship(lazy="joined")
    sala: Mapped[Sala | None] = relationship(lazy="joined")
    criado_por: Mapped[Usuario] = relationship(foreign_keys=[criado_por_id], lazy="joined")


# Consulta.serie_id is added to the existing Consulta model via migration;
# the relationship is declared here for ORM convenience but the column
# exists on the Consultas table in agendamento/models.py.
# We do NOT redefine Consulta here — we extend it through the migration.
