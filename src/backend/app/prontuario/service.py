"""Prontuário eletrônico: histórico somente leitura do paciente, com anotações protegidas
pela política existente de visibilidade e acesso registrado na trilha de auditoria.

SPEC/2026-11-29-prontuario-eletronico.md — o profissional é identificado pela sessão
autenticada (nunca por parâmetro) e nenhuma leitura altera consultas ou anotações.
"""
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.agendamento.models import Consulta
from app.atendimento.service import anotacao_autorizada
from app.auditoria.service import registrar as registrar_auditoria
from app.auth.models import Usuario
from app.clinicas.models import Profissional, TipoConsulta
from app.core.erros import NaoEncontrado, Proibido, RegraViolada
from app.core.paginacao import paginar
from app.core.tempo import FUSO_LOCAL

POR_PAGINA_PRONTUARIO = 10
MAX_POR_PAGINA = 50


def _paciente(db: Session, paciente_id: int) -> Usuario:
    paciente = db.get(Usuario, paciente_id)
    if paciente is None or paciente.perfil != "paciente":
        raise NaoEncontrado("Paciente não encontrado.")
    return paciente


def _janela(data_inicio: date | None, data_fim: date | None) -> tuple[datetime | None, datetime | None]:
    """Filtro opcional por período em America/Sao_Paulo, aplicado sobre o início da consulta."""
    inicio = datetime.combine(data_inicio, time.min, FUSO_LOCAL) if data_inicio is not None else None
    fim = datetime.combine(data_fim + timedelta(days=1), time.min, FUSO_LOCAL) if data_fim is not None else None
    if inicio is not None and fim is not None and inicio > fim:
        raise RegraViolada("A data inicial deve ser anterior à data final.")
    return inicio, fim


def _para_item(db: Session, consulta: Consulta, autor: Usuario, eu: Profissional | None) -> dict:
    """Item do histórico sem conteúdo clínico: apenas a autorização para ver a anotação.

    O indicador da anamnese (SPEC/2026-11-29-anamnese-pre-consulta.md) aparece somente
    para consultas do próprio profissional, com versão submetida; nunca para colegas.
    """
    from app.anamnese import service as anamnese

    return {
        "consulta_id": consulta.id,
        "inicio": consulta.inicio,
        "fim": consulta.fim,
        "status": consulta.status,
        "profissional": {
            "id": consulta.profissional.id,
            "nome": consulta.profissional.nome,
            "registro": consulta.profissional.registro,
        },
        "especialidade": {
            "id": consulta.tipo_consulta.especialidade.id,
            "nome": consulta.tipo_consulta.especialidade.nome,
        },
        "unidade": {"id": consulta.unidade.id, "nome": consulta.unidade.nome},
        "tipo_consulta": {"id": consulta.tipo_consulta.id, "nome": consulta.tipo_consulta.nome},
        "anotacao_autorizada": anotacao_autorizada(db, consulta, autor, eu=eu),
        "anamnese": anamnese.indicador(db, consulta, autor),
    }


def _registrar_acesso(db: Session, paciente: Usuario, autor: Usuario, eu: Profissional | None,
                      consulta_id: int | None = None) -> None:
    """RN8: prontuario.consultar na trilha de auditoria, sem conteúdo clínico (RN3 da auditoria)."""
    detalhes: dict = {"paciente_id": paciente.id}
    if eu is not None:
        detalhes["profissional_id"] = eu.id
    if consulta_id is not None:
        detalhes["consulta_id"] = consulta_id
    registrar_auditoria(
        db, acao="prontuario.consultar", entidade="paciente", entidade_id=paciente.id,
        unidade_id=None, usuario=autor, detalhes=detalhes,
    )


def historico(
    db: Session,
    autor: Usuario,
    paciente_id: int,
    *,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    pagina: int = 1,
    por_pagina: int = POR_PAGINA_PRONTUARIO,
) -> dict:
    """Consultas do paciente, do mais recente para o mais antigo, paginadas no banco.

    O histórico devolve somente metadados das consultas; o conteúdo da anotação fica no
    detalhe, sob a política de visibilidade existente (autor ou mesma especialidade).
    """
    paciente = _paciente(db, paciente_id)
    por_pagina = max(1, min(por_pagina, MAX_POR_PAGINA))
    inicio, fim = _janela(data_inicio, data_fim)
    eu = db.scalar(select(Profissional).where(Profissional.usuario_id == autor.id))
    consulta = (
        select(Consulta)
        .where(Consulta.paciente_id == paciente.id)
        .order_by(Consulta.inicio.desc(), Consulta.id.desc())
        .options(joinedload(Consulta.tipo_consulta).joinedload(TipoConsulta.especialidade))
    )
    if inicio is not None:
        consulta = consulta.where(Consulta.inicio >= inicio)
    if fim is not None:
        consulta = consulta.where(Consulta.inicio < fim)
    resultado = paginar(db, consulta, pagina, por_pagina)
    _registrar_acesso(db, paciente, autor, eu)
    db.commit()
    return {
        "paciente": {"id": paciente.id, "nome": paciente.nome, "cpf": paciente.cpf},
        "itens": [_para_item(db, c, autor, eu) for c in resultado["itens"]],
        "total": resultado["total"],
        "pagina": resultado["pagina"],
        "paginas": resultado["paginas"],
    }


def detalhe(db: Session, autor: Usuario, paciente_id: int, consulta_id: int) -> dict:
    """Detalhe de um atendimento com a anotação, quando a política existente autoriza.

    Consulta de outro paciente é indistinguível de inexistente (404); profissional sem
    autorização para a anotação recebe 403.
    """
    paciente = _paciente(db, paciente_id)
    eu = db.scalar(select(Profissional).where(Profissional.usuario_id == autor.id))
    consulta = db.scalar(
        select(Consulta)
        .where(Consulta.id == consulta_id)
        .options(joinedload(Consulta.tipo_consulta).joinedload(TipoConsulta.especialidade))
    )
    if consulta is None or consulta.paciente_id != paciente.id:
        raise NaoEncontrado("Atendimento não encontrado.")
    if not anotacao_autorizada(db, consulta, autor, eu=eu):
        raise Proibido("Você não tem acesso à anotação deste atendimento.")
    item = _para_item(db, consulta, autor, eu)
    item["anotacao"] = consulta.anotacao
    _registrar_acesso(db, paciente, autor, eu, consulta_id=consulta.id)
    db.commit()
    return item
