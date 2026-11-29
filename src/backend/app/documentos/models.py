"""Documentos do prontuário: binário no PostgreSQL (decisão da SPEC seção 5), metadados
imutáveis e sem rotas de edição/exclusão.

SPEC/2026-11-29-documentos-exames-prontuario.md — `conteudo` fica fora das listagens
(deferred) e o identificador do documento é sempre o `id` do banco, nunca o nome enviado.
"""
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, LargeBinary, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.agendamento.models import Consulta
from app.core.db import Base

CATEGORIAS = ("exames", "laudos", "encaminhamentos", "receitas_externas", "outros")
MIMES = ("application/pdf", "image/jpeg", "image/png")
TAMANHO_MAXIMO = 10 * 1024 * 1024  # 10 MB


class Documento(Base):
    __tablename__ = "documentos"
    __table_args__ = (
        CheckConstraint(f"categoria IN {CATEGORIAS}", name="ck_documentos_categoria"),
        CheckConstraint(f"mime IN {MIMES}", name="ck_documentos_mime"),
        CheckConstraint("tamanho BETWEEN 1 AND 10485760", name="ck_documentos_tamanho"),
        CheckConstraint("char_length(titulo) >= 1", name="ck_documentos_titulo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    paciente_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    consulta_id: Mapped[int | None] = mapped_column(
        ForeignKey("consultas.id", ondelete="SET NULL"), index=True
    )
    titulo: Mapped[str] = mapped_column(String(200))
    categoria: Mapped[str] = mapped_column(String(30))
    nome_arquivo: Mapped[str] = mapped_column(String(255))  # sanitizado; só para o download
    mime: Mapped[str] = mapped_column(String(30))  # MIME real (assinatura), nunca o declarado
    tamanho: Mapped[int] = mapped_column(Integer)
    conteudo: Mapped[bytes] = mapped_column(LargeBinary)  # nunca carregado em listagens
    enviado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    consulta: Mapped[Consulta | None] = relationship(lazy="joined")
