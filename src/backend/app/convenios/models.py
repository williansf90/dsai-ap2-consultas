from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Table,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.clinicas.models import Profissional, Unidade
from app.core.db import Base

convenio_unidade = Table(
    "convenio_unidade",
    Base.metadata,
    Column("convenio_id", ForeignKey("convenios.id", ondelete="CASCADE"), primary_key=True),
    Column("unidade_id", ForeignKey("unidades.id", ondelete="CASCADE"), primary_key=True),
)

profissional_convenio = Table(
    "profissional_convenio",
    Base.metadata,
    Column("profissional_id", ForeignKey("profissionais.id", ondelete="CASCADE"), primary_key=True),
    Column("convenio_id", ForeignKey("convenios.id", ondelete="CASCADE"), primary_key=True),
)


class Convenio(Base):
    __tablename__ = "convenios"
    __table_args__ = (
        CheckConstraint("codigo_ans ~ '^[0-9]{6}$'", name="ck_convenios_ans"),
        UniqueConstraint("codigo_ans", name="uq_convenios_codigo_ans"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    nome_busca: Mapped[str] = mapped_column(String(120), index=True)
    codigo_ans: Mapped[str] = mapped_column(String(6))
    ativo: Mapped[bool] = mapped_column(default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    planos: Mapped[list["PlanoConvenio"]] = relationship(
        back_populates="convenio", cascade="all, delete-orphan", order_by="PlanoConvenio.nome", lazy="selectin"
    )
    unidades: Mapped[list[Unidade]] = relationship(secondary=convenio_unidade, order_by=Unidade.nome, lazy="selectin")
    profissionais: Mapped[list[Profissional]] = relationship(
        secondary=profissional_convenio, order_by=Profissional.nome, lazy="selectin"
    )


class PlanoConvenio(Base):
    __tablename__ = "planos_convenio"
    __table_args__ = (UniqueConstraint("convenio_id", "nome_busca", name="uq_planos_convenio"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    convenio_id: Mapped[int] = mapped_column(ForeignKey("convenios.id", ondelete="CASCADE"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    nome_busca: Mapped[str] = mapped_column(String(120))
    ativo: Mapped[bool] = mapped_column(default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    convenio: Mapped[Convenio] = relationship(back_populates="planos")


class Carteirinha(Base):
    __tablename__ = "carteirinhas"
    __table_args__ = (UniqueConstraint("paciente_id", "numero", name="uq_carteirinhas_numero"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    paciente_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    convenio_id: Mapped[int] = mapped_column(ForeignKey("convenios.id"))
    plano_id: Mapped[int] = mapped_column(ForeignKey("planos_convenio.id"))
    numero: Mapped[str] = mapped_column(String(30))
    validade: Mapped[date] = mapped_column(Date)
    ativa: Mapped[bool] = mapped_column(default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    convenio: Mapped[Convenio] = relationship(lazy="joined")
    plano: Mapped[PlanoConvenio] = relationship(lazy="joined")


class Pagamento(Base):
    __tablename__ = "pagamentos"
    __table_args__ = (
        CheckConstraint("forma IN ('cartao','pix','dinheiro')", name="ck_pagamentos_forma"),
        CheckConstraint("status IN ('pendente','pago','estornado')", name="ck_pagamentos_status"),
        CheckConstraint("valor_centavos >= 0", name="ck_pagamentos_valor"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    consulta_id: Mapped[int] = mapped_column(ForeignKey("consultas.id", ondelete="CASCADE"), unique=True)
    forma: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    valor_centavos: Mapped[int] = mapped_column(Integer)
    codigo_pix: Mapped[str | None] = mapped_column(String(200))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    pago_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    estornado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    consulta: Mapped["Consulta"] = relationship(back_populates="pagamento")  # noqa: F821 — resolvido no registry
