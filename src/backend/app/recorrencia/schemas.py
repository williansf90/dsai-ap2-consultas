"""Schemas Pydantic para agendamentos recorrentes."""
from datetime import date, datetime, time
from typing import Optional

from pydantic import BaseModel, ConfigDict, field_validator

from app.salas.schemas import SalaRef


class SerieRecorrenteCreate(BaseModel):
    paciente_id: int
    profissional_id: int
    unidade_id: int
    tipo_consulta_id: int
    sala_id: Optional[int] = None
    data_inicial: date
    horario: time
    duracao_min: int
    periodicidade: str  # 'diaria', 'semanal', 'quinzenal', 'mensal'
    dias_semana: Optional[list[int]] = None
    quantidade_sessoes: Optional[int] = None
    data_final: Optional[date] = None
    observacao: Optional[str] = None
    forma_pagamento: str = "particular"  # 'particular' ou 'convenio'
    carteirinha_id: Optional[int] = None  # obrigatório quando forma_pagamento = 'convenio'

    @field_validator("periodicidade")
    @classmethod
    def _validar_periodicidade(cls, v: str) -> str:
        permitidas = {"diaria", "semanal", "quinzenal", "mensal"}
        if v not in permitidas:
            raise ValueError("Periodicidade inválida. Use diaria, semanal, quinzenal ou mensal.")
        return v

    @field_validator("dias_semana")
    @classmethod
    def _validar_dias_semana(cls, v: Optional[list[int]], info) -> Optional[list[int]]:
        periodicidade = info.data.get("periodicidade")
        if v is None:
            if periodicidade in ("semanal", "quinzenal"):
                raise ValueError("Dias da semana são obrigatórios para periodicidade semanal ou quinzenal.")
            return v
        if periodicidade in ("semanal", "quinzenal") and (not v or len(v) == 0):
            raise ValueError("Dias da semana são obrigatórios para periodicidade semanal ou quinzenal.")
        for d in v:
            if d < 0 or d > 6:
                raise ValueError("Dia da semana inválido (0 = segunda, 6 = domingo).")
        return v

    @field_validator("quantidade_sessoes")
    @classmethod
    def _validar_quantidade_sessoes(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v < 1:
            raise ValueError("Quantidade de sessões deve ser ao menos 1.")
        return v

    @field_validator("carteirinha_id")
    @classmethod
    def _validar_carteirinha_id(cls, v: Optional[int], info) -> Optional[int]:
        forma_pagamento = info.data.get("forma_pagamento")
        if forma_pagamento == "convenio" and v is None:
            raise ValueError("Carteirinha é obrigatória quando forma de pagamento é convênio.")
        if forma_pagamento == "particular" and v is not None:
            raise ValueError("Carteirinha só deve ser informada para convênio.")
        return v


class OcorrenciaResumo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    inicio: datetime
    fim: datetime
    status: str
    numero_sessao: int
    forma_pagamento: str
    carteirinha_id: Optional[int] = None


class SerieRecorrenteList(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    paciente_id: int
    paciente_nome: str
    profissional_id: int
    profissional_nome: str
    unidade_id: int
    unidade_nome: str
    tipo_consulta_id: int
    tipo_consulta_nome: str
    data_inicial: date
    data_final: Optional[date] = None
    quantidade_sessoes: Optional[int] = None
    periodicidade: str
    ativa: bool
    criado_em: datetime
    total_ocorrencias: int = 0


class SerieRecorrenteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    paciente_id: int
    paciente_nome: str
    profissional_id: int
    profissional_nome: str
    unidade_id: int
    unidade_nome: str
    tipo_consulta_id: int
    tipo_consulta_nome: str
    sala: SalaRef | None = None
    data_inicial: date
    data_final: Optional[date] = None
    quantidade_sessoes: Optional[int] = None
    periodicidade: str
    dias_semana: Optional[list[int]] = None
    horario: time
    duracao_min: int
    observacao: Optional[str] = None
    ativa: bool
    total_ocorrencias: int = 0
    criado_por_id: int
    criado_em: datetime
    atualizado_em: datetime
    ocorrencias: list[OcorrenciaResumo] = []


class SerieRecorrenteUpdate(BaseModel):
    horario: Optional[time] = None
    duracao_min: Optional[int] = None
    tipo_consulta_id: Optional[int] = None
    sala_id: Optional[int] = None
    observacao: Optional[str] = None


class SerieRecorrenteProximasUpdate(BaseModel):
    horario: Optional[time] = None
    duracao_min: Optional[int] = None
    tipo_consulta_id: Optional[int] = None
    sala_id: Optional[int] = None
    observacao: Optional[str] = None
    partir_de_ocorrencia_id: Optional[int] = None  # se informado, aplica a partir desta ocorrencia


class OcorrenciaEditar(BaseModel):
    inicio: Optional[datetime] = None
    fim: Optional[datetime] = None
    observacao: Optional[str] = None


class ConflitoOcorrencia(BaseModel):
    numero_sessao: int
    data: date
    horario: str
    motivo: str


class SerieConflitoOut(BaseModel):
    total_ocorrencias: int
    total_conflitos: int
    ocorrencias_conflitantes: list[ConflitoOcorrencia]
