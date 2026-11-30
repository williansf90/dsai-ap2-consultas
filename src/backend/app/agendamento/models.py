from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.auth.models import Usuario
from app.clinicas.models import Profissional, TipoConsulta, Unidade
from app.convenios.models import Carteirinha, Pagamento
from app.core.db import Base
from app.painel.models import SenhaAtendimento
from app.recorrencia.models import SerieRecorrente
from app.salas.models import Sala

STATUS = (
    "marcada",
    "confirmada",
    "em_atendimento",
    "realizada",
    "cancelada_paciente",
    "cancelada_clinica",
    "faltou",
)
# status que ocupam o horário do profissional
STATUS_ATIVOS = ("marcada", "confirmada", "em_atendimento")


class Consulta(Base):
    __tablename__ = "consultas"
    __table_args__ = (
        CheckConstraint(f"status IN {STATUS}", name="ck_consultas_status"),
        CheckConstraint("inicio < fim", name="ck_consultas_intervalo"),
        CheckConstraint("remarcacoes BETWEEN 0 AND 2", name="ck_consultas_remarcacoes"),
        CheckConstraint("anotacao IS NULL OR char_length(anotacao) <= 5000", name="ck_consultas_anotacao"),
        CheckConstraint("forma_pagamento IN ('particular','convenio')", name="ck_consultas_forma_pagamento"),
        # rede de segurança no banco: mesmo profissional, mesmo início, só uma consulta ativa
        Index(
            "uq_consultas_profissional_inicio_ativa",
            "profissional_id",
            "inicio",
            unique=True,
            postgresql_where=text(f"status IN {STATUS_ATIVOS}"),
        ),
        # rede de segurança no banco: mesma sala, mesmo início, só uma consulta ativa
        # (SPEC/2026-11-28-gestao-de-salas-e-recursos.md)
        Index(
            "uq_consultas_sala_inicio_ativa",
            "sala_id",
            "inicio",
            unique=True,
            postgresql_where=text(f"sala_id IS NOT NULL AND status IN {STATUS_ATIVOS}"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    paciente_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    profissional_id: Mapped[int] = mapped_column(ForeignKey("profissionais.id"), index=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"), index=True)
    tipo_consulta_id: Mapped[int] = mapped_column(ForeignKey("tipos_consulta.id"))
    # sala alocada (SPEC/2026-11-28-gestao-de-salas-e-recursos.md); nula quando a unidade
    # não tem salas cadastradas e preservada em consultas realizadas/canceladas (histórico)
    sala_id: Mapped[int | None] = mapped_column(ForeignKey("salas.id", ondelete="SET NULL"), index=True)
    inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    fim: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="marcada")
    forma_pagamento: Mapped[str] = mapped_column(String(20), default="particular")
    preco_centavos: Mapped[int] = mapped_column(Integer)
    carteirinha_id: Mapped[int | None] = mapped_column(ForeignKey("carteirinhas.id", ondelete="SET NULL"))
    remarcacoes: Mapped[int] = mapped_column(Integer, default=0)
    consulta_origem_id: Mapped[int | None] = mapped_column(ForeignKey("consultas.id"))
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # check-in e atendimento (SPEC/2026-09-30-check-in-e-atendimento.md)
    chegada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    atendimento_inicio: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    atendimento_fim: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    anotacao: Mapped[str | None] = mapped_column(Text)
    # confirmação de presença pelo paciente (SPEC/2026-11-28-lembretes-e-confirmacao.md)
    confirmacao_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    paciente: Mapped[Usuario] = relationship(foreign_keys=[paciente_id], lazy="joined")
    profissional: Mapped[Profissional] = relationship(lazy="joined")
    unidade: Mapped[Unidade] = relationship(lazy="joined")
    tipo_consulta: Mapped[TipoConsulta] = relationship(lazy="joined")
    sala: Mapped[Sala | None] = relationship(lazy="joined")
    senha: Mapped[SenhaAtendimento | None] = relationship(uselist=False, lazy="joined")
    pagamento: Mapped[Pagamento | None] = relationship(back_populates="consulta", lazy="joined")
    carteirinha: Mapped[Carteirinha | None] = relationship(lazy="joined")
    # série recorrente (opcional): consulta gerada a partir de uma serie_recorrentes
    serie_id: Mapped[int | None] = mapped_column(
        ForeignKey("series_recorrentes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    serie: Mapped["SerieRecorrente | None"] = relationship(lazy="joined")


class HistoricoStatus(Base):
    __tablename__ = "historico_status"

    id: Mapped[int] = mapped_column(primary_key=True)
    consulta_id: Mapped[int] = mapped_column(ForeignKey("consultas.id", ondelete="CASCADE"), index=True)
    de_status: Mapped[str | None] = mapped_column(String(20))
    para_status: Mapped[str] = mapped_column(String(20))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
