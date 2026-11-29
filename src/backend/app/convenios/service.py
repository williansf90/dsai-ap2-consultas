"""Convênios, carteirinhas, pagamentos e caixa do dia (SPEC/2026-11-28-convenios-e-pagamento-mvp.md)."""
import re
from datetime import date, datetime, time, timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.agendamento.models import Consulta
from app.atendimento.service import unidades_permitidas
from app.auditoria.service import registrar as registrar_auditoria
from app.auth.models import Usuario
from app.clinicas.models import Profissional, Unidade
from app.clinicas.service import obter
from app.convenios.models import (
    Carteirinha,
    Convenio,
    Pagamento,
    PlanoConvenio,
    convenio_unidade,
    profissional_convenio,
)
from app.convenios.schemas import CarteirinhaEdicao, CarteirinhaIn, ConvenioEdicao, ConvenioIn, PlanoEdicao, PlanoIn
from app.core.erros import Conflito, NaoEncontrado, Proibido, RegraViolada
from app.core.tempo import FUSO_LOCAL, agora_utc
from app.core.texto import normalizar
from app.repasses.service import gerar_repasse_se_pago

ANS_RE = re.compile(r"^\d{6}$")
FORMAS_PAGAMENTO = ("cartao", "pix", "dinheiro")


# ---------- convênios ----------

def _validar_nome_e_ans(db: Session, nome: str, codigo_ans: str, exceto_id: int | None = None) -> tuple[str, str]:
    nome = nome.strip()
    if not nome:
        raise RegraViolada("Informe o nome do convênio.")
    codigo = codigo_ans.strip()
    if not ANS_RE.fullmatch(codigo):
        raise RegraViolada("O código ANS deve ter exatamente 6 dígitos.")
    consulta = select(Convenio.id).where(Convenio.nome_busca == normalizar(nome))
    if exceto_id is not None:
        consulta = consulta.where(Convenio.id != exceto_id)
    if db.scalar(consulta):
        raise Conflito("Já existe um convênio com este nome.")
    consulta = select(Convenio.id).where(Convenio.codigo_ans == codigo)
    if exceto_id is not None:
        consulta = consulta.where(Convenio.id != exceto_id)
    if db.scalar(consulta):
        raise Conflito("Já existe um convênio com este código ANS.")
    return nome, codigo


def criar_convenio(db: Session, dados: ConvenioIn, usuario: Usuario) -> Convenio:
    nome, codigo = _validar_nome_e_ans(db, dados.nome, dados.codigo_ans)
    convenio = Convenio(nome=nome, nome_busca=normalizar(nome), codigo_ans=codigo)
    db.add(convenio)
    db.flush()
    registrar_auditoria(
        db, acao="convenio.criar", entidade="convenio", entidade_id=convenio.id,
        usuario=usuario, detalhes={"nome": nome, "codigo_ans": codigo},
    )
    db.commit()
    return convenio


def editar_convenio(db: Session, convenio_id: int, dados: ConvenioEdicao, usuario: Usuario) -> Convenio:
    convenio = obter(db, Convenio, convenio_id, "Convênio")
    valores = dados.model_dump(exclude_unset=True)
    ativo_antes = convenio.ativo
    if "nome" in valores or "codigo_ans" in valores:
        nome, codigo = _validar_nome_e_ans(
            db, valores.get("nome", convenio.nome), valores.get("codigo_ans", convenio.codigo_ans),
            exceto_id=convenio_id,
        )
        convenio.nome, convenio.nome_busca, convenio.codigo_ans = nome, normalizar(nome), codigo
    if "ativo" in valores:
        convenio.ativo = valores["ativo"]
    if "ativo" in valores and valores["ativo"] is False and ativo_antes:
        registrar_auditoria(
            db, acao="convenio.desativar", entidade="convenio", entidade_id=convenio.id,
            usuario=usuario, detalhes={"nome": convenio.nome, "codigo_ans": convenio.codigo_ans},
        )
    else:
        detalhes = {"alterados": sorted(valores)}
        if "nome" in valores:
            detalhes["nome"] = valores["nome"]
        if "codigo_ans" in valores:
            detalhes["codigo_ans"] = valores["codigo_ans"]
        registrar_auditoria(
            db, acao="convenio.editar", entidade="convenio", entidade_id=convenio.id,
            usuario=usuario, detalhes=detalhes,
        )
    db.commit()
    return convenio


def _convenio_do_plano(db: Session, plano_id: int, convenio_id: int) -> PlanoConvenio:
    plano = obter(db, PlanoConvenio, plano_id, "Plano")
    if plano.convenio_id != convenio_id:
        raise RegraViolada("O plano não pertence a este convênio.")
    return plano


def criar_plano(db: Session, convenio_id: int, dados: PlanoIn, usuario: Usuario) -> PlanoConvenio:
    convenio = obter(db, Convenio, convenio_id, "Convênio")
    nome = dados.nome.strip()
    if not nome:
        raise RegraViolada("Informe o nome do plano.")
    if db.scalar(select(PlanoConvenio.id).where(
        PlanoConvenio.convenio_id == convenio_id, PlanoConvenio.nome_busca == normalizar(nome)
    )):
        raise Conflito("Este convênio já tem um plano com este nome.")
    plano = PlanoConvenio(convenio_id=convenio_id, nome=nome, nome_busca=normalizar(nome))
    db.add(plano)
    db.flush()
    registrar_auditoria(
        db, acao="plano.criar", entidade="plano", entidade_id=plano.id, usuario=usuario,
        detalhes={"convenio_id": convenio.id, "convenio_nome": convenio.nome, "nome": nome},
    )
    db.commit()
    return plano


def editar_plano(db: Session, plano_id: int, dados: PlanoEdicao, usuario: Usuario) -> PlanoConvenio:
    plano = obter(db, PlanoConvenio, plano_id, "Plano")
    valores = dados.model_dump(exclude_unset=True)
    if "nome" in valores:
        nome = valores["nome"].strip()
        if not nome:
            raise RegraViolada("Informe o nome do plano.")
        if db.scalar(select(PlanoConvenio.id).where(
            PlanoConvenio.convenio_id == plano.convenio_id, PlanoConvenio.nome_busca == normalizar(nome),
            PlanoConvenio.id != plano_id,
        )):
            raise Conflito("Este convênio já tem um plano com este nome.")
        plano.nome, plano.nome_busca = nome, normalizar(nome)
    if "ativo" in valores:
        plano.ativo = valores["ativo"]
    detalhes = {"alterados": sorted(valores), "convenio_id": plano.convenio_id}
    if "nome" in valores:
        detalhes["nome"] = valores["nome"]
    registrar_auditoria(
        db, acao="plano.editar", entidade="plano", entidade_id=plano.id,
        usuario=usuario, detalhes=detalhes,
    )
    db.commit()
    return plano


def associar_unidade(db: Session, convenio_id: int, unidade_id: int, usuario: Usuario) -> Convenio:
    convenio = obter(db, Convenio, convenio_id, "Convênio")
    unidade = obter(db, Unidade, unidade_id, "Unidade")
    db.execute(
        pg_insert(convenio_unidade)
        .values(convenio_id=convenio_id, unidade_id=unidade_id)
        .on_conflict_do_nothing()
    )
    registrar_auditoria(
        db, acao="convenio.associar_unidade", entidade="convenio", entidade_id=convenio.id,
        unidade_id=unidade_id, usuario=usuario,
        detalhes={"convenio_id": convenio.id, "convenio_nome": convenio.nome,
                  "unidade_id": unidade.id, "unidade_nome": unidade.nome},
    )
    db.commit()
    db.expire(convenio)  # expire_on_commit=False: recarrega as coleções no acesso
    return convenio


def desassociar_unidade(db: Session, convenio_id: int, unidade_id: int, usuario: Usuario) -> None:
    convenio = obter(db, Convenio, convenio_id, "Convênio")
    unidade = obter(db, Unidade, unidade_id, "Unidade")
    db.execute(delete(convenio_unidade).where(
        convenio_unidade.c.convenio_id == convenio_id, convenio_unidade.c.unidade_id == unidade_id
    ))
    registrar_auditoria(
        db, acao="convenio.desassociar_unidade", entidade="convenio", entidade_id=convenio.id,
        unidade_id=unidade_id, usuario=usuario,
        detalhes={"convenio_id": convenio.id, "convenio_nome": convenio.nome,
                  "unidade_id": unidade.id, "unidade_nome": unidade.nome},
    )
    db.commit()


def associar_profissional(db: Session, convenio_id: int, profissional_id: int, usuario: Usuario) -> Convenio:
    convenio = obter(db, Convenio, convenio_id, "Convênio")
    profissional = obter(db, Profissional, profissional_id, "Profissional")
    db.execute(
        pg_insert(profissional_convenio)
        .values(profissional_id=profissional_id, convenio_id=convenio_id)
        .on_conflict_do_nothing()
    )
    registrar_auditoria(
        db, acao="convenio.associar_profissional", entidade="convenio", entidade_id=convenio.id,
        usuario=usuario,
        detalhes={"convenio_id": convenio.id, "convenio_nome": convenio.nome,
                  "profissional_id": profissional.id, "profissional_nome": profissional.nome},
    )
    db.commit()
    db.expire(convenio)  # expire_on_commit=False: recarrega as coleções no acesso
    return convenio


def desassociar_profissional(db: Session, convenio_id: int, profissional_id: int, usuario: Usuario) -> None:
    convenio = obter(db, Convenio, convenio_id, "Convênio")
    profissional = obter(db, Profissional, profissional_id, "Profissional")
    db.execute(delete(profissional_convenio).where(
        profissional_convenio.c.profissional_id == profissional_id,
        profissional_convenio.c.convenio_id == convenio_id,
    ))
    registrar_auditoria(
        db, acao="convenio.desassociar_profissional", entidade="convenio", entidade_id=convenio.id,
        usuario=usuario,
        detalhes={"convenio_id": convenio.id, "convenio_nome": convenio.nome,
                  "profissional_id": profissional.id, "profissional_nome": profissional.nome},
    )
    db.commit()


# ---------- carteirinhas ----------

def _numero_livre(db: Session, paciente_id: int, numero: str, exceto_id: int | None = None) -> None:
    consulta = select(Carteirinha.id).where(Carteirinha.paciente_id == paciente_id, Carteirinha.numero == numero)
    if exceto_id is not None:
        consulta = consulta.where(Carteirinha.id != exceto_id)
    if db.scalar(consulta):
        raise Conflito("Você já tem uma carteirinha com este número.")


def carteirinhas_de(db: Session, paciente_id: int, somente_ativas: bool = False) -> list[Carteirinha]:
    consulta = select(Carteirinha).where(Carteirinha.paciente_id == paciente_id)
    if somente_ativas:
        consulta = consulta.where(Carteirinha.ativa.is_(True))
    return list(db.scalars(consulta.order_by(Carteirinha.id.desc())))


def criar_carteirinha(db: Session, paciente: Usuario, dados: CarteirinhaIn) -> Carteirinha:
    convenio = obter(db, Convenio, dados.convenio_id, "Convênio")
    _convenio_do_plano(db, dados.plano_id, dados.convenio_id)
    numero = dados.numero.strip()
    if not numero:
        raise RegraViolada("Informe o número da carteirinha.")
    _numero_livre(db, paciente.id, numero)
    carteirinha = Carteirinha(
        paciente_id=paciente.id, convenio_id=convenio.id, plano_id=dados.plano_id,
        numero=numero, validade=dados.validade,
    )
    db.add(carteirinha)
    db.commit()
    return carteirinha


def editar_carteirinha(db: Session, paciente: Usuario, carteirinha_id: int, dados: CarteirinhaEdicao) -> Carteirinha:
    carteirinha = db.get(Carteirinha, carteirinha_id)
    if carteirinha is None or carteirinha.paciente_id != paciente.id:
        raise NaoEncontrado("Carteirinha não encontrada.")
    valores = dados.model_dump(exclude_unset=True)
    if "numero" in valores:
        numero = valores["numero"].strip()
        if not numero:
            raise RegraViolada("Informe o número da carteirinha.")
        _numero_livre(db, paciente.id, numero, exceto_id=carteirinha.id)
        carteirinha.numero = numero
    for campo in ("validade", "ativa"):
        if campo in valores:
            setattr(carteirinha, campo, valores[campo])
    db.commit()
    return carteirinha


def carteirinhas_de_paciente(db: Session, paciente_id: int) -> list[Carteirinha]:
    usuario = db.get(Usuario, paciente_id)
    if usuario is None or usuario.perfil != "paciente":
        raise NaoEncontrado("Paciente não encontrado.")
    return carteirinhas_de(db, paciente_id, somente_ativas=True)


# ---------- pagamentos e caixa do dia ----------

def _validar_acesso_unidade(db: Session, usuario: Usuario, unidade_id: int) -> None:
    if unidade_id not in {u.id for u in unidades_permitidas(db, usuario)}:
        raise Proibido("Você não tem acesso a esta unidade.")


def caixa_do_dia(db: Session, usuario: Usuario, unidade_id: int, data: date) -> dict:
    _validar_acesso_unidade(db, usuario, unidade_id)
    inicio = datetime.combine(data, time.min, FUSO_LOCAL)
    fim = inicio + timedelta(days=1)
    pagos = list(db.scalars(
        select(Pagamento).join(Consulta, Pagamento.consulta_id == Consulta.id).where(
            Pagamento.status == "pago", Pagamento.pago_em >= inicio, Pagamento.pago_em < fim,
            Consulta.unidade_id == unidade_id,
        )
    ))
    totais = {forma: 0 for forma in FORMAS_PAGAMENTO}
    for pagamento in pagos:
        totais[pagamento.forma] += pagamento.valor_centavos
    pendentes = list(db.scalars(
        select(Pagamento).join(Consulta, Pagamento.consulta_id == Consulta.id).where(
            Pagamento.status == "pendente", Consulta.unidade_id == unidade_id,
            Consulta.inicio >= inicio, Consulta.inicio < fim,
        ).order_by(Consulta.inicio)
    ))
    return {
        "totais": totais,
        "pendentes": [
            {
                "pagamento_id": p.id, "consulta_id": p.consulta_id, "forma": p.forma,
                "valor_centavos": p.valor_centavos, "codigo_pix": p.codigo_pix,
                "paciente": p.consulta.paciente.nome, "inicio": p.consulta.inicio,
            }
            for p in pendentes
        ],
    }


def confirmar_pagamento(db: Session, usuario: Usuario, pagamento_id: int) -> Pagamento:
    pagamento = db.get(Pagamento, pagamento_id)
    if pagamento is None:
        raise NaoEncontrado("Pagamento não encontrado.")
    _validar_acesso_unidade(db, usuario, pagamento.consulta.unidade_id)
    if pagamento.status != "pendente":
        raise RegraViolada("Apenas pagamentos pendentes podem ser confirmados.")
    pagamento.status = "pago"
    pagamento.pago_em = agora_utc()
    gerar_repasse_se_pago(db, pagamento.consulta)  # consulta já realizada: repasse agora
    registrar_auditoria(
        db, acao="pagamento.confirmar", entidade="pagamento", entidade_id=pagamento.id,
        unidade_id=pagamento.consulta.unidade_id, usuario=usuario,
        detalhes={"consulta_id": pagamento.consulta_id, "forma": pagamento.forma,
                  "valor_centavos": pagamento.valor_centavos},
    )
    db.commit()
    return pagamento
