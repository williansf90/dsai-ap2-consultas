"""Serviços de faturamento de convênios (TISS).

Seguem as convenções do projeto:
- ``obter`` do clinicas.service para buscar entidades com erro 404 padronizado.
- Auditoria em mesma transação via ``registrar_auditoria``.
- Isolamento por unidade: usuários não-admin veem apenas suas unidades vinculadas.
- Valores monetários em centavos (inteiro); nunca float.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Iterable

from sqlalchemy import Select, and_, select
from sqlalchemy.orm import Session, joinedload

from app.auth.models import Usuario
from app.clinicas.models import Unidade
from app.clinicas.service import obter
from app.convenios.models import Carteirinha, Convenio, PlanoConvenio
from app.core.db import Base
from app.core.erros import Conflito, NaoEncontrado, Proibido, RegraViolada
from app.core.tempo import agora_utc
from app.faturamento.constants import (
    MAX_CAMINHO_ARQUIVO,
    MAX_CODIGO_MOTIVO,
    MAX_DESTINATARIO,
    MAX_DESCRICAO_MOTIVO,
    MAX_FUNDAMENTACAO,
    MAX_HASH_ARQUIVO,
    MAX_JUSTIFICATIVA,
    MAX_NOME_ARQUIVO,
    MAX_NUMERO_GUIA,
    MAX_NUMERO_LOTE,
    MAX_NUMERO_SOLICITACAO,
    MAX_OBSERVACAO,
    MAX_PROTOCOLO,
    MAX_TAMANHO_ARQUIVO_BYTES,
    MAX_TIPO_MIME,
    RESPONSABILIDADE_GLOSA,
    STATUS_AUTORIZACAO,
    STATUS_GLOSA,
    STATUS_IMPORTACAO,
    STATUS_LOTE,
    STATUS_RECEBIMENTO,
    STATUS_RECURSO,
    SITUACAO_GUIA,
    TIPO_ARQUIVO_IMPORTACAO,
    TIPO_GLOSA,
    TIPO_GUIA,
)
from app.faturamento.models import (
    Autorizacao,
    CatalogoTUSS,
    Glosa,
    Guia,
    GuiaLote,
    ImportacaoHistorico,
    ItemAutorizacao,
    ItemGuia,
    ItemHonorario,
    Lote,
    Recurso,
    RecursoAnexo,
    Recebimento,
    TabelaHonorario,
)
from app.faturamento.schemas import (
    AutorizacaoEdicao,
    AutorizacaoIn,
    GlosaEdicao,
    GlosaIn,
    GuiaEdicao,
    GuiaIn,
    ItemGuiaIn,
    LoteEdicao,
    LoteIn,
    RecursoAnexoOut,
    RecursoEdicao,
    RecursoIn,
    RecebimentoEdicao,
    RecebimentoIn,
    TabelaHonorarioEdicao,
    TabelaHonorarioIn,
)
from app.auditoria.service import registrar as registrar_auditoria

# ---------- helpers ----------


def _status_valido(valor: str, validos: tuple[str, ...], campo: str, entidade: str) -> None:
    if valor not in validos:
        raise RegraViolada(f"{campo} inválido para {entidade}. Valores aceitos: {', '.join(validos)}.")


def _unidade_permitida(db: Session, usuario: Usuario, unidade_id: int | None) -> None:
    """Recepcionistas e profissionais só acessam unidades vinculadas."""
    if usuario.perfil == "admin":
        return
    if unidade_id is None:
        return
    vinculadas = set(db.scalars(select(Unidade.id)))
    if unidade_id not in vinculadas:
        raise Proibido("Você não tem acesso a esta unidade.")


def _existe_tabela(db: Session, tabela_id: int) -> TabelaHonorario:
    tabela = db.get(TabelaHonorario, tabela_id)
    if tabela is None:
        raise NaoEncontrado("Tabela de honorários não encontrada.")
    return tabela


def _existe_autorizacao(db: Session, autorizacao_id: int) -> Autorizacao:
    autorizacao = db.get(Autorizacao, autorizacao_id)
    if autorizacao is None:
        raise NaoEncontrado("Autorização não encontrada.")
    return autorizacao


def _existe_guia(db: Session, guia_id: int) -> Guia:
    guia = db.get(Guia, guia_id)
    if guia is None:
        raise NaoEncontrado("Guia não encontrada.")
    return guia


def _existe_lote(db: Session, lote_id: int) -> Lote:
    lote = db.get(Lote, lote_id)
    if lote is None:
        raise NaoEncontrado("Lote não encontrado.")
    return lote


def _existe_glosa(db: Session, glosa_id: int) -> Glosa:
    glosa = db.get(Glosa, glosa_id)
    if glosa is None:
        raise NaoEncontrado("Glosa não encontrada.")
    return glosa


def _existe_recurso(db: Session, recurso_id: int) -> Recurso:
    recurso = db.get(Recurso, recurso_id)
    if recurso is None:
        raise NaoEncontrado("Recurso não encontrado.")
    return recurso


def _existe_recebimento(db: Session, recebimento_id: int) -> Recebimento:
    recebimento = db.get(Recebimento, recebimento_id)
    if recebimento is None:
        raise NaoEncontrado("Recebimento não encontrado.")
    return recebimento


# ============================================================================
# Tabelas de honorários
# ============================================================================

def listar_tabelas_honorario(
    db: Session,
    pagina: int,
    por_pagina: int,
    convenio_id: int | None = None,
    plano_id: int | None = None,
    ativo: bool | None = None,
    usuario: Usuario | None = None,
) -> dict:
    consulta = select(TabelaHonorario).options(joinedload(TabelaHonorario.convenio), joinedload(TabelaHonorario.plano))
    if convenio_id is not None:
        consulta = consulta.where(TabelaHonorario.convenio_id == convenio_id)
    if plano_id is not None:
        consulta = consulta.where(TabelaHonorario.plano_id == plano_id)
    if ativo is not None:
        consulta = consulta.where(TabelaHonorario.ativo == ativo)
    if usuario is not None and usuario.perfil != "admin":
        consulta = consulta.where(
            (TabelaHonorario.unidade_id.is_(None)) | (TabelaHonorario.unidade_id.in_(_unidades_do_usuario(db, usuario)))
        )
    consulta = consulta.order_by(TabelaHonorario.nome, TabelaHonorario.id)
    from app.core.paginacao import paginar
    return paginar(db, consulta, pagina, por_pagina)


def criar_tabela_honorario(db: Session, dados: TabelaHonorarioIn, usuario: Usuario) -> TabelaHonorario:
    _unidade_permitida(db, usuario, dados.unidade_id)

    convenio = obter(db, Convenio, dados.convenio_id, "Convênio")
    plano = obter(db, PlanoConvenio, dados.plano_id, "Plano")
    if plano.convenio_id != convenio.id:
        raise RegraViolada("O plano não pertence a este convênio.")

    if db.scalar(
        select(TabelaHonorario.id).where(
            TabelaHonorario.convenio_id == convenio.id,
            TabelaHonorario.plano_id == plano.id,
            TabelaHonorario.versao == dados.versao,
        )
    ):
        raise Conflito("Já existe uma tabela deste convênio/plano com esta versão.")

    if dados.vigencia_final is not None and dados.vigencia_inicial > dados.vigencia_final:
        raise RegraViolada("A vigência inicial não pode ser posterior à final.")

    tabela = TabelaHonorario(
        unidade_id=dados.unidade_id,
        convenio_id=convenio.id,
        plano_id=plano.id,
        nome=dados.nome,
        versao=dados.versao,
        vigencia_inicial=dados.vigencia_inicial,
        vigencia_final=dados.vigencia_final,
        ativo=dados.ativo,
    )
    db.add(tabela)
    db.flush()

    for item_dados in dados.itens:
        item = ItemHonorario(
            tabela_honorario_id=tabela.id,
            codigo_tuss=item_dados.codigo_tuss,
            descricao=item_dados.descricao,
            valor_centavos=item_dados.valor_centavos,
            quantidade_maxima=item_dados.quantidade_maxima,
            limite_periodo_dias=item_dados.limite_periodo_dias,
            aplica_plano=item_dados.aplica_plano,
            aplica_profissional=item_dados.aplica_profissional,
            aplica_unidade=item_dados.aplica_unidade,
            aplica_especialidade=item_dados.aplica_especialidade,
        )
        db.add(item)

    registrar_auditoria(
        db, acao="faturamento.tabela_criar", entidade="tabela_honorario", entidade_id=tabela.id,
        unidade_id=dados.unidade_id, usuario=usuario,
        detalhes={"convenio_id": convenio.id, "plano_id": plano.id, "nome": dados.nome, "versao": dados.versao},
    )
    db.commit()
    return tabela


def editar_tabela_honorario(db: Session, tabela_id: int, dados: TabelaHonorarioEdicao, usuario: Usuario) -> TabelaHonorario:
    tabela = _existe_tabela(db, tabela_id)
    _unidade_permitida(db, usuario, tabela.unidade_id)

    valores = dados.model_dump(exclude_unset=True)
    if "convenio_id" in valores or "plano_id" in valores or "versao" in valores:
        novo_convenio = obter(db, Convenio, valores.get("convenio_id", tabela.convenio_id), "Convênio")
        novo_plano = obter(db, PlanoConvenio, valores.get("plano_id", tabela.plano_id), "Plano")
        if novo_plano.convenio_id != novo_convenio.id:
            raise RegraViolada("O plano não pertence a este convênio.")
        nova_versao = valores.get("versao", tabela.versao)
        if db.scalar(
            select(TabelaHonorario.id).where(
                TabelaHonorario.convenio_id == novo_convenio.id,
                TabelaHonorario.plano_id == novo_plano.id,
                TabelaHonorario.versao == nova_versao,
                TabelaHonorario.id != tabela_id,
            )
        ):
            raise Conflito("Já existe uma tabela deste convênio/plano com esta versão.")
        tabela.convenio_id = novo_convenio.id
        tabela.plano_id = novo_plano.id
        tabela.versao = nova_versao

    if "nome" in valores:
        tabela.nome = valores["nome"]
    if "vigencia_inicial" in valores:
        tabela.vigencia_inicial = valores["vigencia_inicial"]
    if "vigencia_final" in valores:
        tabela.vigencia_final = valores["vigencia_final"]
    if "ativo" in valores:
        tabela.ativo = valores["ativo"]
    if "unidade_id" in valores:
        _unidade_permitida(db, usuario, valores["unidade_id"])
        tabela.unidade_id = valores["unidade_id"]

    if tabela.vigencia_final is not None and tabela.vigencia_inicial > tabela.vigencia_final:
        raise RegraViolada("A vigência inicial não pode ser posterior à final.")

    registrar_auditoria(
        db, acao="faturamento.tabela_editar", entidade="tabela_honorario", entidade_id=tabela.id,
        unidade_id=tabela.unidade_id, usuario=usuario, detalhes={"alterados": sorted(valores)},
    )
    db.commit()
    return tabela


# ============================================================================
# Catálogo TUSS (somente leitura)
# ============================================================================

def listar_catalogo_tuss(
    db: Session,
    pagina: int,
    por_pagina: int,
    codigo_tuss: str | None = None,
    grupo: str | None = None,
    subgrupo: str | None = None,
    status: str | None = None,
    versao_origem: str | None = None,
) -> dict:
    consulta = select(CatalogoTUSS)
    if codigo_tuss:
        consulta = consulta.where(CatalogoTUSS.codigo_tuss == codigo_tuss)
    if grupo:
        consulta = consulta.where(CatalogoTUSS.grupo == grupo)
    if subgrupo:
        consulta = consulta.where(CatalogoTUSS.subgrupo == subgrupo)
    if status:
        consulta = consulta.where(CatalogoTUSS.status == status)
    if versao_origem:
        consulta = consulta.where(CatalogoTUSS.versao_origem == versao_origem)
    consulta = consulta.order_by(CatalogoTUSS.codigo_tuss, CatalogoTUSS.id)
    from app.core.paginacao import paginar
    return paginar(db, consulta, pagina, por_pagina)


def importar_catalogo_tuss(
    db: Session,
    registros: list[dict],
    versao_origem: str,
    usuario: Usuario,
) -> int:
    """Importa registros do catálogo TUSS de arquivo oficial da ANS.

    Cada registro deve conter: codigo_tuss, descricao, grupo, subgrupo,
    vigencia_inicial, vigencia_final, status.
    """
    criados = 0
    for reg in registros:
        codigo = reg["codigo_tuss"].strip()
        existe = db.scalar(
            select(CatalogoTUSS.id).where(
                CatalogoTUSS.codigo_tuss == codigo, CatalogoTUSS.versao_origem == versao_origem
            )
        )
        if existe:
            continue
        catalogo = CatalogoTUSS(
            codigo_tuss=codigo,
            descricao=reg.get("descricao", ""),
            grupo=reg.get("grupo"),
            subgrupo=reg.get("subgrupo"),
            versao_origem=versao_origem,
            vigencia_inicial=reg.get("vigencia_inicial"),
            vigencia_final=reg.get("vigencia_final"),
            status=reg.get("status", "ativo"),
        )
        db.add(catalogo)
        criados += 1

    db.flush()
    registrar_auditoria(
        db, acao="faturamento.catalogo_tuss_importar", entidade="catalogo_tuss", entidade_id=None,
        usuario=usuario, detalhes={"versao_origem": versao_origem, "registros_criados": criados},
    )
    db.commit()
    return criados


# ============================================================================
# Autorizações
# ============================================================================

def listar_autorizacoes(
    db: Session,
    pagina: int,
    por_pagina: int,
    convenio_id: int | None = None,
    status: str | None = None,
    paciente_id: int | None = None,
    usuario: Usuario | None = None,
) -> dict:
    consulta = select(Autorizacao).options(
        joinedload(Autorizacao.convenio), joinedload(Autorizacao.plano),
        joinedload(Autorizacao.paciente),
    )
    if convenio_id is not None:
        consulta = consulta.where(Autorizacao.convenio_id == convenio_id)
    if status is not None:
        consulta = consulta.where(Autorizacao.status == status)
    if paciente_id is not None:
        consulta = consulta.where(Autorizacao.paciente_id == paciente_id)
    if usuario is not None and usuario.perfil != "admin":
        consulta = consulta.where(
            (Autorizacao.unidade_id.is_(None)) | (Autorizacao.unidade_id.in_(_unidades_do_usuario(db, usuario)))
        )
    consulta = consulta.order_by(Autorizacao.criado_em.desc(), Autorizacao.id)
    from app.core.paginacao import paginar
    return paginar(db, consulta, pagina, por_pagina)


def criar_autorizacao(db: Session, dados: AutorizacaoIn, usuario: Usuario) -> Autorizacao:
    _unidade_permitida(db, usuario, dados.unidade_id)

    convenio = obter(db, Convenio, dados.convenio_id, "Convênio")
    if dados.plano_id is not None:
        plano = obter(db, PlanoConvenio, dados.plano_id, "Plano")
        if plano.convenio_id != convenio.id:
            raise RegraViolada("O plano não pertence a este convênio.")
    if dados.carteirinha_id is not None:
        carteirinha = obter(db, Carteirinha, dados.carteirinha_id, "Carteirinha")
        if carteirinha.convenio_id != convenio.id:
            raise RegraViolada("A carteirinha não pertence a este convênio.")
    if dados.paciente_id is not None:
        obter(db, Usuario, dados.paciente_id, "Paciente")
    if dados.profissional_solicitante_id is not None:
        from app.clinicas.models import Profissional
        obter(db, Profissional, dados.profissional_solicitante_id, "Profissional")
    if dados.profissional_executante_id is not None:
        from app.clinicas.models import Profissional
        obter(db, Profissional, dados.profissional_executante_id, "Profissional")
    if dados.consulta_id is not None:
        from app.agendamento.models import Consulta
        obter(db, Consulta, dados.consulta_id, "Consulta")

    _status_valido(dados.status, STATUS_AUTORIZACAO, "status", "autorização")

    if db.scalar(select(Autorizacao.id).where(Autorizacao.numero_solicitacao == dados.numero_solicitacao)):
        raise Conflito("Já existe uma autorização com este número de solicitação.")

    autorizacao = Autorizacao(
        unidade_id=dados.unidade_id,
        convenio_id=convenio.id,
        plano_id=dados.plano_id,
        carteirinha_id=dados.carteirinha_id,
        paciente_id=dados.paciente_id,
        profissional_solicitante_id=dados.profissional_solicitante_id,
        profissional_executante_id=dados.profissional_executante_id,
        consulta_id=dados.consulta_id,
        numero_solicitacao=dados.numero_solicitacao,
        status=dados.status,
        protocolo=dados.protocolo,
        prazo_resposta=dados.prazo_resposta,
    )
    db.add(autorizacao)
    db.flush()

    for item_dados in dados.itens:
        item = ItemAutorizacao(
            autorizacao_id=autorizacao.id,
            codigo_tuss=item_dados.codigo_tuss,
            descricao=item_dados.descricao,
            quantidade=item_dados.quantidade,
            valor_solicitado_centavos=item_dados.valor_solicitado_centavos,
        )
        db.add(item)

    registrar_auditoria(
        db, acao="faturamento.autorizacao_criar", entidade="autorizacao", entidade_id=autorizacao.id,
        unidade_id=dados.unidade_id, usuario=usuario,
        detalhes={"numero_solicitacao": dados.numero_solicitacao, "convenio_id": convenio.id, "status": dados.status},
    )
    db.commit()
    return autorizacao


def editar_autorizacao(db: Session, autorizacao_id: int, dados: AutorizacaoEdicao, usuario: Usuario) -> Autorizacao:
    autorizacao = _existe_autorizacao(db, autorizacao_id)
    _unidade_permitida(db, usuario, autorizacao.unidade_id)

    valores = dados.model_dump(exclude_unset=True)
    if "convenio_id" in valores:
        convenio = obter(db, Convenio, valores["convenio_id"], "Convênio")
        if autorizacao.plano_id is not None:
            plano = obter(db, PlanoConvenio, autorizacao.plano_id, "Plano")
            if plano.convenio_id != convenio.id:
                raise RegraViolada("O plano não pertence a este convênio.")
        autorizacao.convenio_id = convenio.id
    if "plano_id" in valores and valores["plano_id"] is not None:
        plano = obter(db, PlanoConvenio, valores["plano_id"], "Plano")
        if plano.convenio_id != autorizacao.convenio_id:
            raise RegraViolada("O plano não pertence a este convênio.")
        autorizacao.plano_id = valores["plano_id"]
    elif "plano_id" in valores and valores["plano_id"] is None:
        autorizacao.plano_id = None
    if "carteirinha_id" in valores:
        if valores["carteirinha_id"] is not None:
            carteirinha = obter(db, Carteirinha, valores["carteirinha_id"], "Carteirinha")
            if carteirinha.convenio_id != autorizacao.convenio_id:
                raise RegraViolada("A carteirinha não pertence a este convênio.")
        autorizacao.carteirinha_id = valores["carteirinha_id"]
    if "paciente_id" in valores:
        obter(db, Usuario, valores["paciente_id"], "Paciente")
        autorizacao.paciente_id = valores["paciente_id"]
    if "profissional_solicitante_id" in valores:
        from app.clinicas.models import Profissional
        obter(db, Profissional, valores["profissional_solicitante_id"], "Profissional")
        autorizacao.profissional_solicitante_id = valores["profissional_solicitante_id"]
    if "profissional_executante_id" in valores:
        from app.clinicas.models import Profissional
        obter(db, Profissional, valores["profissional_executante_id"], "Profissional")
        autorizacao.profissional_executante_id = valores["profissional_executante_id"]
    if "consulta_id" in valores:
        from app.agendamento.models import Consulta
        obter(db, Consulta, valores["consulta_id"], "Consulta")
        autorizacao.consulta_id = valores["consulta_id"]
    if "status" in valores:
        _status_valido(valores["status"], STATUS_AUTORIZACAO, "status", "autorização")
        autorizacao.status = valores["status"]
    if "protocolo" in valores:
        autorizacao.protocolo = valores["protocolo"]
    if "prazo_resposta" in valores:
        autorizacao.prazo_resposta = valores["prazo_resposta"]
    if "resposta_em" in valores:
        autorizacao.resposta_em = valores["resposta_em"]
    if "cancelado_em" in valores:
        autorizacao.cancelado_em = valores["cancelado_em"]
    if "expirado_em" in valores:
        autorizacao.expirado_em = valores["expirado_em"]

    registrar_auditoria(
        db, acao="faturamento.autorizacao_editar", entidade="autorizacao", entidade_id=autorizacao.id,
        unidade_id=autorizacao.unidade_id, usuario=usuario, detalhes={"alterados": sorted(valores)},
    )
    db.commit()
    return autorizacao


def cancelar_autorizacao(db: Session, autorizacao_id: int, usuario: Usuario) -> Autorizacao:
    autorizacao = _existe_autorizacao(db, autorizacao_id)
    _unidade_permitida(db, usuario, autorizacao.unidade_id)
    if autorizacao.status in ("cancelada", "expirada"):
        raise RegraViolada("Esta autorização já está cancelada ou expirada.")
    if autorizacao.status == "autorizada":
        raise RegraViolada("Não é possível cancelar uma autorização já autorizada.")

    autorizacao.status = "cancelada"
    autorizacao.cancelado_em = agora_utc()

    registrar_auditoria(
        db, acao="faturamento.autorizacao_cancelar", entidade="autorizacao", entidade_id=autorizacao.id,
        unidade_id=autorizacao.unidade_id, usuario=usuario,
        detalhes={"numero_solicitacao": autorizacao.numero_solicitacao},
    )
    db.commit()
    return autorizacao


# ============================================================================
# Guias
# ============================================================================

def listar_guias(
    db: Session,
    pagina: int,
    por_pagina: int,
    convenio_id: int | None = None,
    tipo_guia: str | None = None,
    situacao: str | None = None,
    paciente_id: int | None = None,
    usuario: Usuario | None = None,
) -> dict:
    consulta = select(Guia).options(
        joinedload(Guia.convenio), joinedload(Guia.plano),
        joinedload(Guia.paciente), joinedload(Guia.autorizacao),
    )
    if convenio_id is not None:
        consulta = consulta.where(Guia.convenio_id == convenio_id)
    if tipo_guia is not None:
        consulta = consulta.where(Guia.tipo_guia == tipo_guia)
    if situacao is not None:
        consulta = consulta.where(Guia.situacao == situacao)
    if paciente_id is not None:
        consulta = consulta.where(Guia.paciente_id == paciente_id)
    if usuario is not None and usuario.perfil != "admin":
        consulta = consulta.where(
            (Guia.unidade_id.is_(None)) | (Guia.unidade_id.in_(_unidades_do_usuario(db, usuario)))
        )
    consulta = consulta.order_by(Guia.data_emissao.desc(), Guia.id)
    from app.core.paginacao import paginar
    return paginar(db, consulta, pagina, por_pagina)


def criar_guia(db: Session, dados: GuiaIn, usuario: Usuario) -> Guia:
    _unidade_permitida(db, usuario, dados.unidade_id)

    convenio = obter(db, Convenio, dados.convenio_id, "Convênio")
    if dados.plano_id is not None:
        plano = obter(db, PlanoConvenio, dados.plano_id, "Plano")
        if plano.convenio_id != convenio.id:
            raise RegraViolada("O plano não pertence a este convênio.")
    if dados.carteirinha_id is not None:
        carteirinha = obter(db, Carteirinha, dados.carteirinha_id, "Carteirinha")
        if carteirinha.convenio_id != convenio.id:
            raise RegraViolada("A carteirinha não pertence a este convênio.")
    if dados.paciente_id is not None:
        obter(db, Usuario, dados.paciente_id, "Paciente")
    if dados.profissional_solicitante_id is not None:
        from app.clinicas.models import Profissional
        obter(db, Profissional, dados.profissional_solicitante_id, "Profissional")
    if dados.profissional_executante_id is not None:
        from app.clinicas.models import Profissional
        obter(db, Profissional, dados.profissional_executante_id, "Profissional")
    if dados.consulta_id is not None:
        from app.agendamento.models import Consulta
        obter(db, Consulta, dados.consulta_id, "Consulta")
    if dados.autorizacao_id is not None:
        autorizacao = obter(db, Autorizacao, dados.autorizacao_id, "Autorização")
        if autorizacao.convenio_id != convenio.id:
            raise RegraViolada("A autorização não pertence a este convênio.")

    _status_valido(dados.tipo_guia, TIPO_GUIA, "tipo_guia", "guia")

    if db.scalar(select(Guia.id).where(Guia.numero_guia == dados.numero_guia)):
        raise Conflito("Já existe uma guia com este número.")

    if dados.data_emissao < dados.data_atendimento:
        raise RegraViolada("A data de emissão não pode ser anterior à data de atendimento.")

    guia = Guia(
        unidade_id=dados.unidade_id,
        convenio_id=convenio.id,
        plano_id=dados.plano_id,
        carteirinha_id=dados.carteirinha_id,
        paciente_id=dados.paciente_id,
        profissional_solicitante_id=dados.profissional_solicitante_id,
        profissional_executante_id=dados.profissional_executante_id,
        consulta_id=dados.consulta_id,
        autorizacao_id=dados.autorizacao_id,
        numero_guia=dados.numero_guia,
        tipo_guia=dados.tipo_guia,
        data_atendimento=dados.data_atendimento,
        data_emissao=dados.data_emissao,
        situacao="aberta",
    )
    db.add(guia)
    db.flush()

    valor_bruto = 0
    for item_dados in dados.itens:
        item = ItemGuia(
            guia_id=guia.id,
            codigo_tuss=item_dados.codigo_tuss,
            descricao=item_dados.descricao,
            versao_tabela=item_dados.versao_tabela,
            quantidade=item_dados.quantidade,
            valor_unitario_centavos=item_dados.valor_unitario_centavos,
            valor_total_centavos=item_dados.valor_total_centavos,
            valor_aprovado_centavos=item_dados.valor_aprovado_centavos or 0,
            valor_glosado_centavos=item_dados.valor_glosado_centavos or 0,
        )
        db.add(item)
        valor_bruto += item_dados.valor_total_centavos

    guia.valor_bruto_centavos = valor_bruto

    registrar_auditoria(
        db, acao="faturamento.guia_criar", entidade="guia", entidade_id=guia.id,
        unidade_id=dados.unidade_id, usuario=usuario,
        detalhes={"numero_guia": dados.numero_guia, "convenio_id": convenio.id,
                  "tipo_guia": dados.tipo_guia, "valor_bruto_centavos": valor_bruto},
    )
    db.commit()
    return guia


def editar_guia(db: Session, guia_id: int, dados: GuiaEdicao, usuario: Usuario) -> Guia:
    guia = _existe_guia(db, guia_id)
    _unidade_permitida(db, usuario, guia.unidade_id)

    valores = dados.model_dump(exclude_unset=True)
    if "convenio_id" in valores and valores["convenio_id"] is not None:
        convenio = obter(db, Convenio, valores["convenio_id"], "Convênio")
        guia.convenio_id = convenio.id
    if "plano_id" in valores:
        if valores["plano_id"] is not None:
            plano = obter(db, PlanoConvenio, valores["plano_id"], "Plano")
            if plano.convenio_id != guia.convenio_id:
                raise RegraViolada("O plano não pertence a este convênio.")
        guia.plano_id = valores["plano_id"]
    if "carteirinha_id" in valores:
        if valores["carteirinha_id"] is not None:
            carteirinha = obter(db, Carteirinha, valores["carteirinha_id"], "Carteirinha")
            if carteirinha.convenio_id != guia.convenio_id:
                raise RegraViolada("A carteirinha não pertence a este convênio.")
        guia.carteirinha_id = valores["carteirinha_id"]
    if "paciente_id" in valores:
        obter(db, Usuario, valores["paciente_id"], "Paciente")
        guia.paciente_id = valores["paciente_id"]
    if "profissional_solicitante_id" in valores:
        from app.clinicas.models import Profissional
        obter(db, Profissional, valores["profissional_solicitante_id"], "Profissional")
        guia.profissional_solicitante_id = valores["profissional_solicitante_id"]
    if "profissional_executante_id" in valores:
        from app.clinicas.models import Profissional
        obter(db, Profissional, valores["profissional_executante_id"], "Profissional")
        guia.profissional_executante_id = valores["profissional_executante_id"]
    if "consulta_id" in valores:
        from app.agendamento.models import Consulta
        obter(db, Consulta, valores["consulta_id"], "Consulta")
        guia.consulta_id = valores["consulta_id"]
    if "autorizacao_id" in valores:
        if valores["autorizacao_id"] is not None:
            autorizacao = obter(db, Autorizacao, valores["autorizacao_id"], "Autorização")
            if autorizacao.convenio_id != guia.convenio_id:
                raise RegraViolada("A autorização não pertence a este convênio.")
        guia.autorizacao_id = valores["autorizacao_id"]
    if "numero_guia" in valores:
        guia.numero_guia = valores["numero_guia"]
    if "tipo_guia" in valores:
        _status_valido(valores["tipo_guia"], TIPO_GUIA, "tipo_guia", "guia")
        guia.tipo_guia = valores["tipo_guia"]
    if "data_atendimento" in valores:
        guia.data_atendimento = valores["data_atendimento"]
    if "data_emissao" in valores:
        guia.data_emissao = valores["data_emissao"]
    if guia.data_emissao < guia.data_atendimento:
        raise RegraViolada("A data de emissão não pode ser anterior à data de atendimento.")
    if "situacao" in valores:
        _status_valido(valores["situacao"], SITUACAO_GUIA, "situacao", "guia")
        guia.situacao = valores["situacao"]
    if "valor_bruto_centavos" in valores:
        guia.valor_bruto_centavos = valores["valor_bruto_centavos"]
    if "valor_aprovado_centavos" in valores:
        guia.valor_aprovado_centavos = valores["valor_aprovado_centavos"]
    if "valor_glosado_centavos" in valores:
        guia.valor_glosado_centavos = valores["valor_glosado_centavos"]
    if "cancelado_em" in valores:
        guia.cancelado_em = valores["cancelado_em"]
    if "cancelado_por_id" in valores:
        guia.cancelado_por_id = valores["cancelado_por_id"]
    if "motivo_cancelamento" in valores:
        guia.motivo_cancelamento = valores["motivo_cancelamento"]

    registrar_auditoria(
        db, acao="faturamento.guia_editar", entidade="guia", entidade_id=guia.id,
        unidade_id=guia.unidade_id, usuario=usuario, detalhes={"alterados": sorted(valores)},
    )
    db.commit()
    return guia


def cancelar_guia(db: Session, guia_id: int, usuario: Usuario, motivo: str | None = None) -> Guia:
    guia = _existe_guia(db, guia_id)
    _unidade_permitida(db, usuario, guia.unidade_id)
    if guia.situacao == "cancelada":
        raise RegraViolada("Esta guia já está cancelada.")
    guia.situacao = "cancelada"
    guia.cancelado_em = agora_utc()
    guia.cancelado_por_id = usuario.id
    guia.motivo_cancelamento = motivo

    registrar_auditoria(
        db, acao="faturamento.guia_cancelar", entidade="guia", entidade_id=guia.id,
        unidade_id=guia.unidade_id, usuario=usuario,
        detalhes={"numero_guia": guia.numero_guia, "motivo": motivo},
    )
    db.commit()
    return guia


# ============================================================================
# Lotes
# ============================================================================

def listar_lotes(
    db: Session,
    pagina: int,
    por_pagina: int,
    convenio_id: int | None = None,
    status: str | None = None,
    competencia: str | None = None,
    usuario: Usuario | None = None,
) -> dict:
    consulta = select(Lote).options(joinedload(Lote.convenio))
    if convenio_id is not None:
        consulta = consulta.where(Lote.convenio_id == convenio_id)
    if status is not None:
        consulta = consulta.where(Lote.status == status)
    if competencia is not None:
        consulta = consulta.where(Lote.competencia == competencia)
    if usuario is not None and usuario.perfil != "admin":
        consulta = consulta.where(
            (Lote.unidade_id.is_(None)) | (Lote.unidade_id.in_(_unidades_do_usuario(db, usuario)))
        )
    consulta = consulta.order_by(Lote.competencia.desc(), Lote.id)
    from app.core.paginacao import paginar
    return paginar(db, consulta, pagina, por_pagina)


def criar_lote(db: Session, dados: LoteIn, usuario: Usuario) -> Lote:
    _unidade_permitida(db, usuario, dados.unidade_id)

    convenio = obter(db, Convenio, dados.convenio_id, "Convênio")
    if db.scalar(select(Lote.id).where(Lote.numero_lote == dados.numero_lote)):
        raise Conflito("Já existe um lote com este número.")

    lote = Lote(
        convenio_id=convenio.id,
        unidade_id=dados.unidade_id,
        numero_lote=dados.numero_lote,
        competencia=dados.competencia,
        status=dados.status,
        tiss_versao=dados.tiss_versao,
        arquivo_transmissao=dados.arquivo_transmissao,
        hash_arquivo=dados.hash_arquivo,
        protocolo_envio=dados.protocolo_envio,
    )
    db.add(lote)
    registrar_auditoria(
        db, acao="faturamento.lote_criar", entidade="lote", entidade_id=lote.id,
        unidade_id=dados.unidade_id, usuario=usuario,
        detalhes={"numero_lote": dados.numero_lote, "convenio_id": convenio.id, "competencia": dados.competencia},
    )
    db.commit()
    return lote


def editar_lote(db: Session, lote_id: int, dados: LoteEdicao, usuario: Usuario) -> Lote:
    lote = _existe_lote(db, lote_id)
    _unidade_permitida(db, usuario, lote.unidade_id)

    valores = dados.model_dump(exclude_unset=True)
    if "convenio_id" in valores and valores["convenio_id"] is not None:
        convenio = obter(db, Convenio, valores["convenio_id"], "Convênio")
        lote.convenio_id = convenio.id
    if "unidade_id" in valores:
        _unidade_permitida(db, usuario, valores["unidade_id"])
        lote.unidade_id = valores["unidade_id"]
    if "numero_lote" in valores:
        lote.numero_lote = valores["numero_lote"]
    if "competencia" in valores:
        lote.competencia = valores["competencia"]
    if "status" in valores:
        _status_valido(valores["status"], STATUS_LOTE, "status", "lote")
        lote.status = valores["status"]
    if "tiss_versao" in valores:
        lote.tiss_versao = valores["tiss_versao"]
    if "arquivo_transmissao" in valores:
        lote.arquivo_transmissao = valores["arquivo_transmissao"]
    if "hash_arquivo" in valores:
        lote.hash_arquivo = valores["hash_arquivo"]
    if "protocolo_envio" in valores:
        lote.protocolo_envio = valores["protocolo_envio"]
    if "data_envio" in valores:
        lote.data_envio = valores["data_envio"]
    if "data_retorno" in valores:
        lote.data_retorno = valores["data_retorno"]
    if "aceite_em" in valores:
        lote.aceite_em = valores["aceite_em"]
    if "rejeicao_motivo" in valores:
        lote.rejeicao_motivo = valores["rejeicao_motivo"]
    if "fechado_em" in valores:
        lote.fechado_em = valores["fechado_em"]
    if "reaberto_em" in valores:
        lote.reaberto_em = valores["reaberto_em"]

    registrar_auditoria(
        db, acao="faturamento.lote_editar", entidade="lote", entidade_id=lote.id,
        unidade_id=lote.unidade_id, usuario=usuario, detalhes={"alterados": sorted(valores)},
    )
    db.commit()
    return lote


def fechar_lote(db: Session, lote_id: int, usuario: Usuario) -> Lote:
    lote = _existe_lote(db, lote_id)
    _unidade_permitida(db, usuario, lote.unidade_id)
    if lote.status != "aberto":
        raise RegraViolada("Apenas lotes abertos podem ser fechados.")
    lote.status = "fechado"
    lote.fechado_em = agora_utc()
    registrar_auditoria(
        db, acao="faturamento.lote_fechar", entidade="lote", entidade_id=lote.id,
        unidade_id=lote.unidade_id, usuario=usuario, detalhes={"numero_lote": lote.numero_lote},
    )
    db.commit()
    return lote


def reabrir_lote(db: Session, lote_id: int, usuario: Usuario) -> Lote:
    lote = _existe_lote(db, lote_id)
    _unidade_permitida(db, usuario, lote.unidade_id)
    if lote.status != "fechado":
        raise RegraViolada("Apenas lotes fechados podem ser reabertos.")
    lote.status = "reaberto"
    lote.reaberto_em = agora_utc()
    registrar_auditoria(
        db, acao="faturamento.lote_reabrir", entidade="lote", entidade_id=lote.id,
        unidade_id=lote.unidade_id, usuario=usuario, detalhes={"numero_lote": lote.numero_lote},
    )
    db.commit()
    return lote


def associar_guia_ao_lote(db: Session, lote_id: int, guia_id: int, usuario: Usuario) -> GuiaLote:
    lote = _existe_lote(db, lote_id)
    _unidade_permitida(db, usuario, lote.unidade_id)
    guia = _existe_guia(db, guia_id)
    _unidade_permitida(db, usuario, guia.unidade_id)

    if lote.convenio_id != guia.convenio_id:
        raise RegraViolada("A guia e o lote devem pertencer ao mesmo convênio.")
    if lote.status not in ("aberto", "reaberto"):
        raise RegraViolada("Somente lotes abertos ou reabertos aceitam novas guias.")

    existe = db.scalar(
        select(GuiaLote.id).where(GuiaLote.lote_id == lote_id, GuiaLote.guia_id == guia_id)
    )
    if existe:
        raise Conflito("Esta guia já está associada a este lote.")

    assoc = GuiaLote(lote_id=lote_id, guia_id=guia_id)
    db.add(assoc)
    db.flush()

    lote.total_guias = (lote.total_guias or 0) + 1
    lote.total_itens = (lote.total_itens or 0) + len(guia.itens)
    lote.valor_bruto_centavos = (lote.valor_bruto_centavos or 0) + (guia.valor_bruto_centavos or 0)

    registrar_auditoria(
        db, acao="faturamento.lote_associar_guia", entidade="guia_lote", entidade_id=assoc.id,
        unidade_id=lote.unidade_id, usuario=usuario,
        detalhes={"lote_id": lote_id, "numero_lote": lote.numero_lote, "guia_id": guia_id, "numero_guia": guia.numero_guia},
    )
    db.commit()
    return assoc


# ============================================================================
# Glosas
# ============================================================================

def listar_glosas(
    db: Session,
    pagina: int,
    por_pagina: int,
    guia_id: int | None = None,
    lote_id: int | None = None,
    status: str | None = None,
    usuario: Usuario | None = None,
) -> dict:
    consulta = select(Glosa).options(joinedload(Glosa.guia), joinedload(Glosa.item_guia))
    if guia_id is not None:
        consulta = consulta.where(Glosa.guia_id == guia_id)
    if lote_id is not None:
        consulta = consulta.where(Glosa.lote_id == lote_id)
    if status is not None:
        consulta = consulta.where(Glosa.status == status)
    if usuario is not None and usuario.perfil != "admin":
        consulta = consulta.where(
            (Glosa.unidade_id.is_(None)) | (Glosa.unidade_id.in_(_unidades_do_usuario(db, usuario)))
        )
    consulta = consulta.order_by(Glosa.data_recebimento.desc(), Glosa.id)
    from app.core.paginacao import paginar
    return paginar(db, consulta, pagina, por_pagina)


def criar_glosa(db: Session, dados: GlosaIn, usuario: Usuario) -> Glosa:
    _unidade_permitida(db, usuario, None)  # glosas não têm unidade direta; usa da guia

    guia = _existe_guia(db, dados.guia_id)
    _unidade_permitida(db, usuario, guia.unidade_id)

    if dados.item_guia_id is not None:
        item = db.get(ItemGuia, dados.item_guia_id)
        if item is None or item.guia_id != guia.id:
            raise RegraViolada("O item de guia não pertence a esta guia.")
    if dados.lote_id is not None:
        lote = _existe_lote(db, dados.lote_id)
        if lote.convenio_id != guia.convenio_id:
            raise RegraViolada("O lote não pertence ao mesmo convênio da guia.")

    _status_valido(dados.tipo_glosa, TIPO_GLOSA, "tipo_glosa", "glosa")
    _status_valido(dados.responsabilidade, ("interna", "externa"), "responsabilidade", "glosa")

    if dados.valor_glosado_centavos > dados.valor_apresentado_centavos:
        raise RegraViolada("O valor glosado não pode exceder o valor apresentado.")

    glosa = Glosa(
        unidade_id=guia.unidade_id,
        guia_id=guia.id,
        item_guia_id=dados.item_guia_id,
        lote_id=dados.lote_id,
        tipo_glosa=dados.tipo_glosa,
        valor_apresentado_centavos=dados.valor_apresentado_centavos,
        valor_aprovado_centavos=dados.valor_aprovado_centavos or 0,
        valor_glosado_centavos=dados.valor_glosado_centavos,
        codigo_motivo=dados.codigo_motivo,
        descricao_motivo=dados.descricao_motivo,
        responsabilidade=dados.responsabilidade,
        responsavel_analise_id=dados.responsavel_analise_id,
        data_recebimento=dados.data_recebimento,
        prazo_contestacao=dados.prazo_contestacao,
        status=dados.status,
        decisao=dados.decisao,
        observacoes=dados.observacoes,
    )
    db.add(glosa)
    registrar_auditoria(
        db, acao="faturamento.glosa_criar", entidade="glosa", entidade_id=glosa.id,
        unidade_id=guia.unidade_id, usuario=usuario,
        detalhes={"guia_id": guia.id, "numero_guia": guia.numero_guia,
                  "tipo_glosa": dados.tipo_glosa, "valor_glosado_centavos": dados.valor_glosado_centavos},
    )
    db.commit()
    return glosa


def editar_glosa(db: Session, glosa_id: int, dados: GlosaEdicao, usuario: Usuario) -> Glosa:
    glosa = _existe_glosa(db, glosa_id)
    _unidade_permitida(db, usuario, glosa.unidade_id)

    valores = dados.model_dump(exclude_unset=True)
    if "guia_id" in valores and valores["guia_id"] is not None:
        guia = _existe_guia(db, valores["guia_id"])
        _unidade_permitida(db, usuario, guia.unidade_id)
        glosa.guia_id = guia.id
        glosa.unidade_id = guia.unidade_id
    if "item_guia_id" in valores:
        if valores["item_guia_id"] is not None:
            item = db.get(ItemGuia, valores["item_guia_id"])
            if item is None or item.guia_id != glosa.guia_id:
                raise RegraViolada("O item de guia não pertence a esta guia.")
        glosa.item_guia_id = valores["item_guia_id"]
    if "lote_id" in valores:
        if valores["lote_id"] is not None:
            lote = _existe_lote(db, valores["lote_id"])
            if lote.convenio_id != glosa.guia.convenio_id:
                raise RegraViolada("O lote não pertence ao mesmo convênio da guia.")
        glosa.lote_id = valores["lote_id"]
    if "tipo_glosa" in valores:
        _status_valido(valores["tipo_glosa"], TIPO_GLOSA, "tipo_glosa", "glosa")
        glosa.tipo_glosa = valores["tipo_glosa"]
    if "valor_apresentado_centavos" in valores:
        glosa.valor_apresentado_centavos = valores["valor_apresentado_centavos"]
    if "valor_aprovado_centavos" in valores:
        glosa.valor_aprovado_centavos = valores["valor_aprovado_centavos"]
    if "valor_glosado_centavos" in valores:
        glosa.valor_glosado_centavos = valores["valor_glosado_centavos"]
    if glosa.valor_glosado_centavos > glosa.valor_apresentado_centavos:
        raise RegraViolada("O valor glosado não pode exceder o valor apresentado.")
    if "codigo_motivo" in valores:
        glosa.codigo_motivo = valores["codigo_motivo"]
    if "descricao_motivo" in valores:
        glosa.descricao_motivo = valores["descricao_motivo"]
    if "responsabilidade" in valores:
        _status_valido(valores["responsabilidade"], ("interna", "externa"), "responsabilidade", "glosa")
        glosa.responsabilidade = valores["responsabilidade"]
    if "responsavel_analise_id" in valores:
        glosa.responsavel_analise_id = valores["responsavel_analise_id"]
    if "data_recebimento" in valores:
        glosa.data_recebimento = valores["data_recebimento"]
    if "prazo_contestacao" in valores:
        glosa.prazo_contestacao = valores["prazo_contestacao"]
    if "status" in valores:
        _status_valido(valores["status"], STATUS_GLOSA, "status", "glosa")
        glosa.status = valores["status"]
    if "decisao" in valores:
        glosa.decisao = valores["decisao"]
    if "observacoes" in valores:
        glosa.observacoes = valores["observacoes"]

    registrar_auditoria(
        db, acao="faturamento.glosa_editar", entidade="glosa", entidade_id=glosa.id,
        unidade_id=glosa.unidade_id, usuario=usuario, detalhes={"alterados": sorted(valores)},
    )
    db.commit()
    return glosa


# ============================================================================
# Recursos
# ============================================================================

def listar_recursos(
    db: Session,
    pagina: int,
    por_pagina: int,
    glosa_id: int | None = None,
    guia_id: int | None = None,
    status: str | None = None,
    usuario: Usuario | None = None,
) -> dict:
    consulta = select(Recurso).options(joinedload(Recurso.glosa), joinedload(Recurso.guia))
    if glosa_id is not None:
        consulta = consulta.where(Recurso.glosa_id == glosa_id)
    if guia_id is not None:
        consulta = consulta.where(Recurso.guia_id == guia_id)
    if status is not None:
        consulta = consulta.where(Recurso.status == status)
    if usuario is not None and usuario.perfil != "admin":
        consulta = consulta.where(
            (Recurso.unidade_id.is_(None)) | (Recurso.unidade_id.in_(_unidades_do_usuario(db, usuario)))
        )
    consulta = consulta.order_by(Recurso.criado_em.desc(), Recurso.id)
    from app.core.paginacao import paginar
    return paginar(db, consulta, pagina, por_pagina)


def criar_recurso(db: Session, dados: RecursoIn, usuario: Usuario) -> Recurso:
    guia = _existe_guia(db, dados.guia_id)
    _unidade_permitida(db, usuario, guia.unidade_id)

    glosa = db.scalar(select(Glosa).where(Glosa.guia_id == guia.id).order_by(Glosa.id.desc()))
    if glosa is None:
        raise NaoEncontrado("Não há glosa para esta guia.")
    if dados.lote_id is not None and glosa.lote_id is not None and glosa.lote_id != dados.lote_id:
        raise RegraViolada("O lote não corresponde ao da glosa.")

    _status_valido(dados.status, STATUS_RECURSO, "status", "recurso")

    recurso = Recurso(
        unidade_id=guia.unidade_id,
        glosa_id=glosa.id,
        guia_id=guia.id,
        lote_id=dados.lote_id,
        protocolo=dados.protocolo,
        destinatario=dados.destinatario,
        data_envio=dados.data_envio,
        fundamentacao=dados.fundamentacao,
        valor_solicitado_centavos=dados.valor_solicitado_centavos or 0,
        valor_recuperado_centavos=0,
        saldo_glosado_centavos=glosa.valor_glosado_centavos,
        status=dados.status,
    )
    db.add(recurso)
    registrar_auditoria(
        db, acao="faturamento.recurso_criar", entidade="recurso", entidade_id=recurso.id,
        unidade_id=guia.unidade_id, usuario=usuario,
        detalhes={"glosa_id": glosa.id, "guia_id": guia.id, "status": dados.status},
    )
    db.commit()
    return recurso


def editar_recurso(db: Session, recurso_id: int, dados: RecursoEdicao, usuario: Usuario) -> Recurso:
    recurso = _existe_recurso(db, recurso_id)
    _unidade_permitida(db, usuario, recurso.unidade_id)

    valores = dados.model_dump(exclude_unset=True)
    if "guia_id" in valores and valores["guia_id"] is not None:
        guia = _existe_guia(db, valores["guia_id"])
        _unidade_permitida(db, usuario, guia.unidade_id)
        recurso.guia_id = guia.id
    if "lote_id" in valores:
        recurso.lote_id = valores["lote_id"]
    if "protocolo" in valores:
        recurso.protocolo = valores["protocolo"]
    if "destinatario" in valores:
        recurso.destinatario = valores["destinatario"]
    if "data_envio" in valores:
        recurso.data_envio = valores["data_envio"]
    if "fundamentacao" in valores:
        recurso.fundamentacao = valores["fundamentacao"]
    if "valor_solicitado_centavos" in valores:
        recurso.valor_solicitado_centavos = valores["valor_solicitado_centavos"]
    if "valor_recuperado_centavos" in valores:
        recurso.valor_recuperado_centavos = valores["valor_recuperado_centavos"]
    if "saldo_glosado_centavos" in valores:
        recurso.saldo_glosado_centavos = valores["saldo_glosado_centavos"]
    if "status" in valores:
        _status_valido(valores["status"], STATUS_RECURSO, "status", "recurso")
        recurso.status = valores["status"]
    if "decisao" in valores:
        recurso.decisao = valores["decisao"]
    if "data_decisao" in valores:
        recurso.data_decisao = valores["data_decisao"]
    if "responsavel_id" in valores:
        recurso.responsavel_id = valores["responsavel_id"]

    registrar_auditoria(
        db, acao="faturamento.recurso_editar", entidade="recurso", entidade_id=recurso.id,
        unidade_id=recurso.unidade_id, usuario=usuario, detalhes={"alterados": sorted(valores)},
    )
    db.commit()
    return recurso


# ============================================================================
# Recebimentos
# ============================================================================

def listar_recebimentos(
    db: Session,
    pagina: int,
    por_pagina: int,
    lote_id: int | None = None,
    status: str | None = None,
    usuario: Usuario | None = None,
) -> dict:
    consulta = select(Recebimento).options(joinedload(Recebimento.lote))
    if lote_id is not None:
        consulta = consulta.where(Recebimento.lote_id == lote_id)
    if status is not None:
        consulta = consulta.where(Recebimento.status == status)
    if usuario is not None and usuario.perfil != "admin":
        consulta = consulta.where(
            (Recebimento.lote.has(Lote.unidade_id.is_(None)))
            | (Recebimento.lote.has(Lote.unidade_id.in_(_unidades_do_usuario(db, usuario))))
        )
    consulta = consulta.order_by(Recebimento.data_recebimento.desc(), Recebimento.id)
    from app.core.paginacao import paginar
    return paginar(db, consulta, pagina, por_pagina)


def criar_recebimento(db: Session, dados: RecebimentoIn, usuario: Usuario) -> Recebimento:
    lote = _existe_lote(db, dados.lote_id)
    _unidade_permitida(db, usuario, lote.unidade_id)

    _status_valido(dados.status, STATUS_RECEBIMENTO, "status", "recebimento")

    diferenca = None
    if dados.valor_recebido_centavos != (lote.valor_aprovado_centavos or 0):
        diferenca = dados.valor_recebido_centavos - (lote.valor_aprovado_centavos or 0)

    recebimento = Recebimento(
        lote_id=lote.id,
        demonstrativo_id=dados.demonstrativo_id,
        valor_recebido_centavos=dados.valor_recebido_centavos,
        data_recebimento=dados.data_recebimento,
        data_prevista=dados.data_prevista,
        status=dados.status,
        diferenca_centavos=diferenca,
        observacoes=dados.observacoes,
    )
    db.add(recebimento)
    registrar_auditoria(
        db, acao="faturamento.recebimento_criar", entidade="recebimento", entidade_id=recebimento.id,
        unidade_id=lote.unidade_id, usuario=usuario,
        detalhes={"lote_id": lote.id, "numero_lote": lote.numero_lote,
                  "valor_recebido_centavos": dados.valor_recebido_centavos, "diferenca_centavos": diferenca},
    )
    db.commit()
    return recebimento


def editar_recebimento(db: Session, recebimento_id: int, dados: RecebimentoEdicao, usuario: Usuario) -> Recebimento:
    recebimento = _existe_recebimento(db, recebimento_id)
    lote = _existe_lote(db, recebimento.lote_id)
    _unidade_permitida(db, usuario, lote.unidade_id)

    valores = dados.model_dump(exclude_unset=True)
    if "lote_id" in valores and valores["lote_id"] is not None:
        novo_lote = _existe_lote(db, valores["lote_id"])
        _unidade_permitida(db, usuario, novo_lote.unidade_id)
        recebimento.lote_id = novo_lote.id
        lote = novo_lote
    if "demonstrativo_id" in valores:
        recebimento.demonstrativo_id = valores["demonstrativo_id"]
    if "valor_recebido_centavos" in valores:
        recebimento.valor_recebido_centavos = valores["valor_recebido_centavos"]
    if "data_recebimento" in valores:
        recebimento.data_recebimento = valores["data_recebimento"]
    if "data_prevista" in valores:
        recebimento.data_prevista = valores["data_prevista"]
    if "status" in valores:
        _status_valido(valores["status"], STATUS_RECEBIMENTO, "status", "recebimento")
        recebimento.status = valores["status"]
    if "diferenca_centavos" in valores:
        recebimento.diferenca_centavos = valores["diferenca_centavos"]
    elif "valor_recebido_centavos" in valores:
        recebimento.diferenca_centavos = recebimento.valor_recebido_centavos - (lote.valor_aprovado_centavos or 0)
    if "observacoes" in valores:
        recebimento.observacoes = valores["observacoes"]

    registrar_auditoria(
        db, acao="faturamento.recebimento_editar", entidade="recebimento", entidade_id=recebimento.id,
        unidade_id=lote.unidade_id, usuario=usuario, detalhes={"alterados": sorted(valores)},
    )
    db.commit()
    return recebimento


# ============================================================================
# Importações
# ============================================================================

def criar_importacao_historico(
    db: Session,
    *,
    tipo_arquivo: str,
    nome_arquivo: str,
    usuario: Usuario | None = None,
    unidade_id: int | None = None,
    hash_arquivo: str | None = None,
    versao_layout: str | None = None,
    protocolo: str | None = None,
    status: str = "processado",
    registros_processados: int = 0,
    registros_rejeitados: int = 0,
    erros: str | None = None,
) -> ImportacaoHistorico:
    _unidade_permitida(db, usuario, unidade_id)

    _status_valido(tipo_arquivo, TIPO_ARQUIVO_IMPORTACAO, "tipo_arquivo", "importação")
    _status_valido(status, STATUS_IMPORTACAO, "status", "importação")

    historico = ImportacaoHistorico(
        unidade_id=unidade_id,
        tipo_arquivo=tipo_arquivo,
        nome_arquivo=nome_arquivo,
        hash_arquivo=hash_arquivo,
        versao_layout=versao_layout,
        protocolo=protocolo,
        status=status,
        registros_processados=registros_processados,
        registros_rejeitados=registros_rejeitados,
        erros=erros,
        usuario_id=usuario.id if usuario is not None else None,
    )
    db.add(historico)
    registrar_auditoria(
        db, acao="faturamento.importacao_registrar", entidade="importacao_historico", entidade_id=historico.id,
        unidade_id=unidade_id, usuario=usuario,
        detalhes={"tipo_arquivo": tipo_arquivo, "nome_arquivo": nome_arquivo,
                  "registros_processados": registros_processados, "registros_rejeitados": registros_rejeitados},
    )
    db.commit()
    return historico


# ============================================================================
# Helpers internos
# ============================================================================

def _unidades_do_usuario(db: Session, usuario: Usuario) -> list[int]:
    """IDs das unidades vinculadas ao usuário (recepção/profissional)."""
    from app.atendimento.models import recepcao_unidade
    from app.clinicas.models import Profissional, profissional_unidade

    if usuario.perfil == "recepcao":
        vinculadas = db.scalars(
            select(recepcao_unidade.c.unidade_id).where(recepcao_unidade.c.usuario_id == usuario.id)
        )
    elif usuario.perfil == "profissional":
        profissional = db.scalar(select(Profissional).where(Profissional.usuario_id == usuario.id))
        if profissional is None:
            return []
        vinculadas = db.scalars(
            select(profissional_unidade.c.unidade_id).where(
                profissional_unidade.c.profissional_id == profissional.id
            )
        )
    else:
        return []
    return list(vinculadas)
