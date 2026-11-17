"""Lista de espera inteligente: inscrições do paciente e ofertas de vaga liberada."""
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.agendamento.models import Consulta
from app.auth.models import Usuario
from app.clinicas.models import Especialidade, Profissional, TipoConsulta, Unidade
from app.core.db import Base

STATUS_INSCRICAO = ("ativa", "cancelada", "expirada")
STATUS_OFERTA = ("pendente", "aceita", "recusada", "expirada", "indisponivel")
PERIODOS = ("manha", "tarde", "noite")


class InscricaoEspera(Base):
    __tablename__ = "inscricoes_espera"
    __table_args__ = (
        CheckConstraint(f"status IN {STATUS_INSCRICAO}", name="ck_inscricoes_status"),
        CheckConstraint(f"periodo IS NULL OR periodo IN {PERIODOS}", name="ck_inscricoes_periodo"),
        CheckConstraint("data_inicio <= data_fim", name="ck_inscricoes_datas"),
        # uma inscrição ativa por paciente com os mesmos critérios completos
        # (COALESCE: Postgres trata NULLs como distintos em índices únicos)
        Index(
            "uq_inscricoes_ativas",
            "paciente_id",
            "especialidade_id",
            text("COALESCE(tipo_consulta_id, 0)"),
            text("COALESCE(profissional_id, 0)"),
            text("COALESCE(unidade_id, 0)"),
            "data_inicio",
            "data_fim",
            "periodo",
            unique=True,
            postgresql_where=text("status = 'ativa'"),
        ),
        Index("ix_inscricoes_espera_status_data_fim", "status", "data_fim"),
        Index("ix_inscricoes_espera_especialidade_status", "especialidade_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    paciente_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    especialidade_id: Mapped[int] = mapped_column(ForeignKey("especialidades.id"))
    tipo_consulta_id: Mapped[int | None] = mapped_column(ForeignKey("tipos_consulta.id"))
    profissional_id: Mapped[int | None] = mapped_column(ForeignKey("profissionais.id"))
    unidade_id: Mapped[int | None] = mapped_column(ForeignKey("unidades.id"))
    data_inicio: Mapped[date] = mapped_column(Date)
    data_fim: Mapped[date] = mapped_column(Date)
    periodo: Mapped[str | None] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), default="ativa")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    paciente: Mapped[Usuario] = relationship(lazy="joined")
    especialidade: Mapped[Especialidade] = relationship(lazy="joined")
    tipo_consulta: Mapped[TipoConsulta | None] = relationship(lazy="joined")
    profissional: Mapped[Profissional | None] = relationship(lazy="joined")
    unidade: Mapped[Unidade | None] = relationship(lazy="joined")


class OfertaVaga(Base):
    __tablename__ = "ofertas_vaga"
    __table_args__ = (
        CheckConstraint(f"status IN {STATUS_OFERTA}", name="ck_ofertas_status"),
        CheckConstraint("inicio < fim", name="ck_ofertas_intervalo"),
        # cada paciente recebe no máximo uma oferta por vaga liberada
        UniqueConstraint("inscricao_id", "consulta_origem_id", name="uq_ofertas_inscricao_vaga"),
        # rede extra no banco para ofertas pendentes no mesmo horário exato do mesmo profissional;
        # a proteção geral de sobreposição é feita sob o lock do profissional (ver service)
        Index(
            "uq_ofertas_pendentes_inicio",
            "profissional_id",
            "inicio",
            unique=True,
            postgresql_where=text("status = 'pendente'"),
        ),
        Index("ix_ofertas_vaga_status_expiracao", "status", "expira_em"),
        Index("ix_ofertas_vaga_consulta_origem_id", "consulta_origem_id"),
        Index("ix_ofertas_vaga_profissional_id", "profissional_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    inscricao_id: Mapped[int] = mapped_column(ForeignKey("inscricoes_espera.id", ondelete="CASCADE"), index=True)
    consulta_origem_id: Mapped[int] = mapped_column(ForeignKey("consultas.id"))
    consulta_criada_id: Mapped[int | None] = mapped_column(ForeignKey("consultas.id"))
    profissional_id: Mapped[int] = mapped_column(ForeignKey("profissionais.id"))
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"))
    tipo_consulta_id: Mapped[int] = mapped_column(ForeignKey("tipos_consulta.id"))
    inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fim: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="pendente")
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    respondida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    inscricao: Mapped[InscricaoEspera] = relationship(lazy="joined")
    profissional: Mapped[Profissional] = relationship(lazy="joined")
    unidade: Mapped[Unidade] = relationship(lazy="joined")
    tipo_consulta: Mapped[TipoConsulta] = relationship(lazy="joined")
