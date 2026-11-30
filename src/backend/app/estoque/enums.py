"""Enumerados e constantes de domínio do módulo de estoque."""

from enum import Enum


class TipoMovimentacao(str, Enum):
    ENTRADA_COMPRA = "entrada_compra"
    ENTRADA_DEVOLUCAO = "entrada_devolucao"
    SAIDA_CONSUMO = "saida_consumo"
    SAIDA_PERDA = "saida_perda"
    AJUSTE_POSITIVO = "ajuste_positivo"
    AJUSTE_NEGATIVO = "ajuste_negativo"
    TRANSFERENCIA_SAIDA = "transferencia_saida"
    TRANSFERENCIA_ENTRADA = "transferencia_entrada"
    RESERVA = "reserva"
    LIBERACAO_RESERVA = "liberacao_reserva"
    DEVOLUCAO_FORNECEDOR = "devolucao_fornecedor"
    BLOQUEIO = "bloqueio"
    DESBLOQUEIO = "desbloqueio"

    @classmethod
    def entradas(cls) -> tuple[str, ...]:
        return (cls.ENTRADA_COMPRA, cls.ENTRADA_DEVOLUCAO)

    @classmethod
    def saidas(cls) -> tuple[str, ...]:
        return (
            cls.SAIDA_CONSUMO,
            cls.SAIDA_PERDA,
            cls.TRANSFERENCIA_SAIDA,
            cls.RESERVA,
            cls.DEVOLUCAO_FORNECEDOR,
            cls.BLOQUEIO,
        )

    @classmethod
    def ajustes(cls) -> tuple[str, ...]:
        return (cls.AJUSTE_POSITIVO, cls.AJUSTE_NEGATIVO)


class StatusLote(str, Enum):
    ATIVO = "ativo"
    VENCIDO = "vencido"
    BLOQUEADO = "bloqueado"
    QUARENTENA = "quarentena"

    @classmethod
    def consumiveis(cls) -> tuple[str, ...]:
        return (cls.ATIVO,)


class StatusRequisicao(str, Enum):
    RASCUNHO = "rascunho"
    ENVIADA = "enviada"
    EM_APROVACAO = "em_aprovacao"
    APROVADA = "aprovada"
    REJEITADA = "rejeitada"
    CONVERTIDA_PEDIDO = "convertida_pedido"
    CANCELADA = "cancelada"


class StatusPedido(str, Enum):
    RASCUNHO = "rascunho"
    APROVADO = "aprovado"
    ENVIADO = "enviado"
    PARCIALMENTE_RECEBIDO = "parcialmente_recebido"
    RECEBIDO = "recebido"
    CANCELADO = "cancelado"


class StatusTransferencia(str, Enum):
    SOLICITADA = "solicitada"
    APROVADA = "aprovada"
    SEPARADA = "separada"
    EM_TRANSITO = "em_transito"
    RECEBIDA = "recebida"
    CANCELADA = "cancelada"
    DIVERGENCIA = "divergencia"


class StatusInventario(str, Enum):
    ABERTO = "aberto"
    APROVADO = "aprovado"
    FECHADO = "fechado"


class Prioridade(str, Enum):
    BAIXA = "baixa"
    MEDIA = "media"
    ALTA = "alta"


class StatusItemRecebimento(str, Enum):
    ACEITO = "aceito"
    REJEITADO = "rejeitado"


# Ações de auditoria do módulo (sufixo usado com o prefixo "estoque.")
ACAO_PRODUTO_CRIAR = "estoque.produto.criar"
ACAO_PRODUTO_EDITAR = "estoque.produto.editar"
ACAO_PRODUTO_DESATIVAR = "estoque.produto.desativar"
ACAO_FORNECEDOR_CRIAR = "estoque.fornecedor.criar"
ACAO_FORNECEDOR_EDITAR = "estoque.fornecedor.editar"
ACAO_COMPRA_CRIAR = "estoque.compra.criar"
ACAO_COMPRA_APROVAR = "estoque.compra.aprovar"
ACAO_COMPRA_RECEBER = "estoque.compra.receber"
ACAO_MOVIMENTACAO_CRIAR = "estoque.movimentacao.criar"
ACAO_TRANSFERENCIA_CRIAR = "estoque.transferencia.criar"
ACAO_TRANSFERENCIA_RECEBER = "estoque.transferencia.receber"
ACAO_INVENTARIO_ABRIR = "estoque.inventario.abrir"
ACAO_INVENTARIO_FECHAR = "estoque.inventario.fechar"
ACAO_AJUSTE_CRIAR = "estoque.ajuste.criar"
ACAO_CONSUMO_CONFIRMAR = "estoque.consumo.confirmar"
ACAO_LOTE_BLOQUEAR = "estoque.lote.bloquear"
ACAO_LOTE_DESBLOQUEAR = "estoque.lote.desbloquear"
ACAO_LOTE_QUARENTENA = "estoque.lote.quarentena"
ACAO_REQUISICAO_APROVAR = "estoque.requisicao.aprovar"
ACAO_REQUISICAO_REJEITAR = "estoque.requisicao.rejeitar"

TIPOS_MOVIMENTACAO = [t.value for t in TipoMovimentacao]
STATUS_LOTE = [s.value for s in StatusLote]
STATUS_REQUISICAO = [s.value for s in StatusRequisicao]
STATUS_PEDIDO = [s.value for s in StatusPedido]
STATUS_TRANSFERENCIA = [s.value for s in StatusTransferencia]
STATUS_INVENTARIO = [s.value for s in StatusInventario]
