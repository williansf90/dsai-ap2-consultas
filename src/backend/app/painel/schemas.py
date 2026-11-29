from datetime import datetime

from pydantic import BaseModel


class SalaPainel(BaseModel):
    nome: str
    codigo: str


class ChamadaPainelOut(BaseModel):
    """Item do painel coletivo: nenhum dado pessoal do paciente (RN3.2)."""

    senha: str | None
    sala: SalaPainel | None
    chamado_em: datetime
    status: str
