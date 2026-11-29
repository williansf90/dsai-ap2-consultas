from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SalaIn(BaseModel):
    unidade_id: int
    nome: str
    codigo: str
    tipo: str = "consultorio"


class SalaEdicao(BaseModel):
    nome: str | None = None
    codigo: str | None = None
    tipo: str | None = None


class Ref(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str


class SalaRef(BaseModel):
    """Sala resumida, embutida na consulta (não importa schemas do agendamento)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    codigo: str
    tipo: str


class SalaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unidade_id: int
    unidade: Ref
    nome: str
    codigo: str
    tipo: str
    ativa: bool


class OcupacaoItem(BaseModel):
    consulta_id: int
    inicio: datetime
    fim: datetime
    status: str
    paciente: Ref
    profissional: Ref
    tipo_consulta: Ref
    sala: SalaRef
