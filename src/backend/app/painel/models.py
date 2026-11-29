from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class SenhaAtendimento(Base):
    """Senha gerada no check-in: única por unidade e dia (SPEC/2026-11-28-painel-de-chamadas.md)."""

    __tablename__ = "senhas_atendimento"
    __table_args__ = (
        UniqueConstraint("consulta_id", name="uq_senhas_atendimento_consulta"),
        # rede de segurança no banco: uma senha por unidade/dia
        UniqueConstraint("unidade_id", "dia", "senha", name="uq_senhas_atendimento_unidade_dia"),
        Index("ix_senhas_atendimento_unidade_dia", "unidade_id", "dia"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    consulta_id: Mapped[int] = mapped_column(ForeignKey("consultas.id", ondelete="CASCADE"))
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id", ondelete="RESTRICT"))
    dia: Mapped[date] = mapped_column(Date)
    senha: Mapped[str] = mapped_column(String(10))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ChamadaPainel(Base):
    """Histórico append-only das chamadas feitas pelo profissional (nunca apagado)."""

    __tablename__ = "chamadas_painel"
    __table_args__ = (
        Index("ix_chamadas_painel_unidade_em", "unidade_id", "chamado_em"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    consulta_id: Mapped[int] = mapped_column(ForeignKey("consultas.id", ondelete="CASCADE"), index=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id", ondelete="RESTRICT"))
    sala_id: Mapped[int | None] = mapped_column(ForeignKey("salas.id", ondelete="SET NULL"))
    senha: Mapped[str | None] = mapped_column(String(10))
    chamado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"))
    chamado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # string para não importar o modelo do agendamento (que importa este módulo)
    consulta = relationship("app.agendamento.models.Consulta", lazy="selectin")
