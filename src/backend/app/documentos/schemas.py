"""Schemas de documentos: apenas metadados; o conteúdo binário sai só no download."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Categoria = Literal["exames", "laudos", "encaminhamentos", "receitas_externas", "outros"]

MAX_TITULO = 200


class ConsultaRef(BaseModel):
    id: int
    inicio: datetime
    status: str


class DocumentoOut(BaseModel):
    id: int
    titulo: str
    categoria: str
    mime: str
    tamanho: int
    nome_arquivo: str
    criado_em: datetime
    consulta: ConsultaRef | None


class PacienteRef(BaseModel):
    id: int
    nome: str


class DocumentosPagina(BaseModel):
    paciente: PacienteRef
    itens: list[DocumentoOut]
    total: int
    pagina: int
    paginas: int
