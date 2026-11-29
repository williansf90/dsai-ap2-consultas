"""Repasses e comissões (SPEC/2026-11-28-repasses-profissionais.md).

Regras por profissional × unidade (percentual ou fixo, vigência sem sobreposição), geração
automática idempotente quando a consulta está realizada e o pagamento particular pago (em
qualquer ordem), estorno cancelando o pendente ou gerando débito após liquidação, liquidação
pelo admin e consultas isoladas por profissional/unidade. Valores sempre inteiros (centavos);
auditoria na mesma transação.
"""
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.agendamento.models import Consulta
from app.auditoria.service import registrar as registrar_auditoria
from app.auth.models import Usuario
from app.clinicas.models import Profissional, TipoConsulta, Unidade
from app.convenios.models import Pagamento
from app.core.erros import Conflito, NaoEncontrado, RegraViolada
from app.core.tempo import FUSO_LOCAL, agora_utc
from app.repasses.models import (
    SITUACOES_AJUSTE,
    SITUACOES_REPASSE,
    TIPOS_REGRA,
    AjusteRepasse,
    RegraRepasse,
    Repasse,
)

POR_PAGINA = 20
MAX_POR_PAGINA = 100


def _intervalo(data_inicio: date, data_fim: date) -> tuple[datetime, datetime]:
    """Período fechado [00:00 de data_inicio, 00:00 do dia seguinte a data_fim), no fuso local."""
    if data_inicio > data_fim:
        raise RegraViolada("A data inicial não pode ser depois da data final.")
    inicio = datetime.combine(data_inicio, time.min, FUSO_LOCAL)
    fim = datetime.combine(data_fim, time.min, FUSO_LOCAL) + timedelta(days=1)
    return inicio, fim


# ---------- regras ----------


def _validar_alvos(db: Session, profissional_id: int, unidade_id: int) -> tuple[Profissional, Unidade]:
    profissional = db.get(Profissional, profissional_id)
    if profissional is None or not profissional.ativo:
        raise NaoEncontrado("Profissional não encontrado.")
    unidade = db.get(Unidade, unidade_id)
    if unidade is None or not unidade.ativa:
        raise NaoEncontrado("Unidade não encontrada.")
    return profissional, unidade


def _validar_valores(
    tipo: str, percentual: int | None, valor_fixo_centavos: int | None
) -> tuple[int | None, int | None]:
    """RR1: exatamente um dos dois valores, coerente com o tipo."""
    if tipo not in TIPOS_REGRA:
        raise RegraViolada("O tipo da regra deve ser 'percentual' ou 'fixo'.")
    if tipo == "percentual":
        if percentual is None or not 1 <= percentual <= 100:
            raise RegraViolada("Informe o percentual entre 1 e 100.")
        if valor_fixo_centavos is not None:
            raise RegraViolada("Uma regra percentual não deve ter valor fixo.")
        return percentual, None
    if valor_fixo_centavos is None or valor_fixo_centavos <= 0:
        raise RegraViolada("Informe o valor fixo em centavos (maior que zero).")
    if percentual is not None:
        raise RegraViolada("Uma regra de valor fixo não deve ter percentual.")
    return None, valor_fixo_centavos


def _conflito_vigencia(
    db: Session, profissional_id: int, unidade_id: int, inicio: date, fim: date | None, exceto_id: int | None = None
) -> bool:
    """RR3: vigências sobrepostas (inclusive nas bordas; fim nulo conta como infinito)."""
    clausulas = [
        RegraRepasse.profissional_id == profissional_id,
        RegraRepasse.unidade_id == unidade_id,
        or_(RegraRepasse.vigencia_fim.is_(None), RegraRepasse.vigencia_fim >= inicio),
    ]
    if fim is not None:
        clausulas.append(RegraRepasse.vigencia_inicio <= fim)
    consulta = select(RegraRepasse.id).where(*clausulas)
    if exceto_id is not None:
        consulta = consulta.where(RegraRepasse.id != exceto_id)
    return db.scalar(consulta) is not None


def _validar_vigencia(inicio: date, fim: date | None) -> tuple[date, date | None]:
    """RR2: início obrigatório; fim opcional e >= início."""
    if inicio is None:
        raise RegraViolada("Informe a vigência inicial da regra.")
    if fim is not None and fim < inicio:
        raise RegraViolada("A vigência final deve ser igual ou posterior à inicial.")
    return inicio, fim


def _regra_para_saida(db: Session, regra: RegraRepasse) -> dict:
    profissional = db.get(Profissional, regra.profissional_id)
    unidade = db.get(Unidade, regra.unidade_id)
    return {
        "id": regra.id,
        "profissional_id": regra.profissional_id,
        "profissional_nome": profissional.nome if profissional else "",
        "unidade_id": regra.unidade_id,
        "unidade_nome": unidade.nome if unidade else "",
        "tipo": regra.tipo,
        "percentual": regra.percentual,
        "valor_fixo_centavos": regra.valor_fixo_centavos,
        "vigencia_inicio": regra.vigencia_inicio,
        "vigencia_fim": regra.vigencia_fim,
        "criado_em": regra.criado_em,
        "atualizado_em": regra.atualizado_em,
    }


def regras(db: Session, profissional_id: int | None = None, unidade_id: int | None = None) -> list[dict]:
    consulta = select(RegraRepasse).order_by(RegraRepasse.vigencia_inicio.desc(), RegraRepasse.id.desc())
    if profissional_id is not None:
        consulta = consulta.where(RegraRepasse.profissional_id == profissional_id)
    if unidade_id is not None:
        consulta = consulta.where(RegraRepasse.unidade_id == unidade_id)
    return [_regra_para_saida(db, r) for r in db.scalars(consulta)]


def criar_regra(db: Session, usuario: Usuario, dados) -> dict:
    _validar_alvos(db, dados.profissional_id, dados.unidade_id)
    percentual, fixo = _validar_valores(dados.tipo, dados.percentual, dados.valor_fixo_centavos)
    inicio, fim = _validar_vigencia(dados.vigencia_inicio, dados.vigencia_fim)
    if _conflito_vigencia(db, dados.profissional_id, dados.unidade_id, inicio, fim):
        raise Conflito("Já existe uma regra deste profissional nesta unidade com vigência sobreposta.")
    regra = RegraRepasse(
        profissional_id=dados.profissional_id, unidade_id=dados.unidade_id, tipo=dados.tipo,
        percentual=percentual, valor_fixo_centavos=fixo, vigencia_inicio=inicio, vigencia_fim=fim,
    )
    db.add(regra)
    db.flush()
    detalhes = {"profissional_id": dados.profissional_id, "unidade_id": dados.unidade_id,
                "tipo": dados.tipo, "vigencia_inicio": inicio.isoformat(),
                "vigencia_fim": fim.isoformat() if fim else None}
    detalhes["percentual" if dados.tipo == "percentual" else "valor_fixo_centavos"] = percentual if percentual else fixo
    registrar_auditoria(
        db, acao="regra_repasse.criar", entidade="regra_repasse", entidade_id=regra.id,
        unidade_id=dados.unidade_id, usuario=usuario, detalhes=detalhes,
    )
    db.commit()
    return _regra_para_saida(db, regra)


def editar_regra(db: Session, usuario: Usuario, regra_id: int, dados) -> dict:
    regra = db.get(RegraRepasse, regra_id)
    if regra is None:
        raise NaoEncontrado("Regra não encontrada.")
    valores = dados.model_dump(exclude_unset=True)
    # valores efetivos após a edição
    tipo = valores.get("tipo", regra.tipo)
    percentual = valores.get("percentual", regra.percentual)
    fixo = valores.get("valor_fixo_centavos", regra.valor_fixo_centavos)
    inicio = valores.get("vigencia_inicio", regra.vigencia_inicio)
    fim = valores.get("vigencia_fim", regra.vigencia_fim)
    percentual, fixo = _validar_valores(tipo, percentual, fixo)
    inicio, fim = _validar_vigencia(inicio, fim)
    if _conflito_vigencia(db, regra.profissional_id, regra.unidade_id, inicio, fim, exceto_id=regra.id):
        raise Conflito("Já existe uma regra deste profissional nesta unidade com vigência sobreposta.")
    regra.tipo, regra.percentual, regra.valor_fixo_centavos = tipo, percentual, fixo
    regra.vigencia_inicio, regra.vigencia_fim = inicio, fim
    regra.atualizado_em = agora_utc()
    registrar_auditoria(
        db, acao="regra_repasse.editar", entidade="regra_repasse", entidade_id=regra.id,
        unidade_id=regra.unidade_id, usuario=usuario,
        detalhes={"alterados": sorted(valores), "profissional_id": regra.profissional_id,
                  "unidade_id": regra.unidade_id},
    )
    db.commit()
    return _regra_para_saida(db, regra)


def _regra_vigente(db: Session, profissional_id: int, unidade_id: int, dia: date) -> RegraRepasse | None:
    """Regra da dupla vigente na data (RR3 garante no máximo uma)."""
    return db.scalar(
        select(RegraRepasse)
        .where(
            RegraRepasse.profissional_id == profissional_id,
            RegraRepasse.unidade_id == unidade_id,
            RegraRepasse.vigencia_inicio <= dia,
            or_(RegraRepasse.vigencia_fim.is_(None), RegraRepasse.vigencia_fim >= dia),
        )
        .order_by(RegraRepasse.vigencia_inicio.desc(), RegraRepasse.id.desc())
        .limit(1)
    )


# ---------- geração automática ----------


def gerar_repasse_se_pago(db: Session, consulta: Consulta) -> int | None:
    """RG1–RG4: gera o repasse quando a consulta está realizada e o pagamento particular pago.

    Idempotente: a unicidade de `consulta_id` + ON CONFLICT DO NOTHING impede duplicidade,
    mesmo com pagamento e finalização em qualquer ordem. Retorna o id criado (ou None).
    """
    if consulta.status != "realizada" or consulta.forma_pagamento != "particular":
        return None
    pagamento = consulta.pagamento
    if pagamento is None or pagamento.status != "pago":
        return None
    dia = consulta.inicio.astimezone(FUSO_LOCAL).date()
    regra = _regra_vigente(db, consulta.profissional_id, consulta.unidade_id, dia)
    if regra is None:
        return None
    recebido = pagamento.valor_centavos
    if regra.tipo == "percentual":
        valor = (recebido * regra.percentual + 50) // 100  # arredonda metade para cima
        percentual_aplicado, fixo_aplicado = regra.percentual, None
    else:
        valor = min(regra.valor_fixo_centavos, recebido)  # nunca excede o recebido
        percentual_aplicado, fixo_aplicado = None, regra.valor_fixo_centavos
    resultado = db.execute(
        pg_insert(Repasse)
        .values(
            consulta_id=consulta.id,
            profissional_id=consulta.profissional_id,
            unidade_id=consulta.unidade_id,
            regra_id=regra.id,
            valor_recebido_centavos=recebido,
            tipo_aplicado=regra.tipo,
            percentual_aplicado=percentual_aplicado,
            valor_fixo_aplicado_centavos=fixo_aplicado,
            valor_repasse_centavos=valor,
            situacao="pendente",
        )
        .on_conflict_do_nothing(index_elements=["consulta_id"])
        .returning(Repasse.id)
    )
    repasse_id = resultado.scalar_one_or_none()
    if repasse_id is not None:
        detalhes = {"consulta_id": consulta.id, "valor_recebido_centavos": recebido,
                    "valor_repasse_centavos": valor, "tipo": regra.tipo}
        detalhes["percentual" if regra.tipo == "percentual" else "valor_fixo_centavos"] = (
            percentual_aplicado if regra.tipo == "percentual" else fixo_aplicado
        )
        registrar_auditoria(
            db, acao="repasse.gerar", entidade="repasse", entidade_id=repasse_id,
            unidade_id=consulta.unidade_id, usuario=None, detalhes=detalhes,
        )
    return repasse_id


def tratar_estorno(db: Session, consulta: Consulta, motivo: str) -> None:
    """RE1–RE4: estorno do pagamento cancela repasse pendente; após liquidação, gera débito.

    Chamado dentro do fluxo de estorno (mesma transação). Nada é apagado.
    """
    repasse = db.scalar(select(Repasse).where(Repasse.consulta_id == consulta.id))
    if repasse is None:
        return
    if repasse.situacao == "pendente":
        repasse.situacao = "cancelado"
        repasse.cancelado_em = agora_utc()
        registrar_auditoria(
            db, acao="repasse.cancelar", entidade="repasse", entidade_id=repasse.id,
            unidade_id=consulta.unidade_id, usuario=None,
            detalhes={"consulta_id": consulta.id, "valor_centavos": repasse.valor_repasse_centavos,
                      "motivo": motivo},
        )
    elif repasse.situacao == "liquidado":
        existe = db.scalar(select(AjusteRepasse.id).where(
            AjusteRepasse.repasse_id == repasse.id, AjusteRepasse.tipo == "debito_estorno"
        ))
        if existe is None:
            ajuste = AjusteRepasse(
                repasse_id=repasse.id, tipo="debito_estorno",
                valor_centavos=repasse.valor_repasse_centavos, situacao="pendente",
                motivo=motivo or "Estorno do pagamento",
            )
            db.add(ajuste)
            db.flush()
            registrar_auditoria(
                db, acao="ajuste_repasse.criar", entidade="ajuste_repasse", entidade_id=ajuste.id,
                unidade_id=consulta.unidade_id, usuario=None,
                detalhes={"repasse_id": repasse.id, "consulta_id": consulta.id,
                          "valor_centavos": ajuste.valor_centavos, "motivo": ajuste.motivo},
            )


# ---------- consultas (admin e profissional) ----------


def _base_consulta():
    return (
        select(
            Repasse,
            Consulta.inicio,
            TipoConsulta.nome,
            Pagamento.forma,
            Profissional.nome,
            Unidade.nome,
        )
        .join(Consulta, Repasse.consulta_id == Consulta.id)
        .join(TipoConsulta, Consulta.tipo_consulta_id == TipoConsulta.id)
        .join(Pagamento, Pagamento.consulta_id == Consulta.id)
        .join(Profissional, Repasse.profissional_id == Profissional.id)
        .join(Unidade, Repasse.unidade_id == Unidade.id)
    )


def _item(linha) -> dict:
    repasse, inicio, tipo_consulta, forma, prof_nome, unidade_nome = linha
    return {
        "id": repasse.id,
        "consulta_id": repasse.consulta_id,
        "consulta_inicio": inicio,
        "tipo_consulta": tipo_consulta,
        "forma_pagamento": forma,
        "profissional_id": repasse.profissional_id,
        "profissional_nome": prof_nome,
        "unidade_id": repasse.unidade_id,
        "unidade_nome": unidade_nome,
        "valor_recebido_centavos": repasse.valor_recebido_centavos,
        "valor_repasse_centavos": repasse.valor_repasse_centavos,
        "tipo_aplicado": repasse.tipo_aplicado,
        "situacao": repasse.situacao,
        "criado_em": repasse.criado_em,
        "liquidado_em": repasse.liquidado_em,
    }


def _detalhe(db: Session, linha) -> dict:
    repasse = linha[0]
    item = _item(linha)
    responsavel = db.get(Usuario, repasse.liquidado_por_id) if repasse.liquidado_por_id else None
    item.update({
        "regra_id": repasse.regra_id,
        "percentual_aplicado": repasse.percentual_aplicado,
        "valor_fixo_aplicado_centavos": repasse.valor_fixo_aplicado_centavos,
        "liquidado_valor_centavos": repasse.liquidado_valor_centavos,
        "liquidado_por_nome": responsavel.nome if responsavel else None,
        "cancelado_em": repasse.cancelado_em,
    })
    return item


def _validar_filtro_unidade(db: Session, unidade_id: int | None) -> int | None:
    if unidade_id is None:
        return None
    unidade = db.get(Unidade, unidade_id)
    if unidade is None or not unidade.ativa:
        raise NaoEncontrado("Unidade não encontrada.")
    return unidade_id


def _validar_filtro_profissional(db: Session, profissional_id: int | None) -> int | None:
    if profissional_id is None:
        return None
    profissional = db.get(Profissional, profissional_id)
    if profissional is None or not profissional.ativo:
        raise NaoEncontrado("Profissional não encontrado.")
    return profissional_id


def listar(
    db: Session,
    usuario: Usuario,
    data_inicio: date,
    data_fim: date,
    profissional_id: int | None,
    unidade_id: int | None,
    situacao: str | None,
    pagina: int,
    por_pagina: int,
) -> dict:
    """RQ1: lista paginada de repasses por período (criado_em), profissional, unidade e situação."""
    if situacao is not None and situacao not in SITUACOES_REPASSE:
        raise RegraViolada("Situação inválida para repasses.")
    inicio, fim = _intervalo(data_inicio, data_fim)
    profissional = _validar_filtro_profissional(db, profissional_id)
    unidade = _validar_filtro_unidade(db, unidade_id)
    por_pagina = max(1, min(por_pagina, MAX_POR_PAGINA))
    pagina = max(pagina, 1)
    filtros = [Repasse.criado_em >= inicio, Repasse.criado_em < fim]
    if profissional is not None:
        filtros.append(Repasse.profissional_id == profissional)
    if unidade is not None:
        filtros.append(Repasse.unidade_id == unidade)
    if situacao is not None:
        filtros.append(Repasse.situacao == situacao)
    base = _base_consulta()
    total = db.scalar(select(func.count()).select_from(base.where(*filtros).subquery())) or 0
    linhas = db.execute(
        base.where(*filtros).order_by(Repasse.criado_em.desc(), Repasse.id.desc())
        .limit(por_pagina).offset((pagina - 1) * por_pagina)
    ).all()
    return {
        "itens": [_item(l) for l in linhas],
        "total": total,
        "pagina": pagina,
        "paginas": max((total + por_pagina - 1) // por_pagina, 1),
    }


def detalhe(db: Session, repasse_id: int) -> dict:
    repasse = db.scalar(select(Repasse).where(Repasse.id == repasse_id))
    if repasse is None:
        raise NaoEncontrado("Repasse não encontrado.")
    linha = db.execute(_base_consulta().where(Repasse.id == repasse_id)).one()
    return _detalhe(db, linha)


def liquidar(db: Session, usuario: Usuario, repasse_id: int) -> dict:
    """RL1–RL2: pendente → liquidado, registrando data, valor e responsável."""
    repasse = db.get(Repasse, repasse_id)
    if repasse is None:
        raise NaoEncontrado("Repasse não encontrado.")
    if repasse.situacao != "pendente":
        raise RegraViolada("Apenas repasses pendentes podem ser liquidados.")
    repasse.situacao = "liquidado"
    repasse.liquidado_em = agora_utc()
    repasse.liquidado_por_id = usuario.id
    repasse.liquidado_valor_centavos = repasse.valor_repasse_centavos
    registrar_auditoria(
        db, acao="repasse.liquidar", entidade="repasse", entidade_id=repasse.id,
        unidade_id=repasse.unidade_id, usuario=usuario,
        detalhes={"consulta_id": repasse.consulta_id, "valor_centavos": repasse.valor_repasse_centavos},
    )
    db.commit()
    return detalhe(db, repasse.id)


def resumo(
    db: Session,
    usuario: Usuario,
    data_inicio: date,
    data_fim: date,
    profissional_id: int | None,
    unidade_id: int | None,
) -> list[dict]:
    """RQ2: resumo por profissional no período (fechamento mensal), agregado no banco."""
    inicio, fim = _intervalo(data_inicio, data_fim)
    profissional = _validar_filtro_profissional(db, profissional_id)
    unidade = _validar_filtro_unidade(db, unidade_id)
    filtros = [Repasse.criado_em >= inicio, Repasse.criado_em < fim]
    if profissional is not None:
        filtros.append(Repasse.profissional_id == profissional)
    if unidade is not None:
        filtros.append(Repasse.unidade_id == unidade)
    linhas = db.execute(
        select(Repasse.profissional_id, Profissional.nome, Repasse.situacao,
               func.coalesce(func.sum(Repasse.valor_repasse_centavos), 0), func.count())
        .join(Profissional, Repasse.profissional_id == Profissional.id)
        .where(*filtros)
        .group_by(Repasse.profissional_id, Profissional.nome, Repasse.situacao)
    ).all()
    por_profissional: dict[int, dict] = {}
    for p_id, nome, situacao, soma, contagem in linhas:
        registro = por_profissional.setdefault(
            p_id,
            {"profissional_id": p_id, "nome": nome, "pendente_centavos": 0,
             "liquidado_centavos": 0, "cancelado_centavos": 0, "quantidade": 0,
             "debitos_pendentes_centavos": 0},
        )
        registro[f"{situacao}_centavos"] += int(soma)
        registro["quantidade"] += int(contagem)
    # débitos pendentes (ajustes) criados no período, por profissional do repasse de origem
    linhas_ajustes = db.execute(
        select(Repasse.profissional_id, func.coalesce(func.sum(AjusteRepasse.valor_centavos), 0))
        .join(Repasse, AjusteRepasse.repasse_id == Repasse.id)
        .where(AjusteRepasse.situacao == "pendente", AjusteRepasse.criado_em >= inicio, AjusteRepasse.criado_em < fim)
        .group_by(Repasse.profissional_id)
    ).all()
    for p_id, soma in linhas_ajustes:
        por_profissional.setdefault(
            p_id,
            {"profissional_id": p_id, "nome": "", "pendente_centavos": 0,
             "liquidado_centavos": 0, "cancelado_centavos": 0, "quantidade": 0,
             "debitos_pendentes_centavos": 0},
        )["debitos_pendentes_centavos"] += int(soma)
    for registro in por_profissional.values():
        if not registro["nome"]:
            profissional_reg = db.get(Profissional, registro["profissional_id"])
            registro["nome"] = profissional_reg.nome if profissional_reg else ""
    return sorted(por_profissional.values(), key=lambda r: r["nome"])


# ---------- ajustes (débitos) ----------


def ajustes(
    db: Session,
    usuario: Usuario,
    data_inicio: date,
    data_fim: date,
    profissional_id: int | None,
    situacao: str | None,
) -> list[dict]:
    """Débitos/ajustes do período, com profissional e responsável pela compensação."""
    if situacao is not None and situacao not in SITUACOES_AJUSTE:
        raise RegraViolada("Situação inválida para ajustes.")
    inicio, fim = _intervalo(data_inicio, data_fim)
    profissional = _validar_filtro_profissional(db, profissional_id)
    filtros = [AjusteRepasse.criado_em >= inicio, AjusteRepasse.criado_em < fim]
    if profissional is not None:
        filtros.append(Repasse.profissional_id == profissional)
    if situacao is not None:
        filtros.append(AjusteRepasse.situacao == situacao)
    linhas = db.execute(
        select(
            AjusteRepasse, Repasse.consulta_id, Repasse.profissional_id,
            Profissional.nome, Usuario.nome,
        )
        .join(Repasse, AjusteRepasse.repasse_id == Repasse.id)
        .join(Profissional, Repasse.profissional_id == Profissional.id)
        .outerjoin(Usuario, AjusteRepasse.compensado_por_id == Usuario.id)
        .where(*filtros)
        .order_by(AjusteRepasse.criado_em.desc(), AjusteRepasse.id.desc())
    ).all()
    return [
        {
            "id": a.id,
            "repasse_id": a.repasse_id,
            "consulta_id": consulta_id,
            "tipo": a.tipo,
            "valor_centavos": a.valor_centavos,
            "situacao": a.situacao,
            "motivo": a.motivo,
            "profissional_id": p_id,
            "profissional_nome": p_nome,
            "criado_em": a.criado_em,
            "compensado_em": a.compensado_em,
            "compensado_por_nome": u_nome,
        }
        for a, consulta_id, p_id, p_nome, u_nome in linhas
    ]


def compensar_ajuste(db: Session, usuario: Usuario, ajuste_id: int) -> dict:
    """RL3: débito pendente → compensado, registrando responsável."""
    ajuste = db.get(AjusteRepasse, ajuste_id)
    if ajuste is None:
        raise NaoEncontrado("Ajuste não encontrado.")
    if ajuste.situacao != "pendente":
        raise RegraViolada("Apenas ajustes pendentes podem ser compensados.")
    repasse = db.get(Repasse, ajuste.repasse_id)
    ajuste.situacao = "compensado"
    ajuste.compensado_em = agora_utc()
    ajuste.compensado_por_id = usuario.id
    registrar_auditoria(
        db, acao="ajuste_repasse.compensar", entidade="ajuste_repasse", entidade_id=ajuste.id,
        unidade_id=repasse.unidade_id if repasse else None, usuario=usuario,
        detalhes={"repasse_id": ajuste.repasse_id, "valor_centavos": ajuste.valor_centavos},
    )
    db.commit()
    return {
        "id": ajuste.id,
        "repasse_id": ajuste.repasse_id,
        "consulta_id": repasse.consulta_id if repasse else None,
        "tipo": ajuste.tipo,
        "valor_centavos": ajuste.valor_centavos,
        "situacao": ajuste.situacao,
        "motivo": ajuste.motivo,
        "profissional_id": repasse.profissional_id if repasse else None,
        "profissional_nome": "",
        "criado_em": ajuste.criado_em,
        "compensado_em": ajuste.compensado_em,
        "compensado_por_nome": usuario.nome,
    }


# ---------- extrato do profissional ----------


def _profissional_do_usuario(db: Session, usuario: Usuario) -> Profissional | None:
    return db.scalar(select(Profissional).where(Profissional.usuario_id == usuario.id))


def minhas(db: Session, usuario: Usuario, data_inicio: date, data_fim: date) -> list[dict]:
    """RQ4: somente os repasses do profissional autenticado (id derivado do token)."""
    profissional = _profissional_do_usuario(db, usuario)
    if profissional is None:
        return []
    inicio, fim = _intervalo(data_inicio, data_fim)
    linhas = db.execute(
        _base_consulta()
        .where(
            Repasse.profissional_id == profissional.id,
            Repasse.criado_em >= inicio, Repasse.criado_em < fim,
        )
        .order_by(Repasse.criado_em.desc(), Repasse.id.desc())
    ).all()
    return [_item(l) for l in linhas]


def resumo_profissional(db: Session, usuario: Usuario) -> dict:
    """Totais gerais do extrato: pendente, liquidado e débitos pendentes."""
    profissional = _profissional_do_usuario(db, usuario)
    if profissional is None:
        return {"pendente_centavos": 0, "liquidado_centavos": 0,
                "debitos_pendentes_centavos": 0, "quantidade": 0}
    pendente, liquidado, quantidade = db.execute(
        select(
            func.coalesce(func.sum(Repasse.valor_repasse_centavos).filter(Repasse.situacao == "pendente"), 0),
            func.coalesce(func.sum(Repasse.valor_repasse_centavos).filter(Repasse.situacao == "liquidado"), 0),
            func.count(Repasse.id),
        ).where(Repasse.profissional_id == profissional.id)
    ).one()
    debitos = db.scalar(
        select(func.coalesce(func.sum(AjusteRepasse.valor_centavos), 0))
        .join(Repasse, AjusteRepasse.repasse_id == Repasse.id)
        .where(Repasse.profissional_id == profissional.id, AjusteRepasse.situacao == "pendente")
    ) or 0
    return {
        "pendente_centavos": int(pendente),
        "liquidado_centavos": int(liquidado),
        "debitos_pendentes_centavos": int(debitos),
        "quantidade": int(quantidade),
    }


def detalhe_profissional(db: Session, usuario: Usuario, repasse_id: int) -> dict:
    """Detalhe do próprio repasse; repasse de outro profissional é inacessível (404)."""
    profissional = _profissional_do_usuario(db, usuario)
    if profissional is None:
        raise NaoEncontrado("Repasse não encontrado.")
    repasse = db.get(Repasse, repasse_id)
    if repasse is None or repasse.profissional_id != profissional.id:
        raise NaoEncontrado("Repasse não encontrado.")
    linha = db.execute(_base_consulta().where(Repasse.id == repasse_id)).one()
    return _detalhe(db, linha)
