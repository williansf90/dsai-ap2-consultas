"""Regras de negócio de agendamentos recorrentes.

SPEC/2026-11-29-agendamentos-recorrentes.md — criação integral (tudo ou nada),
cálculo de periodicidades (diária/semanal/quinzenal/mensal), validação de
conflitos, gestão de ocorrências, integração com notificações, salas e auditoria.
"""
import calendar
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session

from app.agenda.service import carregar_dados_agenda, gerar_horarios, consultas_ativas_entre
from app.agendamento.models import STATUS_ATIVOS, Consulta, HistoricoStatus
from app.agendamento.service import (
    mudar_status, _estornar_pagamento, obter_para_transicao, _commit, _carteirinha_valida,
)
from app.auditoria.service import registrar as registrar_auditoria
from app.auth.models import Usuario
from app.atendimento.models import recepcao_unidade
from app.clinicas.models import Profissional, TipoConsulta, Unidade, profissional_unidade
from app.core.erros import Conflito, NaoEncontrado, Proibido, RegraViolada
from app.core.tempo import FUSO_LOCAL, agora_utc
from app.notificacoes.service import (
    notificar_consulta_marcada,
    notificar_consulta_cancelada_clinica,
    notificar_consulta_remarcada,
)
from app.recorrencia.models import SerieRecorrente
from app.salas import service as salas
from types import SimpleNamespace

PERIODICIDADES = ("diaria", "semanal", "quinzenal", "mensal")

EQUIPE = ("recepcao", "admin")


# ---------- cálculo de ocorrências ----------

def _somar_meses(data: date, meses: int) -> date:
    """Adiciona meses a uma data; se o dia não existir no mês destino, usa o último dia."""
    mes = data.month - 1 + meses
    ano = data.year + mes // 12
    mes = mes % 12 + 1
    ultimo_dia = calendar.monthrange(ano, mes)[1]
    dia = min(data.day, ultimo_dia)
    return date(ano, mes, dia)


def _proxima_data(data_atual: date, periodicidade: str, dias_semana: list[int] | None) -> date:
    """Encontra a próxima data de ocorrência após `data_atual`."""
    if periodicidade == "diaria":
        return data_atual + timedelta(days=1)
    if periodicidade == "semanal":
        if dias_semana:
            dias_ordenados = sorted(set(dias_semana))
            atual_wd = data_atual.weekday()
            for d in dias_ordenados:
                if d > atual_wd:
                    return data_atual + timedelta(days=d - atual_wd)
            return data_atual + timedelta(days=7 - atual_wd + dias_ordenados[0])
        return data_atual + timedelta(days=7)
    if periodicidade == "quinzenal":
        if dias_semana:
            dias_set = set(dias_semana)
            for offset in range(1, 15):
                cand = data_atual + timedelta(days=offset)
                if cand.weekday() in dias_set:
                    return cand
            return data_atual + timedelta(days=14)
        return data_atual + timedelta(days=14)
    if periodicidade == "mensal":
        return _somar_meses(data_atual, 1)
    raise RegraViolada(f"Periodicidade inválida: {periodicidade}")


def gerar_datas_ocorrencias(
    data_inicial: date,
    periodicidade: str,
    dias_semana: list[int] | None,
    quantidade_sessoes: int | None,
    data_final: date | None,
) -> list[date]:
    """Gera a lista de datas de ocorrência respeitando condições de encerramento."""
    if quantidade_sessoes is None and data_final is None:
        raise RegraViolada("Informe pelo menos quantidade de sessões ou data final.")
    datas: list[date] = []
    data_atual = data_inicial
    while True:
        if quantidade_sessoes is not None and len(datas) >= quantidade_sessoes:
            break
        if data_final is not None and data_atual > data_final:
            break
        if periodicidade in ("semanal", "quinzenal") and dias_semana:
            if data_atual.weekday() not in dias_semana:
                data_atual = _proxima_data(data_atual, periodicidade, dias_semana)
                continue
        datas.append(data_atual)
        data_atual = _proxima_data(data_atual, periodicidade, dias_semana)
    return datas


def _montar_inicio_fim(data_oc: date, horario: time, duracao_min: int) -> tuple[datetime, datetime]:
    """Combina data local + horário em datetimes UTC (início e fim)."""
    inicio_local = datetime.combine(data_oc, horario, FUSO_LOCAL)
    fim_local = inicio_local + timedelta(minutes=duracao_min)
    return inicio_local.astimezone(timezone.utc), fim_local.astimezone(timezone.utc)


# ---------- validação de conflitos ----------

def _validar_conflitos_ocorrencia(
    db: Session,
    profissional: Profissional,
    unidade_id: int,
    sala_id: int | None,
    inicio: datetime,
    fim: datetime,
    data_oc: date,
    unidade: Unidade,
    excluir_consulta_id: int | None = None,
    excluir_horario: tuple[datetime, datetime] | None = None,
) -> str | None:
    """Retorna motivo do conflito ou None se o horário estiver livre."""
    # Unidade funciona neste dia da semana?
    if data_oc.weekday() not in unidade.dias_funcionamento:
        return "Unidade não funciona neste dia da semana."
    # Feriado da unidade nesta data
    from app.agenda.models import Feriado
    feriado = db.scalar(
        select(Feriado).where(
            Feriado.data == data_oc,
            or_(Feriado.unidade_id.is_(None), Feriado.unidade_id == unidade_id),
        )
    )
    if feriado:
        return "Feriado na unidade nesta data."
    # Horário dentro do expediente da unidade
    horario_utc = inicio.astimezone(timezone.utc)
    hora_local = horario_utc.astimezone(FUSO_LOCAL).time()
    if hora_local < unidade.abertura or hora_local >= unidade.fechamento:
        return "Fora do horário de expediente da unidade."
    # Profissional tem grade para este dia?
    dados = carregar_dados_agenda(db, [profissional.id], data_oc, data_oc)[profissional.id]
    # Ao remarcar uma ocorrência, o próprio horário original dela será
    # liberado, portanto não deve ser tratado como ocupado na grade.
    if excluir_horario is not None:
        dados.ocupados = [o for o in dados.ocupados if o != excluir_horario]
    tem_grade = any(
        h.inicio == inicio and h.unidade_id == unidade_id
        for h in gerar_horarios(dados, (fim - inicio).seconds // 60, data_oc, data_oc, agora_utc())
    )

    # Sempre verificar consultas ativas que conflitam (inclusive quando há grade)
    ocupados = consultas_ativas_entre(db, profissional.id, inicio, fim)
    if excluir_consulta_id is not None:
        ocupados = [o for o in ocupados if o.id != excluir_consulta_id]
    if ocupados:
        return "Profissional já tem consulta neste horário."

    if not tem_grade:
        # Verificar bloqueios
        from app.agenda.models import Bloqueio
        bloqueio = db.scalar(
            select(Bloqueio).where(
                Bloqueio.profissional_id == profissional.id,
                Bloqueio.inicio < fim,
                Bloqueio.fim > inicio,
            )
        )
        if bloqueio:
            return "Profissional está bloqueado neste horário."
        return "Fora da grade de atendimento do profissional."
    # Sala disponível
    if sala_id is not None:
        sala_filtros = [
            Consulta.sala_id == sala_id,
            Consulta.status.in_(STATUS_ATIVOS),
            Consulta.inicio < fim,
            Consulta.fim > inicio,
        ]
        if excluir_consulta_id is not None:
            sala_filtros.append(Consulta.id != excluir_consulta_id)
        sala_ocupada = db.scalar(
            select(Consulta.id).where(*sala_filtros)
        )
        if sala_ocupada is not None:
            return "Sala já está ocupada neste horário."
    return None


# ---------- CRUD de séries ----------

def _unidades_autorizadas(db: Session, usuario: Usuario) -> list[int] | None:
    """IDs das unidades que o usuário pode acessar. None = admin (todas)."""
    if usuario.perfil == "admin":
        return None
    if usuario.perfil == "recepcao":
        return list(
            db.scalars(
                select(recepcao_unidade.c.unidade_id).where(
                    recepcao_unidade.c.usuario_id == usuario.id
                )
            ).all()
        )
    if usuario.perfil == "profissional":
        profissional = db.scalar(
            select(Profissional).where(Profissional.usuario_id == usuario.id)
        )
        if profissional is None:
            return []
        return list(
            db.scalars(
                select(profissional_unidade.c.unidade_id).where(
                    profissional_unidade.c.profissional_id == profissional.id
                )
            ).all()
        )
    return []  # paciente não gerencia séries


def _verifica_unidade_autorizada(db: Session, usuario: Usuario, unidade_id: int) -> None:
    autorizadas = _unidades_autorizadas(db, usuario)
    if autorizadas is None:
        return
    if unidade_id not in autorizadas:
        raise Proibido("Você não tem acesso a esta unidade.")


def _paciente_valido(db: Session, paciente_id: int) -> Usuario:
    paciente = db.get(Usuario, paciente_id)
    if paciente is None or paciente.perfil != "paciente" or not paciente.ativo:
        raise NaoEncontrado("Paciente não encontrado.")
    return paciente


def _profissional_valido(db: Session, profissional_id: int) -> Profissional:
    profissional = db.get(Profissional, profissional_id)
    if profissional is None or not profissional.ativo:
        raise NaoEncontrado("Profissional não encontrado.")
    return profissional


def _tipo_valido(db: Session, profissional: Profissional, tipo_consulta_id: int) -> TipoConsulta:
    tipo = db.get(TipoConsulta, tipo_consulta_id)
    if tipo is None or tipo.especialidade_id not in {e.id for e in profissional.especialidades}:
        raise RegraViolada("Este tipo de consulta não é atendido por este profissional.")
    return tipo


def criar_serie(db: Session, usuario: Usuario, dados) -> tuple[SerieRecorrente, list[Consulta], list[dict]]:
    """Cria uma série recorrente com todas as ocorrências (transação integral).

    Devolve (serie, consultas_criadas, conflitos). Se houver conflitos,
    nada é persistido e conflitos é preenchido com a lista de problemas.
    """
    _verifica_unidade_autorizada(db, usuario, dados.unidade_id)
    paciente = _paciente_valido(db, dados.paciente_id)
    profissional = _profissional_valido(db, dados.profissional_id)
    tipo = _tipo_valido(db, profissional, dados.tipo_consulta_id)
    unidade = db.get(Unidade, dados.unidade_id)
    if unidade is None or not unidade.ativa:
        raise NaoEncontrado("Unidade não encontrada.")

    # Verificar que o profissional atende nesta unidade
    unidades_profissional = {u.id for u in profissional.unidades}
    if usuario.perfil != "admin" and dados.unidade_id not in unidades_profissional:
        raise RegraViolada("Este profissional não atende nesta unidade.")

    datas = gerar_datas_ocorrencias(
        dados.data_inicial, dados.periodicidade, dados.dias_semana,
        dados.quantidade_sessoes, dados.data_final,
    )
    if not datas:
        raise RegraViolada("Não foi possível gerar ocorrências com os parâmetros informados.")

    duracao = dados.duracao_min or tipo.duracao_min

    # ---------- validar TODAS as ocorrências antes de persistir ----------
    conflitos: list[dict] = []
    ocorrencias_validadas: list[tuple[date, datetime, datetime]] = []

    # Carregar agenda do profissional para todo o intervalo (batch)
    data_inicio_intervalo = datas[0]
    data_fim_intervalo = datas[-1]
    dados_agenda = carregar_dados_agenda(db, [profissional.id], data_inicio_intervalo, data_fim_intervalo)[profissional.id]

    for i, data_oc in enumerate(datas, start=1):
        inicio, fim = _montar_inicio_fim(data_oc, dados.horario, duracao)
        motivo = None

        # Feriado
        from app.agenda.models import Feriado
        feriado = db.scalar(
            select(Feriado).where(
                Feriado.data == data_oc,
                or_(Feriado.unidade_id.is_(None), Feriado.unidade_id == dados.unidade_id),
            )
        )
        if feriado:
            motivo = "Feriado na unidade nesta data."
        # Dia de funcionamento da unidade
        elif data_oc.weekday() not in unidade.dias_funcionamento:
            motivo = "Unidade não funciona neste dia da semana."
        # Horário dentro do expediente
        elif inicio.astimezone(FUSO_LOCAL).time() < unidade.abertura or fim.astimezone(FUSO_LOCAL).time() > unidade.fechamento:
            motivo = "Fora do horário de expediente da unidade."
        # Profissional disponível (grade + consultas + bloqueios)
        else:
            disponivel = any(
                h.inicio == inicio and h.unidade_id == dados.unidade_id
                for h in gerar_horarios(dados_agenda, duracao, data_oc, data_oc, agora_utc())
            )
            if not disponivel:
                ocupados = consultas_ativas_entre(db, profissional.id, inicio, fim)
                if ocupados:
                    motivo = "Profissional já tem consulta neste horário."
                else:
                    from app.agenda.models import Bloqueio
                    bloqueio = db.scalar(
                        select(Bloqueio).where(
                            Bloqueio.profissional_id == profissional.id,
                            Bloqueio.inicio < fim,
                            Bloqueio.fim > inicio,
                        )
                    )
                    if bloqueio:
                        motivo = "Profissional está bloqueado neste horário."
                    else:
                        motivo = "Fora da grade de atendimento do profissional."
        # Sala disponível
        if motivo is None and dados.sala_id is not None:
            sala_ocupada = db.scalar(
                select(Consulta.id).where(
                    Consulta.sala_id == dados.sala_id,
                    Consulta.status.in_(STATUS_ATIVOS),
                    Consulta.inicio < fim,
                    Consulta.fim > inicio,
                )
            )
            if sala_ocupada is not None:
                motivo = "Sala já está ocupada neste horário."

        if motivo:
            conflitos.append({
                "numero_sessao": i,
                "data": data_oc.isoformat(),
                "horario": dados.horario.strftime("%H:%M"),
                "motivo": motivo,
            })
        else:
            ocorrencias_validadas.append((data_oc, inicio, fim))

    if conflitos:
        raise Conflito(
            "Não foi possível criar a série: existem conflitos em algumas ocorrências.",
            ocorrencias_conflitantes=conflitos,
            total_ocorrencias=len(datas),
            total_conflitos=len(conflitos),
        )

    # ---------- forma de pagamento ----------
    forma_pagamento = dados.forma_pagamento
    carteirinha = None
    preco_centavos = tipo.preco_centavos
    if forma_pagamento == "convenio":
        primeiro_inicio = _montar_inicio_fim(datas[0], dados.horario, duracao)[0]
        carteirinha = _carteirinha_valida(db, paciente, dados.carteirinha_id, primeiro_inicio, profissional, dados.unidade_id)
        preco_centavos = 0
    elif forma_pagamento == "particular":
        carteirinha = None
        preco_centavos = tipo.preco_centavos
    else:
        raise RegraViolada("Forma de pagamento inválida. Use particular ou convenio.")

    # ---------- criar série e ocorrências (tudo ou nada) ----------
    serie = SerieRecorrente(
        paciente_id=paciente.id,
        profissional_id=profissional.id,
        unidade_id=dados.unidade_id,
        tipo_consulta_id=tipo.id,
        sala_id=dados.sala_id,
        data_inicial=dados.data_inicial,
        data_final=dados.data_final,
        quantidade_sessoes=dados.quantidade_sessoes,
        periodicidade=dados.periodicidade,
        dias_semana=dados.dias_semana,
        horario=dados.horario,
        duracao_min=duracao,
        observacao=dados.observacao,
        ativa=True,
        criado_por_id=usuario.id,
    )
    db.add(serie)
    db.flush()

    consultas_criadas: list[Consulta] = []
    for idx, (data_oc, inicio, fim) in enumerate(ocorrencias_validadas, start=1):
        # Alocar sala (usar a da série ou auto-alocar)
        sala_id = dados.sala_id
        if sala_id is None:
            try:
                sala_id = salas.alocar(db, unidade_id=dados.unidade_id, inicio=inicio, fim=fim)
            except Conflito:
                # Se não houver sala, criar sem sala (fluxo preservado)
                sala_id = None

        consulta = Consulta(
            paciente_id=paciente.id,
            profissional_id=profissional.id,
            unidade_id=dados.unidade_id,
            tipo_consulta_id=tipo.id,
            sala_id=sala_id,
            inicio=inicio,
            fim=fim,
            status="marcada",
            forma_pagamento=forma_pagamento,
            preco_centavos=preco_centavos,
            carteirinha_id=carteirinha.id if carteirinha is not None else None,
            remarcacoes=0,
            consulta_origem_id=None,
            criado_por_id=usuario.id,
            serie_id=serie.id,
        )
        db.add(consulta)
        db.flush()
        if sala_id is not None:
            salas.registrar_alocacao(db, consulta=consulta, usuario=usuario)
        consultas_criadas.append(consulta)

    # Histórico de status para cada consulta criada (não apenas a primeira)
    for consulta in consultas_criadas:
        db.add(HistoricoStatus(
            consulta_id=consulta.id,
            de_status=None, para_status="marcada",
            usuario_id=usuario.id, em=agora_utc(),
        ))

    # Notificações (uma por consulta criada)
    for consulta in consultas_criadas:
        notificar_consulta_marcada(db, paciente, consulta)

    registrar_auditoria(
        db,
        acao="serie.criar",
        entidade="serie_recorrente",
        entidade_id=serie.id,
        unidade_id=serie.unidade_id,
        usuario=usuario,
        detalhes={
            "serie_id": serie.id,
            "paciente_id": paciente.id,
            "profissional_id": profissional.id,
            "quantidade_ocorrencias": len(consultas_criadas),
            "periodicidade": serie.periodicidade,
        },
    )
    _commit(db)
    db.refresh(serie)
    return serie, consultas_criadas, []


def listar_series(
    db: Session,
    usuario: Usuario,
    *,
    paciente_id: int | None = None,
    profissional_id: int | None = None,
    unidade_id: int | None = None,
    ativa: bool | None = None,
    pagina: int = 1,
    por_pagina: int = 20,
) -> dict:
    """Lista séries com isolamento por unidade e paginação."""
    autorizadas = _unidades_autorizadas(db, usuario)
    consulta = select(SerieRecorrente)

    if usuario.perfil == "paciente":
        consulta = consulta.where(SerieRecorrente.paciente_id == usuario.id)
    else:
        if autorizadas is not None:
            consulta = consulta.where(SerieRecorrente.unidade_id.in_(autorizadas))
        if unidade_id is not None:
            if autorizadas is not None and unidade_id not in autorizadas:
                raise Proibido("Você não tem acesso a esta unidade.")
            consulta = consulta.where(SerieRecorrente.unidade_id == unidade_id)

    if paciente_id is not None:
        if usuario.perfil == "paciente" and paciente_id != usuario.id:
            raise Proibido("Você só pode ver suas próprias séries.")
        consulta = consulta.where(SerieRecorrente.paciente_id == paciente_id)
    if profissional_id is not None:
        consulta = consulta.where(SerieRecorrente.profissional_id == profissional_id)
    if ativa is not None:
        consulta = consulta.where(SerieRecorrente.ativa == ativa)

    consulta = consulta.order_by(SerieRecorrente.criado_em.desc(), SerieRecorrente.id.desc())

    from app.core.paginacao import paginar
    resultado = paginar(db, consulta, pagina, por_pagina)

    # Enriquecer com nomes e contagem de ocorrências
    itens = []
    for s in resultado["itens"]:
        total_oc = db.scalar(
            select(func.count()).select_from(Consulta).where(Consulta.serie_id == s.id)
        ) or 0
        itens.append({
            "id": s.id,
            "paciente_id": s.paciente_id,
            "paciente_nome": s.paciente.nome,
            "profissional_id": s.profissional_id,
            "profissional_nome": s.profissional.nome,
            "unidade_id": s.unidade_id,
            "unidade_nome": s.unidade.nome,
            "tipo_consulta_id": s.tipo_consulta_id,
            "tipo_consulta_nome": s.tipo_consulta.nome,
            "data_inicial": s.data_inicial,
            "data_final": s.data_final,
            "quantidade_sessoes": s.quantidade_sessoes,
            "periodicidade": s.periodicidade,
            "ativa": s.ativa,
            "criado_em": s.criado_em,
            "total_ocorrencias": total_oc,
        })
    resultado["itens"] = itens
    return resultado


def obter_serie(db: Session, usuario: Usuario, serie_id: int) -> dict:
    """Detalhe da série com todas as ocorrências."""
    serie = db.get(SerieRecorrente, serie_id)
    if serie is None:
        raise NaoEncontrado("Série recorrente não encontrada.")
    _verifica_unidade_autorizada(db, usuario, serie.unidade_id)
    if usuario.perfil == "paciente" and serie.paciente_id != usuario.id:
        raise Proibido("Você só pode ver suas próprias séries.")

    ocorrencias = list(db.scalars(
        select(Consulta)
        .where(Consulta.serie_id == serie_id)
        .order_by(Consulta.inicio)
    ))
    return {
        "id": serie.id,
        "paciente_id": serie.paciente_id,
        "paciente_nome": serie.paciente.nome,
        "profissional_id": serie.profissional_id,
        "profissional_nome": serie.profissional.nome,
        "unidade_id": serie.unidade_id,
        "unidade_nome": serie.unidade.nome,
        "tipo_consulta_id": serie.tipo_consulta_id,
        "tipo_consulta_nome": serie.tipo_consulta.nome,
        "sala": {"id": serie.sala.id, "nome": serie.sala.nome, "codigo": serie.sala.codigo, "tipo": serie.sala.tipo} if serie.sala else None,
        "data_inicial": serie.data_inicial,
        "data_final": serie.data_final,
        "quantidade_sessoes": serie.quantidade_sessoes,
        "periodicidade": serie.periodicidade,
        "dias_semana": serie.dias_semana,
        "horario": serie.horario,
        "duracao_min": serie.duracao_min,
        "observacao": serie.observacao,
        "ativa": serie.ativa,
        "total_ocorrencias": len(ocorrencias),
        "criado_por_id": serie.criado_por_id,
        "criado_em": serie.criado_em,
        "atualizado_em": serie.atualizado_em,
        "ocorrencias": [
            {
                "id": c.id,
                "inicio": c.inicio,
                "fim": c.fim,
                "status": c.status,
                "numero_sessao": idx + 1,
                "forma_pagamento": c.forma_pagamento,
                "carteirinha_id": c.carteirinha_id,
                "sala": {"id": c.sala.id, "nome": c.sala.nome, "codigo": c.sala.codigo} if c.sala else None,
            }
            for idx, c in enumerate(ocorrencias)
        ],
    }


def editar_serie(db: Session, usuario: Usuario, serie_id: int, dados) -> SerieRecorrente:
    """Edita a configuração da série; aplica apenas a ocorrências futuras não realizadas."""
    serie = db.get(SerieRecorrente, serie_id)
    if serie is None:
        raise NaoEncontrado("Série recorrente não encontrada.")
    _verifica_unidade_autorizada(db, usuario, serie.unidade_id)

    agora = agora_utc()
    tipo = serie.tipo_consulta
    duracao = dados.duracao_min or serie.duracao_min or tipo.duracao_min

    # Ocorrências futuras não realizadas
    futuro = db.scalars(
        select(Consulta)
        .where(
            Consulta.serie_id == serie_id,
            Consulta.status.in_(("marcada", "confirmada")),
            Consulta.inicio > agora,
        )
        .order_by(Consulta.inicio)
    ).all()

    if not futuro:
        raise RegraViolada("Não há ocorrências futuras ativas para editar.")

    # Validar novos horários para todas as ocorrências futuras
    for c in futuro:
        novo_inicio = c.inicio
        novo_fim = c.fim
        if dados.horario is not None or dados.duracao_min is not None:
            h = dados.horario if dados.horario is not None else c.inicio.astimezone(FUSO_LOCAL).time()
            d = dados.duracao_min if dados.duracao_min is not None else serie.duracao_min
            data_oc = c.inicio.astimezone(FUSO_LOCAL).date()
            novo_inicio_local = datetime.combine(data_oc, h, FUSO_LOCAL)
            novo_inicio = novo_inicio_local.astimezone(timezone.utc)
            novo_fim = novo_inicio + timedelta(minutes=d)

        motivo = _validar_conflitos_ocorrencia(
            db, serie.profissional, serie.unidade_id,
            dados.sala_id if dados.sala_id is not None else serie.sala_id,
            novo_inicio, novo_fim, c.inicio.astimezone(FUSO_LOCAL).date(), serie.unidade,
        )
        if motivo:
            raise Conflito(
                f"Conflito na ocorrência de {c.inicio.strftime('%d/%m/%Y')}: {motivo}.",
                ocorrencias_conflitantes=[{
                    "numero_sessao": idx + 1,
                    "data": c.inicio.astimezone(FUSO_LOCAL).date().isoformat(),
                    "horario": c.inicio.astimezone(FUSO_LOCAL).strftime("%H:%M"),
                    "motivo": motivo,
                }],
                total_ocorrencias=len(futuro),
                total_conflitos=1,
            )

    # Aplicar alterações
    alterado = False
    if dados.horario is not None:
        serie.horario = dados.horario
        alterado = True
    if dados.duracao_min is not None:
        serie.duracao_min = dados.duracao_min
        alterado = True
    if dados.tipo_consulta_id is not None:
        tipo = _tipo_valido(db, serie.profissional, dados.tipo_consulta_id)
        serie.tipo_consulta_id = tipo.id
        alterado = True
    if dados.sala_id is not None:
        serie.sala_id = dados.sala_id
        alterado = True
    if dados.observacao is not None:
        serie.observacao = dados.observacao
        alterado = True

    if not alterado:
        raise RegraViolada("Nenhum campo para alterar foi informado.")

    db.flush()

    # Atualizar ocorrências futuras com novos horários
    for c in futuro:
        if dados.horario is not None or dados.duracao_min is not None:
            inicio_antigo = c.inicio
            h = dados.horario if dados.horario is not None else c.inicio.astimezone(FUSO_LOCAL).time()
            d = dados.duracao_min if dados.duracao_min is not None else serie.duracao_min
            data_oc = c.inicio.astimezone(FUSO_LOCAL).date()
            novo_inicio_local = datetime.combine(data_oc, h, FUSO_LOCAL)
            c.inicio = novo_inicio_local.astimezone(timezone.utc)
            c.fim = c.inicio + timedelta(minutes=d)
            db.flush()
            notificar_consulta_remarcada(db, serie.paciente, SimpleNamespace(inicio=inicio_antigo), c)

    registrar_auditoria(
        db,
        acao="serie.editar",
        entidade="serie_recorrente",
        entidade_id=serie.id,
        unidade_id=serie.unidade_id,
        usuario=usuario,
        detalhes={
            "serie_id": serie.id,
            "ocorrencias_atualizadas": len(futuro),
        },
    )
    _commit(db)
    db.refresh(serie)
    return serie


def cancelar_serie(db: Session, usuario: Usuario, serie_id: int) -> SerieRecorrente:
    """Cancela todas as ocorrências futuras ativas da série."""
    serie = db.get(SerieRecorrente, serie_id)
    if serie is None:
        raise NaoEncontrado("Série recorrente não encontrada.")
    _verifica_unidade_autorizada(db, usuario, serie.unidade_id)

    agora = agora_utc()
    futuro = db.scalars(
        select(Consulta)
        .where(
            Consulta.serie_id == serie_id,
            Consulta.status.in_(("marcada", "confirmada")),
            Consulta.inicio > agora,
        )
        .order_by(Consulta.inicio)
    ).all()

    paciente = db.get(Usuario, serie.paciente_id)
    for c in futuro:
        alvo = obter_para_transicao(db, c.id)
        mudar_status(db, alvo, "cancelada_clinica", usuario)
        _estornar_pagamento(db, alvo, "cancelamento_serie")
        salas.liberar(db, consulta=alvo, usuario=usuario, motivo="cancelamento_serie")
        notificar_consulta_cancelada_clinica(db, paciente, alvo)
        registrar_auditoria(
            db,
            acao="ocorrencia.cancelar",
            entidade="consulta",
            entidade_id=alvo.id,
            unidade_id=alvo.unidade_id,
            usuario=usuario,
            detalhes={
                "consulta_id": alvo.id,
                "serie_id": serie_id,
                "novo_status": alvo.status,
                "motivo": "cancelamento_serie",
            },
        )

    registrar_auditoria(
        db,
        acao="serie.cancelar",
        entidade="serie_recorrente",
        entidade_id=serie.id,
        unidade_id=serie.unidade_id,
        usuario=usuario,
        detalhes={"serie_id": serie.id, "ocorrencias_canceladas": len(futuro)},
    )
    _commit(db)
    db.refresh(serie)
    return serie


def encerrar_serie(db: Session, usuario: Usuario, serie_id: int) -> SerieRecorrente:
    """Encerra a série (ativa = false). Não altera consultas existentes."""
    serie = db.get(SerieRecorrente, serie_id)
    if serie is None:
        raise NaoEncontrado("Série recorrente não encontrada.")
    _verifica_unidade_autorizada(db, usuario, serie.unidade_id)
    if not serie.ativa:
        raise RegraViolada("Esta série já está encerrada.")
    serie.ativa = False
    db.flush()
    registrar_auditoria(
        db,
        acao="serie.encerrar",
        entidade="serie_recorrente",
        entidade_id=serie.id,
        unidade_id=serie.unidade_id,
        usuario=usuario,
        detalhes={"serie_id": serie.id},
    )
    _commit(db)
    db.refresh(serie)
    return serie


# ---------- CRUD de ocorrências individuais ----------

def _obter_ocorrencia_serie(db: Session, consulta_id: int) -> Consulta:
    consulta = db.get(Consulta, consulta_id)
    if consulta is None:
        raise NaoEncontrado("Ocorrência não encontrada.")
    if consulta.serie_id is None:
        raise RegraViolada("Esta consulta não pertence a uma série recorrente.")
    return consulta


def editar_ocorrencia(db: Session, usuario: Usuario, consulta_id: int, dados) -> Consulta:
    """Edita uma única ocorrência (não afeta a série nem outras ocorrências)."""
    consulta = _obter_ocorrencia_serie(db, consulta_id)
    serie = db.get(SerieRecorrente, consulta.serie_id)
    _verifica_unidade_autorizada(db, usuario, serie.unidade_id)

    # Não permitir alterar consulta realizada/em andamento/cancelada/falta
    if consulta.status not in ("marcada", "confirmada"):
        raise RegraViolada(
            f"Não é possível editar uma consulta com status '{consulta.status}'."
        )

    alvo = obter_para_transicao(db, consulta_id)
    inicio_antigo = alvo.inicio
    novo_inicio = alvo.inicio
    novo_fim = alvo.fim
    alterado = False
    if dados.inicio is not None:
        if dados.inicio.tzinfo is None:
            raise RegraViolada("Horário sem fuso.")
        novo_inicio = dados.inicio.astimezone(timezone.utc)
        alterado = True
    if dados.fim is not None:
        novo_fim = dados.fim.astimezone(timezone.utc)
        alterado = True
    # Preservar a duração original quando apenas o início é remarcado.
    # Ambos os valores já estão em UTC (novo_inicio convertido acima,
    # alvo.inicio/alvo.fim vêm do banco), então a comparação e o cálculo
    # de duração são consistentes.
    if dados.inicio is not None and dados.fim is None:
        novo_fim = novo_inicio + (alvo.fim - alvo.inicio)
    if dados.observacao is not None:
        alvo.observacao = dados.observacao
        alterado = True

    if not alterado:
        raise RegraViolada("Nenhum campo para alterar foi informado.")

    # Validar conflitos quando o horário muda
    if dados.inicio is not None or dados.fim is not None:
        if novo_inicio >= novo_fim:
            raise RegraViolada("O horário de início deve ser anterior ao de fim.")
        data_oc = novo_inicio.astimezone(FUSO_LOCAL).date()
        motivo = _validar_conflitos_ocorrencia(
            db, serie.profissional, serie.unidade_id,
            alvo.sala_id, novo_inicio, novo_fim, data_oc, serie.unidade,
            excluir_consulta_id=consulta_id,
            excluir_horario=(alvo.inicio, alvo.fim),
        )
        if motivo:
            raise Conflito(
                f"Não foi possível remarcar a ocorrência: {motivo}.",
                ocorrencias_conflitantes=[{
                    "numero_sessao": 1,
                    "data": data_oc.isoformat(),
                    "horario": novo_inicio.astimezone(FUSO_LOCAL).strftime("%H:%M"),
                    "motivo": motivo,
                }],
                total_ocorrencias=1,
                total_conflitos=1,
            )
        alvo.inicio = novo_inicio
        alvo.fim = novo_fim

    db.flush()
    if alterado and (dados.inicio is not None or dados.fim is not None):
        notificar_consulta_remarcada(
            db, serie.paciente, SimpleNamespace(inicio=inicio_antigo), alvo
        )
    registrar_auditoria(
        db,
        acao="ocorrencia.editar",
        entidade="consulta",
        entidade_id=alvo.id,
        unidade_id=alvo.unidade_id,
        usuario=usuario,
        detalhes={
            "consulta_id": alvo.id,
            "serie_id": consulta.serie_id,
        },
    )
    _commit(db)
    return alvo


def cancelar_ocorrencia(db: Session, usuario: Usuario, consulta_id: int) -> Consulta:
    """Cancela uma única ocorrência de série."""
    consulta = _obter_ocorrencia_serie(db, consulta_id)
    serie = db.get(SerieRecorrente, consulta.serie_id)
    _verifica_unidade_autorizada(db, usuario, serie.unidade_id)

    alvo = obter_para_transicao(db, consulta_id)
    if alvo.status not in ("marcada", "confirmada"):
        raise RegraViolada(f"Não é possível cancelar uma consulta com status '{alvo.status}'.")

    paciente = db.get(Usuario, alvo.paciente_id)
    mudar_status(db, alvo, "cancelada_clinica", usuario)
    _estornar_pagamento(db, alvo, "cancelamento_ocorrencia")
    salas.liberar(db, consulta=alvo, usuario=usuario, motivo="cancelamento_ocorrencia")
    notificar_consulta_cancelada_clinica(db, paciente, alvo)
    db.flush()
    registrar_auditoria(
        db,
        acao="ocorrencia.cancelar",
        entidade="consulta",
        entidade_id=alvo.id,
        unidade_id=alvo.unidade_id,
        usuario=usuario,
        detalhes={
            "consulta_id": alvo.id,
            "serie_id": consulta.serie_id,
            "novo_status": alvo.status,
        },
    )
    _commit(db)
    return alvo


# ---------- desta e próximas ----------

def editar_proximas(db: Session, usuario: Usuario, serie_id: int, dados) -> dict:
    """Edita a partir de uma ocorrência específica até o fim da série."""
    serie = db.get(SerieRecorrente, serie_id)
    if serie is None:
        raise NaoEncontrado("Série recorrente não encontrada.")
    _verifica_unidade_autorizada(db, usuario, serie.unidade_id)

    agora = agora_utc()
    query = select(Consulta).where(
        Consulta.serie_id == serie_id,
        Consulta.status.in_(("marcada", "confirmada")),
        Consulta.inicio > agora,
    )
    if dados.partir_de_ocorrencia_id is not None:
        consulta_partida = db.get(Consulta, dados.partir_de_ocorrencia_id)
        if consulta_partida is None or consulta_partida.serie_id != serie_id:
            raise NaoEncontrado("Ocorrência inicial não encontrada nesta série.")
        query = query.where(Consulta.inicio >= consulta_partida.inicio)

    futuro = db.scalars(query.order_by(Consulta.inicio)).all()
    if not futuro:
        raise RegraViolada("Não há ocorrências futuras ativas para editar.")

    duracao = dados.duracao_min if dados.duracao_min is not None else serie.duracao_min

    # Validar conflitos para todas
    for c in futuro:
        h = dados.horario if dados.horario is not None else c.inicio.astimezone(FUSO_LOCAL).time()
        data_oc = c.inicio.astimezone(FUSO_LOCAL).date()
        novo_inicio_local = datetime.combine(data_oc, h, FUSO_LOCAL)
        novo_inicio = novo_inicio_local.astimezone(timezone.utc)
        novo_fim = novo_inicio + timedelta(minutes=duracao)

        motivo = _validar_conflitos_ocorrencia(
            db, serie.profissional, serie.unidade_id,
            dados.sala_id if dados.sala_id is not None else serie.sala_id,
            novo_inicio, novo_fim, data_oc, serie.unidade,
        )
        if motivo:
            raise Conflito(
                f"Conflito na ocorrência de {data_oc.strftime('%d/%m/%Y')}: {motivo}.",
                ocorrencias_conflitantes=[{
                    "numero_sessao": idx + 1,
                    "data": data_oc.isoformat(),
                    "horario": h.strftime("%H:%M"),
                    "motivo": motivo,
                }],
                total_ocorrencias=len(futuro),
                total_conflitos=1,
            )

    paciente = db.get(Usuario, serie.paciente_id)
    atualizadas = 0
    for c in futuro:
        inicio_antigo = c.inicio
        h = dados.horario if dados.horario is not None else c.inicio.astimezone(FUSO_LOCAL).time()
        d = dados.duracao_min if dados.duracao_min is not None else serie.duracao_min
        data_oc = c.inicio.astimezone(FUSO_LOCAL).date()
        novo_inicio_local = datetime.combine(data_oc, h, FUSO_LOCAL)
        c.inicio = novo_inicio_local.astimezone(timezone.utc)
        c.fim = c.inicio + timedelta(minutes=d)
        if dados.sala_id is not None:
            c.sala_id = dados.sala_id
        if dados.tipo_consulta_id is not None:
            c.tipo_consulta_id = dados.tipo_consulta_id
        db.flush()
        notificar_consulta_remarcada(
            db, paciente, SimpleNamespace(inicio=inicio_antigo), c
        )
        atualizadas += 1

    registrar_auditoria(
        db,
        acao="serie.editar",
        entidade="serie_recorrente",
        entidade_id=serie.id,
        unidade_id=serie.unidade_id,
        usuario=usuario,
        detalhes={
            "serie_id": serie.id,
            "modo": "proximas",
            "ocorrencias_atualizadas": atualizadas,
        },
    )
    _commit(db)
    return {"serie_id": serie.id, "ocorrencias_atualizadas": atualizadas}


def cancelar_proximas(db: Session, usuario: Usuario, serie_id: int, consulta_id: int | None) -> dict:
    """Cancela a ocorrência informada e todas as futuras ativas da série."""
    serie = db.get(SerieRecorrente, serie_id)
    if serie is None:
        raise NaoEncontrado("Série recorrente não encontrada.")
    _verifica_unidade_autorizada(db, usuario, serie.unidade_id)

    agora = agora_utc()
    query = select(Consulta).where(
        Consulta.serie_id == serie_id,
        Consulta.status.in_(("marcada", "confirmada")),
        Consulta.inicio > agora,
    )
    if consulta_id is not None:
        consulta_partida = db.get(Consulta, consulta_id)
        if consulta_partida is None or consulta_partida.serie_id != serie_id:
            raise NaoEncontrado("Ocorrência inicial não encontrada nesta série.")
        query = query.where(Consulta.inicio >= consulta_partida.inicio)

    futuro = db.scalars(query.order_by(Consulta.inicio)).all()
    if not futuro:
        raise RegraViolada("Não há ocorrências futuras ativas para cancelar.")

    paciente = db.get(Usuario, serie.paciente_id)
    canceladas = 0
    for c in futuro:
        alvo = obter_para_transicao(db, c.id)
        mudar_status(db, alvo, "cancelada_clinica", usuario)
        _estornar_pagamento(db, alvo, "cancelamento_proximas")
        salas.liberar(db, consulta=alvo, usuario=usuario, motivo="cancelamento_proximas")
        notificar_consulta_cancelada_clinica(db, paciente, alvo)
        registrar_auditoria(
            db,
            acao="ocorrencia.cancelar",
            entidade="consulta",
            entidade_id=alvo.id,
            unidade_id=alvo.unidade_id,
            usuario=usuario,
            detalhes={
                "consulta_id": alvo.id,
                "serie_id": serie_id,
                "novo_status": alvo.status,
                "motivo": "cancelamento_proximas",
            },
        )
        canceladas += 1

    registrar_auditoria(
        db,
        acao="serie.cancelar",
        entidade="serie_recorrente",
        entidade_id=serie.id,
        unidade_id=serie.unidade_id,
        usuario=usuario,
        detalhes={"serie_id": serie.id, "modo": "proximas", "ocorrencias_canceladas": canceladas},
    )
    _commit(db)
    return {"serie_id": serie.id, "ocorrencias_canceladas": canceladas}
