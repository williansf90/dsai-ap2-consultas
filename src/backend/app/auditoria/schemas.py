from datetime import datetime

from pydantic import BaseModel


class AuditoriaOut(BaseModel):
    id: int
    usuario_id: int | None
    usuario_nome: str | None
    perfil: str
    acao: str
    entidade: str
    entidade_id: int | None
    unidade_id: int | None
    unidade_nome: str | None
    detalhes: dict
    criado_em: datetime


class UsuarioResponsavelRef(BaseModel):
    id: int
    nome: str
