"""Schemas do painel do profissional. Avaliações anônimas, sem dados pessoais de pacientes."""
from datetime import date, datetime

from pydantic import BaseModel


class IndicadoresPainel(BaseModel):
    total: int
    realizadas: int
    canceladas: int
    faltas: int
    taxa_comparecimento: float | None  # percentual, 1 casa; None quando não há denominador
    nota_media: float | None
    total_avaliacoes: int


class RealizadasPorDia(BaseModel):
    data: date
    realizadas: int


class AvaliacaoPainel(BaseModel):
    id: int
    nota: int
    comentario: str | None
    criado_em: datetime


class PainelOut(BaseModel):
    nome: str
    indicadores: IndicadoresPainel
    por_dia: list[RealizadasPorDia]
    avaliacoes_recentes: list[AvaliacaoPainel]
