"""Relatórios e indicadores de gestão: agregações no banco, pela data da consulta.

As consultas são agrupadas por dia (no fuso da aplicação) e por status; nada de
carregar as consultas para a memória nem de N+1. O resumo por profissional vem de
uma segunda agregação com join. Nenhum dado pessoal de paciente é retornado.
"""
from datetime import date, datetime, time, timedelta

from sqlalchemy import Date, cast, func, literal_column, select
from sqlalchemy.orm import Session

from app.agendamento.models import STATUS_ATIVOS, Consulta
from app.atendimento.models import recepcao_unidade
from app.auth.models import Usuario
from app.clinicas.models import Profissional, Unidade, profissional_unidade
from app.convenios.models import Pagamento
from app.core.erros import NaoEncontrado, Proibido, RegraViolada
from app.core.tempo import FUSO_LOCAL

STATUS_CANCELADOS = ("cancelada_paciente", "cancelada_clinica")


def _intervalo(data_inicio: date, data_fim: date) -> tuple[datetime, datetime]:
    """Período fechado: [00:00 de data_inicio, 00:00 do dia seguinte a data_fim), no fuso local."""
    if data_inicio > data_fim:
        raise RegraViolada("A data inicial não pode ser depois da data final.")
    inicio = datetime.combine(data_inicio, time.min, FUSO_LOCAL)
    fim = datetime.combine(data_fim, time.min, FUSO_LOCAL) + timedelta(days=1)
    return inicio, fim


def _dia_local(coluna, deslocamento_min: int) -> date:
    """Dia civil da consulta no fuso da aplicação.

    O deslocamento UTC vem do ZoneInfo em Python (calculado no início do período) e é
    aplicado como intervalo, porque o PostgreSQL embutido dos testes não tem tzdata
    para `timezone(nome, ...)`. O projeto já adota UTC-3 fixo para America/Sao_Paulo
    (sem horário de verão desde 2019; ver `localParaIso` no frontend).
    """
    return cast(coluna + literal_column(f"make_interval(mins => {deslocamento_min})"), Date)


def _validar_acesso_unidade(db: Session, usuario: Usuario, unidade_id: int | None) -> int | None:
    """Admin: todas as unidades (None) ou uma específica. Recepção: só as vinculadas."""
    if unidade_id is None:
        if usuario.perfil != "admin":
            raise RegraViolada("Informe a unidade para consultar os relatórios.")
        return None
    unidade = db.get(Unidade, unidade_id)
    if unidade is None or not unidade.ativa:
        raise NaoEncontrado("Unidade não encontrada.")
    if usuario.perfil != "admin":
        vinculada = db.scalar(select(recepcao_unidade.c.unidade_id).where(
            recepcao_unidade.c.usuario_id == usuario.id,
            recepcao_unidade.c.unidade_id == unidade_id,
        ))
        if vinculada is None:
            raise Proibido("Você não tem acesso aos relatórios desta unidade.")
    return unidade_id


def _validar_profissional(db: Session, profissional_id: int) -> int:
    profissional = db.get(Profissional, profissional_id)
    if profissional is None or not profissional.ativo:
        raise NaoEncontrado("Profissional não encontrado.")
    return profissional_id


def _agrupar(linhas) -> tuple[dict, dict]:
    """(dia, status, contagem) -> totais por status e por dia."""
    por_status = {s: 0 for s in ("realizada", *STATUS_ATIVOS, *STATUS_CANCELADOS, "faltou")}
    por_dia: dict[date, dict[str, int]] = {}
    for dia, status, contagem in linhas:
        por_status[status] += contagem
        registro = por_dia.setdefault(dia, {"total": 0, "realizadas": 0, "agendadas": 0, "canceladas": 0, "faltas": 0})
        registro["total"] += contagem
        if status == "realizada":
            registro["realizadas"] += contagem
        elif status in STATUS_ATIVOS:
            registro["agendadas"] += contagem
        elif status in STATUS_CANCELADOS:
            registro["canceladas"] += contagem
        elif status == "faltou":
            registro["faltas"] += contagem
    return por_status, por_dia


def _taxa(parte: int, todo: int) -> float | None:
    if todo == 0:
        return None
    return round(parte * 100 / todo, 1)


def indicadores(
    db: Session,
    usuario: Usuario,
    data_inicio: date,
    data_fim: date,
    unidade_id: int | None,
    profissional_id: int | None,
) -> dict:
    inicio, fim = _intervalo(data_inicio, data_fim)
    unidade = _validar_acesso_unidade(db, usuario, unidade_id)
    if profissional_id is not None:
        _validar_profissional(db, profissional_id)

    filtros = [Consulta.inicio >= inicio, Consulta.inicio < fim]
    if unidade is not None:
        filtros.append(Consulta.unidade_id == unidade)
    if profissional_id is not None:
        filtros.append(Consulta.profissional_id == profissional_id)

    # 1ª agregação: consultas por dia e por status (base dos indicadores e da evolução diária).
    # GROUP BY pelo alias "dia": o PostgreSQL não casa a expressão parametrizada com o SELECT.
    deslocamento_min = int(inicio.utcoffset().total_seconds() // 60)
    dia = _dia_local(Consulta.inicio, deslocamento_min).label("dia")
    linhas = db.execute(
        select(dia, Consulta.status, func.count()).where(*filtros)
        .group_by("dia", Consulta.status)
    ).all()
    por_status, por_dia = _agrupar(linhas)

    realizadas = por_status["realizada"]
    agendadas = sum(por_status[s] for s in STATUS_ATIVOS)
    canceladas = sum(por_status[s] for s in STATUS_CANCELADOS)
    faltas = por_status["faltou"]
    total = sum(por_dia[d]["total"] for d in por_dia)

    # dias sem consulta entram zerados (a evolução diária cobre o período inteiro)
    dias = []
    dia_atual = data_inicio
    while dia_atual <= data_fim:
        registro = por_dia.get(dia_atual, {"total": 0, "realizadas": 0, "agendadas": 0, "canceladas": 0, "faltas": 0})
        dias.append({"data": dia_atual, **registro})
        dia_atual += timedelta(days=1)

    # 2ª agregação: resumo por profissional (join apenas para o nome)
    linhas_profissionais = db.execute(
        select(Consulta.profissional_id, Profissional.nome, Consulta.status, func.count())
        .join(Profissional, Consulta.profissional_id == Profissional.id)
        .where(*filtros)
        .group_by(Consulta.profissional_id, Profissional.nome, Consulta.status)
    ).all()
    por_profissional: dict[int, dict] = {}
    for profissional_id_linha, nome, status, contagem in linhas_profissionais:
        registro = por_profissional.setdefault(
            profissional_id_linha,
            {"profissional_id": profissional_id_linha, "nome": nome, "total": 0,
             "realizadas": 0, "canceladas": 0, "faltas": 0},
        )
        registro["total"] += contagem
        if status == "realizada":
            registro["realizadas"] += contagem
        elif status in STATUS_CANCELADOS:
            registro["canceladas"] += contagem
        elif status == "faltou":
            registro["faltas"] += contagem

    return {
        "indicadores": {
            "total": total,
            "realizadas": realizadas,
            "agendadas": agendadas,
            "canceladas": canceladas,
            "faltas": faltas,
            "taxa_comparecimento": _taxa(realizadas, realizadas + faltas),
            "taxa_cancelamento": _taxa(canceladas, total),
        },
        "por_dia": dias,
        "por_profissional": sorted(por_profissional.values(), key=lambda p: p["nome"]),
    }


def profissionais_disponiveis(db: Session, usuario: Usuario, unidade_id: int | None) -> list[Profissional]:
    """Profissionais ativos para o filtro; com unidade informada, só os vinculados a ela."""
    unidade = _validar_acesso_unidade(db, usuario, unidade_id)
    consulta = select(Profissional).where(Profissional.ativo.is_(True)).order_by(Profissional.nome)
    if unidade is not None:
        consulta = (
            consulta.join(profissional_unidade, profissional_unidade.c.profissional_id == Profissional.id)
            .where(profissional_unidade.c.unidade_id == unidade)
        )
    return list(db.scalars(consulta))


# ---------- financeiro (SPEC/2026-11-28-relatorios-financeiros.md) ----------


def _soma_e_contagem(db: Session, *, condicoes: list, coluna_data, inicio: datetime, fim: datetime, escopo: list) -> tuple[int, int]:
    """Soma (centavos) e contagem de pagamentos enquadrados pela coluna de data correta."""
    filtros = [*condicoes, coluna_data >= inicio, coluna_data < fim, *escopo]
    valor, contagem = db.execute(
        select(func.coalesce(func.sum(Pagamento.valor_centavos), 0), func.count(Pagamento.id))
        .join(Consulta, Pagamento.consulta_id == Consulta.id)
        .where(*filtros)
    ).one()
    return int(valor), int(contagem)


def financeiro(
    db: Session,
    usuario: Usuario,
    data_inicio: date,
    data_fim: date,
    unidade_id: int | None,
    profissional_id: int | None,
) -> dict:
    """Painel de caixa por período: recebido (pago_em), pendente (criado_em) e estornado (estornado_em).

    Agregações no banco; o join pagamento→consulta é 1:1 (consulta_id único), então não
    há duplicação de valores. Nenhum dado de paciente é retornado.
    """
    inicio, fim = _intervalo(data_inicio, data_fim)
    unidade = _validar_acesso_unidade(db, usuario, unidade_id)
    if profissional_id is not None:
        _validar_profissional(db, profissional_id)

    escopo: list = []
    if unidade is not None:
        escopo.append(Consulta.unidade_id == unidade)
    if profissional_id is not None:
        escopo.append(Consulta.profissional_id == profissional_id)

    # Recebido: dinheiro que entrou no período (pago_em), mesmo que estornado depois —
    # o estorno muta o status do mesmo registro mas preserva pago_em (RN10).
    recebido, pagos = _soma_e_contagem(
        db, condicoes=[Pagamento.status.in_(("pago", "estornado"))], coluna_data=Pagamento.pago_em,
        inicio=inicio, fim=fim, escopo=escopo,
    )
    pendente, pendentes = _soma_e_contagem(
        db, condicoes=[Pagamento.status == "pendente"], coluna_data=Pagamento.criado_em,
        inicio=inicio, fim=fim, escopo=escopo,
    )
    # Estornado: devolução do período (estornado_em); estorno de valor nunca pago
    # (pago_em nulo, pendente cancelado) não é saída de caixa.
    estornado, estornados = _soma_e_contagem(
        db, condicoes=[Pagamento.status == "estornado", Pagamento.pago_em.is_not(None)],
        coluna_data=Pagamento.estornado_em, inicio=inicio, fim=fim, escopo=escopo,
    )

    # recebidos agrupados por forma, por unidade e por profissional (3 agregações no banco)
    def _agrupar(colunas, joins, order_by):
        consulta = (
            select(*colunas, func.coalesce(func.sum(Pagamento.valor_centavos), 0))
            .join(Consulta, Pagamento.consulta_id == Consulta.id)
        )
        for alvo in joins:
            consulta = consulta.join(alvo["modelo"], alvo["condicao"])
        return db.execute(
            consulta.where(
                Pagamento.status.in_(("pago", "estornado")),  # recebido mesmo que estornado depois
                Pagamento.pago_em >= inicio, Pagamento.pago_em < fim, *escopo,
            )
            .group_by(*colunas)
            .order_by(*order_by)
        ).all()

    linhas_forma = _agrupar([Pagamento.forma], [], [func.sum(Pagamento.valor_centavos).desc(), Pagamento.forma])
    linhas_unidade = _agrupar(
        [Consulta.unidade_id, Unidade.nome],
        [{"modelo": Unidade, "condicao": Consulta.unidade_id == Unidade.id}],
        [Unidade.nome],
    )
    linhas_profissional = _agrupar(
        [Consulta.profissional_id, Profissional.nome],
        [{"modelo": Profissional, "condicao": Consulta.profissional_id == Profissional.id}],
        [Profissional.nome],
    )

    # evolução diária no fuso da aplicação (mesmo deslocamento fixo do relatório operacional)
    deslocamento_min = int(inicio.utcoffset().total_seconds() // 60)
    dia_recebido = _dia_local(Pagamento.pago_em, deslocamento_min).label("dia")
    dia_estornado = _dia_local(Pagamento.estornado_em, deslocamento_min).label("dia")
    por_dia: dict[date, dict[str, int]] = {}
    for dia, valor in db.execute(
        select(dia_recebido, func.coalesce(func.sum(Pagamento.valor_centavos), 0))
        .join(Consulta, Pagamento.consulta_id == Consulta.id)
        .where(
            Pagamento.status.in_(("pago", "estornado")),
            Pagamento.pago_em >= inicio, Pagamento.pago_em < fim, *escopo,
        )
        .group_by("dia")
    ):
        por_dia.setdefault(dia, {"recebido": 0, "estornado": 0})["recebido"] += int(valor)
    for dia, valor in db.execute(
        select(dia_estornado, func.coalesce(func.sum(Pagamento.valor_centavos), 0))
        .join(Consulta, Pagamento.consulta_id == Consulta.id)
        .where(
            Pagamento.status == "estornado", Pagamento.pago_em.is_not(None),
            Pagamento.estornado_em >= inicio, Pagamento.estornado_em < fim, *escopo,
        )
        .group_by("dia")
    ):
        por_dia.setdefault(dia, {"recebido": 0, "estornado": 0})["estornado"] += int(valor)
    dias = []
    dia_atual = data_inicio
    while dia_atual <= data_fim:
        registro = por_dia.get(dia_atual, {"recebido": 0, "estornado": 0})
        dias.append({"data": dia_atual, "recebido_centavos": registro["recebido"],
                     "estornado_centavos": registro["estornado"]})
        dia_atual += timedelta(days=1)

    return {
        "indicadores": {
            "recebido_centavos": recebido,
            "pendente_centavos": pendente,
            "estornado_centavos": estornado,
            "receita_liquida_centavos": recebido - estornado,
            "pagos": pagos,
            "pendentes": pendentes,
            "estornados": estornados,
        },
        "por_forma": [{"forma": forma, "valor_centavos": int(valor)} for forma, valor in linhas_forma],
        "por_unidade": [{"unidade_id": u_id, "nome": nome, "valor_centavos": int(valor)}
                        for u_id, nome, valor in linhas_unidade],
        "por_profissional": [{"profissional_id": p_id, "nome": nome, "valor_centavos": int(valor)}
                             for p_id, nome, valor in linhas_profissional],
        "por_dia": dias,
    }
