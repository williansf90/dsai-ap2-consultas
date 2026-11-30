"""Enums e constantes de domínio do módulo de faturamento.

Os valores abaixo são strings curtas armazenadas no banco e usadas em schemas.
Nunca são floats nem valores monetários.
"""

# ---------- Autorizações ----------

STATUS_AUTORIZACAO = (
    "rascunho",
    "pendente_envio",
    "enviada",
    "em_analise",
    "pendente_documentacao",
    "autorizada",
    "parcialmente_autorizada",
    "recusada",
    "cancelada",
    "expirada",
)

# ---------- Guias ----------

TIPO_GUIA = ("consulta", "sp_sadt")

SITUACAO_GUIA = ("aberta", "faturada", "cancelada", "transmissao")

# ---------- Lotes ----------

STATUS_LOTE = ("aberto", "fechado", "transmitido", "aceito", "rejeitado", "reaberto")

# ---------- Glosas ----------

TIPO_GLOSA = ("parcial", "total")

RESPONSABILIDADE_GLOSA = ("interna", "externa")

STATUS_GLOSA = (
    "recebida",
    "em_analise",
    "aguardando_documentacao",
    "recurso_preparado",
    "recurso_enviado",
    "recurso_parcialmente_aceito",
    "recurso_aceito",
    "recurso_recusado",
    "prazo_expirado",
    "encerrada",
)

# ---------- Recursos ----------

STATUS_RECURSO = (
    "preparado",
    "enviado",
    "parcialmente_aceito",
    "aceito",
    "recusado",
    "vencido",
)

# ---------- Recebimentos ----------

STATUS_RECEBIMENTO = ("conciliado", "pendente", "divergente", "estornado")

# ---------- Importações ----------

STATUS_IMPORTACAO = ("processado", "parcialmente", "rejeitado")

TIPO_ARQUIVO_IMPORTACAO = ("retorno_tiss", "demonstrativo", "xml_guia")

# ---------- Limites de domínio ----------

MAX_CODIGO_MOTIVO = 20
MAX_DESCRICAO_MOTIVO = 200
MAX_JUSTIFICATIVA = 1000
MAX_FUNDAMENTACAO = 2000
MAX_OBSERVACAO = 1000
MAX_NUMERO_LOTE = 50
MAX_NUMERO_GUIA = 50
MAX_NUMERO_SOLICITACAO = 50
MAX_PROTOCOLO = 100
MAX_DESTINATARIO = 150
MAX_NOME_ARQUIVO = 200
MAX_CAMINHO_ARQUIVO = 500
MAX_TIPO_MIME = 100
MAX_HASH_ARQUIVO = 128
MAX_ERROS_JSON = 4000

# Valor mínimo permitido para campos monetários
VALOR_MINIMO_CENTAVOS = 0

# Tamanho máximo de arquivo de upload (bytes) — 20 MB
MAX_TAMANHO_ARQUIVO_BYTES = 20 * 1024 * 1024

# Versões TISS suportadas inicialmente (conforme SPEC, seção 3)
TISS_CONTEUDO_ESTRUTURA = "202511"
TISS_TUSS = "202609"
TISS_SEGURANCA_PRIVACIDADE = "202511"
TISS_COMUNICACAO_SUPORTADA = ("04.03.00", "01.06.00")
