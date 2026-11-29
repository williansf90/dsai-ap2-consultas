from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.clinicas.models import Unidade
from app.core.db import Base

TIPOS_SALA = ("consultorio", "procedimento", "outro")
MAX_NOME = 120
MAX_CODIGO = 20


class Sala(Base):
    __tablename__ = "salas"
    __table_args__ = (
        CheckConstraint(f"tipo IN {TIPOS_SALA}", name="ck_salas_tipo"),
        CheckConstraint(f"char_length(nome) <= {MAX_NOME}", name="ck_salas_nome"),
        CheckConstraint(f"char_length(codigo) <= {MAX_CODIGO}", name="ck_salas_codigo"),
        # unicidade do código dentro da unidade (RN1.1)
        UniqueConstraint("unidade_id", "codigo", name="uq_salas_unidade_codigo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id", ondelete="RESTRICT"))
    nome: Mapped[str] = mapped_column(String(MAX_NOME))
    codigo: Mapped[str] = mapped_column(String(MAX_CODIGO))
    tipo: Mapped[str] = mapped_column(String(20))
    ativa: Mapped[bool] = mapped_column(default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    unidade: Mapped[Unidade] = relationship(lazy="joined")
