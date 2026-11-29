"""Repasses e comissões dos profissionais (SPEC/2026-11-28-repasses-profissionais.md).

Regras por profissional × unidade (percentual ou fixo, com vigência); repasses gerados
automaticamente (um por consulta, com snapshot do cálculo) e ajustes (débitos) decorrentes
de estorno após liquidação. Nenhum registro financeiro é apagado ou reescrito.
"""
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

SITUACOES_REPASSE = ("pendente", "liquidado", "cancelado")
TIPOS_REGRA = ("percentual", "fixo")
SITUACOES_AJUSTE = ("pendente", "compensado")
TIPOS_AJUSTE = ("debito_estorno",)


class RegraRepasse(Base):
    __tablename__ = "regras_repasses"
    __table_args__ = (
        CheckConstraint("tipo IN ('percentual','fixo')", name="ck_regras_repasses_tipo"),
        CheckConstraint("percentual IS NULL OR percentual BETWEEN 1 AND 100", name="ck_regras_repasses_percentual"),
        CheckConstraint("valor_fixo_centavos IS NULL OR valor_fixo_centavos > 0", name="ck_regras_repasses_fixo"),
        CheckConstraint(
            "(tipo = 'percentual') = (percentual IS NOT NULL)", name="ck_regras_repasses_exclusivo_percentual"
        ),
        CheckConstraint(
            "(tipo = 'fixo') = (valor_fixo_centavos IS NOT NULL)", name="ck_regras_repasses_exclusivo_fixo"
        ),
        CheckConstraint(
            "vigencia_fim IS NULL OR vigencia_fim >= vigencia_inicio", name="ck_regras_repasses_vigencia"
        ),
        Index("ix_regras_repasses_profissional_unidade", "profissional_id", "unidade_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    profissional_id: Mapped[int] = mapped_column(ForeignKey("profissionais.id", ondelete="RESTRICT"))
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id", ondelete="RESTRICT"))
    tipo: Mapped[str] = mapped_column(String(20))
    percentual: Mapped[int | None] = mapped_column(Integer)
    valor_fixo_centavos: Mapped[int | None] = mapped_column(Integer)
    vigencia_inicio: Mapped[date] = mapped_column(Date)
    vigencia_fim: Mapped[date | None] = mapped_column(Date)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    atualizado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Repasse(Base):
    """Um repasse por consulta (unique), imutável; só transições de situação previstas."""

    __tablename__ = "repasses"
    __table_args__ = (
        CheckConstraint("situacao IN ('pendente','liquidado','cancelado')", name="ck_repasses_situacao"),
        CheckConstraint("tipo_aplicado IN ('percentual','fixo')", name="ck_repasses_tipo_aplicado"),
        CheckConstraint("valor_recebido_centavos >= 0", name="ck_repasses_valor_recebido"),
        CheckConstraint("valor_repasse_centavos >= 0", name="ck_repasses_valor_repasse"),
        Index("ix_repasses_profissional_criado", "profissional_id", "criado_em"),
        Index("ix_repasses_unidade_criado", "unidade_id", "criado_em"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    consulta_id: Mapped[int] = mapped_column(ForeignKey("consultas.id", ondelete="CASCADE"), unique=True)
    profissional_id: Mapped[int] = mapped_column(ForeignKey("profissionais.id", ondelete="RESTRICT"))
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id", ondelete="RESTRICT"))
    regra_id: Mapped[int] = mapped_column(ForeignKey("regras_repasses.id", ondelete="RESTRICT"))
    # snapshot do cálculo (nunca reescrito)
    valor_recebido_centavos: Mapped[int] = mapped_column(Integer)
    tipo_aplicado: Mapped[str] = mapped_column(String(20))
    percentual_aplicado: Mapped[int | None] = mapped_column(Integer)
    valor_fixo_aplicado_centavos: Mapped[int | None] = mapped_column(Integer)
    valor_repasse_centavos: Mapped[int] = mapped_column(Integer)
    situacao: Mapped[str] = mapped_column(String(20), index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    liquidado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    liquidado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))
    liquidado_valor_centavos: Mapped[int | None] = mapped_column(Integer)
    cancelado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AjusteRepasse(Base):
    """Débito/ajuste (estorno após liquidação). Nunca altera o repasse original."""

    __tablename__ = "ajustes_repasses"
    __table_args__ = (
        CheckConstraint("tipo IN ('debito_estorno')", name="ck_ajustes_repasses_tipo"),
        CheckConstraint("valor_centavos > 0", name="ck_ajustes_repasses_valor"),
        CheckConstraint("situacao IN ('pendente','compensado')", name="ck_ajustes_repasses_situacao"),
        Index("ix_ajustes_repasses_repasse", "repasse_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    repasse_id: Mapped[int] = mapped_column(ForeignKey("repasses.id", ondelete="RESTRICT"))
    tipo: Mapped[str] = mapped_column(String(30))
    valor_centavos: Mapped[int] = mapped_column(Integer)
    situacao: Mapped[str] = mapped_column(String(20))
    motivo: Mapped[str] = mapped_column(String(200))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    compensado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    compensado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))
