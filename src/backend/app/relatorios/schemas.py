"""Schemas do relatório de indicadores de gestão. Sem dados pessoais de pacientes."""
from datetime import date

from pydantic import BaseModel, ConfigDict


class ProfissionalRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str


class Indicadores(BaseModel):
    total: int
    realizadas: int
    agendadas: int
    canceladas: int
    faltas: int
    taxa_comparecimento: float | None  # percentual, 1 casa; None quando não há denominador
    taxa_cancelamento: float | None


class ConsultasPorDia(BaseModel):
    data: date
    total: int
    realizadas: int
    agendadas: int
    canceladas: int
    faltas: int


class ResumoProfissional(BaseModel):
    profissional_id: int
    nome: str
    total: int
    realizadas: int
    canceladas: int
    faltas: int


class RelatorioOut(BaseModel):
    indicadores: Indicadores
    por_dia: list[ConsultasPorDia]
    por_profissional: list[ResumoProfissional]


# ---------- financeiro (valores sempre em centavos; sem dados de pacientes) ----------


class IndicadoresFinanceiros(BaseModel):
    recebido_centavos: int
    pendente_centavos: int
    estornado_centavos: int
    receita_liquida_centavos: int
    pagos: int
    pendentes: int
    estornados: int


class ValorPorForma(BaseModel):
    forma: str
    valor_centavos: int


class ValorPorUnidade(BaseModel):
    unidade_id: int
    nome: str
    valor_centavos: int


class ValorPorProfissional(BaseModel):
    profissional_id: int
    nome: str
    valor_centavos: int


class DiaFinanceiro(BaseModel):
    data: date
    recebido_centavos: int
    estornado_centavos: int


class FinanceiroOut(BaseModel):
    indicadores: IndicadoresFinanceiros
    por_forma: list[ValorPorForma]
    por_unidade: list[ValorPorUnidade]
    por_profissional: list[ValorPorProfissional]
    por_dia: list[DiaFinanceiro]
