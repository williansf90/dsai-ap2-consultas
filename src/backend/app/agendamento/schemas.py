from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.convenios.schemas import CarteirinhaOut, PagamentoOut
from app.salas.schemas import SalaRef
from app.anamnese.schemas import AnamneseIndicador


class MarcarIn(BaseModel):
    profissional_id: int
    unidade_id: int
    tipo_consulta_id: int
    inicio: datetime
    forma_pagamento: str = "particular"  # 'particular' ou 'convenio'
    detalhe_pagamento: str | None = None  # 'cartao', 'pix' ou 'dinheiro' (particular)
    cartao_final: str | None = None  # 4 últimos dígitos do cartão (nunca armazenado)
    carteirinha_id: int | None = None  # obrigatório quando forma_pagamento = 'convenio'
    paciente_id: int | None = None  # obrigatório quando quem marca é a recepção


class RemarcarIn(BaseModel):
    inicio: datetime
    unidade_id: int | None = None


class Ref(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str


class UnidadeRef(Ref):
    endereco: str


class TipoRef(Ref):
    duracao_min: int


class ConsultaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    inicio: datetime
    fim: datetime
    status: str
    forma_pagamento: str
    preco_centavos: int
    remarcacoes: int
    paciente: Ref
    profissional: Ref
    unidade: UnidadeRef
    tipo_consulta: TipoRef
    sala: SalaRef | None = None
    senha_atendimento: str | None = None
    pagamento: PagamentoOut | None = None
    confirmacao_em: datetime | None = None
    carteirinha: CarteirinhaOut | None = None
    pode_cancelar: bool = False
    pode_remarcar: bool = False
    avaliada: bool = False
    anamnese: AnamneseIndicador | None = None


class MinhasConsultas(BaseModel):
    proximas: list[ConsultaOut]
    passadas: list[ConsultaOut]


class HistoricoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    de_status: str | None
    para_status: str
    usuario_id: int
    em: datetime


class PacienteResumo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    email: str
    cpf: str | None
