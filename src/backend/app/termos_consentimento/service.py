"""Regras de negócio do módulo termos_consentimento.

SPEC/2026-11-29-termos-consentimento-aceite.md — versionamento imutável, token como
credencial de posse, expiração preguiçosa com UPDATE condicional, isolamento por unidade,
vínculo paciente↔unidade via Consulta, auditoria transacional (8 eventos) e PDF via reportlab.
"""
import secrets
from datetime import datetime, timedelta, timezone
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from sqlalchemy import select, func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agendamento.models import Consulta
from app.atendimento.models import recepcao_unidade
from app.auditoria.service import registrar as registrar_auditoria
from app.auth.models import Usuario
from app.clinicas.models import Profissional, Unidade, profissional_unidade
from app.core.erros import Conflito, NaoEncontrado, Proibido, RegraViolada
from app.core.paginacao import paginar
from app.core.seguranca import hash_token
from app.core.tempo import agora_utc, para_local
from app.termos_consentimento.models import (
    SolicitacaoAceite,
    TermoConsentimento,
    VersaoTermoConsentimento,
)

POR_PAGINA_TERMOS = 10
MAX_POR_PAGINA = 50
MAX_DIAS_EXPIRACAO = 30
TOKEN_LEN = 32


# ---------- helpers ----------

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
    return []  # paciente não gerencia termos


def _verifica_unidade_autorizada(db: Session, usuario: Usuario, unidade_id: int) -> None:
    """Raise Proibido se a unidade não estiver entre as autorizadas do usuário."""
    autorizadas = _unidades_autorizadas(db, usuario)
    if autorizadas is None:
        return  # admin: todas
    if unidade_id not in autorizadas:
        raise Proibido("Você não tem acesso a esta unidade.")


def _proximo_numero_versao(atual: str | None) -> str:
    """Incrementa a versão (1.0 -> 1.1)."""
    if not atual:
        return "1.0"
    partes = atual.rsplit(".", 1)
    if len(partes) == 2 and partes[1].isdigit():
        return f"{partes[0]}.{int(partes[1]) + 1}"
    return f"{atual}.1"


def _expirar_solicitacao(
    db: Session, solicitacao_id: int, agora: datetime
) -> bool:
    """Transição pendente → expirado de forma atômica. Retorna True se efetivamente expirou."""
    resultado = db.execute(
        update(SolicitacaoAceite)
        .where(SolicitacaoAceite.id == solicitacao_id)
        .where(SolicitacaoAceite.status == "pendente")
        .where(SolicitacaoAceite.data_expiracao < agora)
        .values(status="expirado")
        .returning(SolicitacaoAceite.id, SolicitacaoAceite.unidade_id)
    )
    linha = resultado.fetchone()
    if linha is None:
        return False
    _auditar_expiracao(db, linha[0], linha[1])
    return True


def _expirar_pendentes_paciente(
    db: Session, paciente_id: int, agora: datetime
) -> None:
    """Expira preguiçosamente todas as solicitações pendentes de um paciente."""
    resultado = db.execute(
        update(SolicitacaoAceite)
        .where(SolicitacaoAceite.paciente_id == paciente_id)
        .where(SolicitacaoAceite.status == "pendente")
        .where(SolicitacaoAceite.data_expiracao < agora)
        .values(status="expirado")
        .returning(SolicitacaoAceite.id, SolicitacaoAceite.unidade_id)
    )
    for linha in resultado:
        _auditar_expiracao(db, linha[0], linha[1])


def _auditar_expiracao(db: Session, solicitacao_id: int, unidade_id: int | None) -> None:
    """Registra termo.expirar uma única vez (apenas quando a transição ocorre)."""
    registrar_auditoria(
        db,
        acao="termo.expirar",
        entidade="solicitacao_aceite",
        entidade_id=solicitacao_id,
        unidade_id=unidade_id,
        usuario=None,  # sistema
        detalhes={"solicitacao_id": solicitacao_id, "status": "expirado"},
    )


# ---------- CRUD de modelos ----------

def criar_termo(
    db: Session, usuario: Usuario, dados
) -> TermoConsentimento:
    """Cadastra modelo + primeira versão. Audita termo.criar."""
    _verifica_unidade_autorizada(db, usuario, dados.unidade_id)
    dados.categoria = dados.categoria.strip()
    dados.titulo = dados.titulo.strip()
    dados.conteudo = dados.conteudo.strip()
    if not dados.categoria or not dados.titulo or not dados.conteudo:
        raise RegraViolada("Categoria, título e conteúdo são obrigatórios.")

    termo = TermoConsentimento(
        unidade_id=dados.unidade_id,
        ativo=dados.ativo,
        criado_por_id=usuario.id,
    )
    db.add(termo)
    db.flush()

    versao = VersaoTermoConsentimento(
        termo_id=termo.id,
        numero_versao=dados.numero_versao.strip(),
        titulo=dados.titulo,
        categoria=dados.categoria,
        conteudo=dados.conteudo,
        criado_por_id=usuario.id,
    )
    db.add(versao)
    db.flush()

    termo.versao_atual_id = versao.id
    db.flush()

    registrar_auditoria(
        db,
        acao="termo.criar",
        entidade="termo_consentimento",
        entidade_id=termo.id,
        unidade_id=termo.unidade_id,
        usuario=usuario,
        detalhes={
            "termo_id": termo.id,
            "versao_termo_id": versao.id,
            "numero_versao": versao.numero_versao,
            "categoria": versao.categoria,
            "status": "ativo" if termo.ativo else "inativo",
        },
    )
    db.commit()
    db.refresh(termo)
    return termo


def listar_termos(
    db: Session,
    usuario: Usuario,
    *,
    categoria: str | None = None,
    ativo: bool | None = None,
    unidade_id: int | None = None,
    pagina: int = 1,
    por_pagina: int = POR_PAGINA_TERMOS,
) -> dict:
    """Lista modelos com isolamento por unidade. Sem auditoria (leitura de catálogo)."""
    autorizadas = _unidades_autorizadas(db, usuario)
    if autorizadas is not None and unidade_id is not None and unidade_id not in autorizadas:
        raise Proibido("Você não tem acesso a esta unidade.")

    consulta = select(TermoConsentimento)
    if autorizadas is not None:
        consulta = consulta.where(TermoConsentimento.unidade_id.in_(autorizadas))
    if unidade_id is not None:
        consulta = consulta.where(TermoConsentimento.unidade_id == unidade_id)
    if categoria is not None:
        consulta = consulta.join(
            VersaoTermoConsentimento,
            VersaoTermoConsentimento.id == TermoConsentimento.versao_atual_id,
        ).where(VersaoTermoConsentimento.categoria == categoria)
    if ativo is not None:
        consulta = consulta.where(TermoConsentimento.ativo == ativo)
    consulta = consulta.order_by(TermoConsentimento.criado_em.desc(), TermoConsentimento.id.desc())

    total = db.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    por_pagina = max(1, min(por_pagina, MAX_POR_PAGINA))
    pagina = max(pagina, 1)
    itens = db.scalars(
        consulta.limit(por_pagina).offset((pagina - 1) * por_pagina)
    ).unique().all()

    resultado = {
        "itens": itens,
        "total": total,
        "pagina": pagina,
        "paginas": max((total + por_pagina - 1) // por_pagina, 1),
    }
    resultado["itens"] = [_mapear_termo_listagem(db, t) for t in resultado["itens"]]
    return resultado


def _mapear_termo_listagem(db: Session, termo: TermoConsentimento) -> dict:
    versao = termo.versao_atual
    unidade_nome = termo.unidade.nome if termo.unidade else None
    return {
        "id": termo.id,
        "numero_versao": versao.numero_versao if versao else "",
        "titulo": versao.titulo if versao else "",
        "categoria": versao.categoria if versao else "",
        "ativo": termo.ativo,
        "unidade_id": termo.unidade_id,
        "unidade_nome": unidade_nome,
        "criado_em": termo.criado_em,
    }


def obter_termo(db: Session, usuario: Usuario, termo_id: int) -> dict:
    """Detalhe do modelo com versão atual. Isolamento por unidade."""
    termo = db.get(TermoConsentimento, termo_id)
    if termo is None:
        raise NaoEncontrado("Termo de consentimento não encontrado.")
    _verifica_unidade_autorizada(db, usuario, termo.unidade_id)
    db.refresh(termo, attribute_names=["unidade"])
    versao = termo.versao_atual
    if versao is None:
        raise NaoEncontrado("Versão atual do termo não encontrada.")
    return {
        "id": termo.id,
        "versao_atual_id": termo.versao_atual_id,
        "ativo": termo.ativo,
        "unidade_id": termo.unidade_id,
        "unidade_nome": termo.unidade.nome if termo.unidade else None,
        "criado_por_id": termo.criado_por_id,
        "criado_em": termo.criado_em,
        "atualizado_em": termo.atualizado_em,
        "versao_atual": {
            "id": versao.id,
            "termo_id": versao.termo_id,
            "numero_versao": versao.numero_versao,
            "titulo": versao.titulo,
            "categoria": versao.categoria,
            "conteudo": versao.conteudo,
            "criado_por_id": versao.criado_por_id,
            "criado_em": versao.criado_em,
        },
    }


def editar_termo(
    db: Session, usuario: Usuario, termo_id: int, dados
) -> dict:
    """Cria nova versão imutável e atualiza versao_atual_id. Audita termo.editar."""
    termo = db.get(TermoConsentimento, termo_id)
    if termo is None:
        raise NaoEncontrado("Termo de consentimento não encontrado.")
    _verifica_unidade_autorizada(db, usuario, termo.unidade_id)

    versao_atual = termo.versao_atual
    if versao_atual is None:
        raise NaoEncontrado("Versão atual do termo não encontrada.")

    numero = (dados.numero_versao or versao_atual.numero_versao).strip()
    titulo = (dados.titulo or versao_atual.titulo).strip()
    categoria = (dados.categoria or versao_atual.categoria).strip()
    conteudo = (dados.conteudo or versao_atual.conteudo).strip()
    if not numero or not titulo or not categoria or not conteudo:
        raise RegraViolada("Categoria, título e conteúdo são obrigatórios.")

    nova_versao = VersaoTermoConsentimento(
        termo_id=termo.id,
        numero_versao=numero,
        titulo=titulo,
        categoria=categoria,
        conteudo=conteudo,
        criado_por_id=usuario.id,
    )
    db.add(nova_versao)
    db.flush()

    termo.versao_atual_id = nova_versao.id
    if dados.ativo is not None:
        termo.ativo = dados.ativo
    db.flush()

    registrar_auditoria(
        db,
        acao="termo.editar",
        entidade="termo_consentimento",
        entidade_id=termo.id,
        unidade_id=termo.unidade_id,
        usuario=usuario,
        detalhes={
            "termo_id": termo.id,
            "versao_termo_id": nova_versao.id,
            "numero_versao": nova_versao.numero_versao,
            "categoria": nova_versao.categoria,
            "status": "ativo" if termo.ativo else "inativo",
        },
    )
    db.commit()
    db.refresh(termo)
    return {
        "id": termo.id,
        "versao_atual_id": termo.versao_atual_id,
        "ativo": termo.ativo,
        "unidade_id": termo.unidade_id,
        "criado_por_id": termo.criado_por_id,
        "criado_em": termo.criado_em,
        "atualizado_em": termo.atualizado_em,
        "versao_atual": {
            "id": nova_versao.id,
            "termo_id": nova_versao.termo_id,
            "numero_versao": nova_versao.numero_versao,
            "titulo": nova_versao.titulo,
            "categoria": nova_versao.categoria,
            "conteudo": nova_versao.conteudo,
            "criado_por_id": nova_versao.criado_por_id,
            "criado_em": nova_versao.criado_em,
        },
    }


def ativar_termo(db: Session, usuario: Usuario, termo_id: int) -> dict:
    """Ativa o modelo. Audita termo.ativar."""
    return _alterar_ativo(db, usuario, termo_id, True, "termo.ativar")


def desativar_termo(db: Session, usuario: Usuario, termo_id: int) -> dict:
    """Desativa o modelo. Audita termo.desativar."""
    return _alterar_ativo(db, usuario, termo_id, False, "termo.desativar")


def _alterar_ativo(
    db: Session, usuario: Usuario, termo_id: int, ativo: bool, acao: str
) -> dict:
    termo = db.get(TermoConsentimento, termo_id)
    if termo is None:
        raise NaoEncontrado("Termo de consentimento não encontrado.")
    _verifica_unidade_autorizada(db, usuario, termo.unidade_id)
    termo.ativo = ativo
    db.flush()
    registrar_auditoria(
        db,
        acao=acao,
        entidade="termo_consentimento",
        entidade_id=termo.id,
        unidade_id=termo.unidade_id,
        usuario=usuario,
        detalhes={
            "termo_id": termo.id,
            "versao_atual_id": termo.versao_atual_id,
            "ativo": ativo,
        },
    )
    db.commit()
    db.refresh(termo)
    return {
        "id": termo.id,
        "versao_atual_id": termo.versao_atual_id,
        "ativo": termo.ativo,
        "unidade_id": termo.unidade_id,
        "criado_por_id": termo.criado_por_id,
        "criado_em": termo.criado_em,
        "atualizado_em": termo.atualizado_em,
    }


# ---------- disponibilização ----------

def disponibilizar(
    db: Session, usuario: Usuario, dados, ip: str | None, user_agent: str | None,
) -> tuple[SolicitacaoAceite, str]:
    """Disponibiliza termo a paciente: gera token, validações, cria solicitação pendente.
    Audita termo.disponibilizar. Devolve (solicitação, token_em_texto_claro).
    """
    termo = db.get(TermoConsentimento, dados.termo_id)
    if termo is None:
        raise NaoEncontrado("Termo de consentimento não encontrado.")
    if not termo.ativo:
        raise RegraViolada("Somente termos ativos podem ser disponibilizados.")
    _verifica_unidade_autorizada(db, usuario, termo.unidade_id)

    paciente = db.get(Usuario, dados.paciente_id)
    if paciente is None or paciente.perfil != "paciente":
        raise NaoEncontrado("Paciente não encontrado.")

    # vínculo paciente↔unidade via Consulta
    tem_consulta = db.scalar(
        select(Consulta.id)
        .where(Consulta.paciente_id == paciente.id)
        .where(Consulta.unidade_id == termo.unidade_id)
        .limit(1)
    )
    if tem_consulta is None:
        raise RegraViolada(
            "O paciente não possui consulta nesta unidade e não pode receber o termo."
        )

    # não pode existir pendente para o mesmo paciente e versão
    versao_atual_id = termo.versao_atual_id
    if versao_atual_id is None:
        raise RegraViolada("O termo não possui versão atual.")

    # expira preguiçamente solicitações pendentes vencidas para este paciente e versão,
    # liberando a criação de um novo link sem exigir que o paciente acesse o antigo
    agora = agora_utc()
    resultado = db.execute(
        update(SolicitacaoAceite)
        .where(SolicitacaoAceite.paciente_id == paciente.id)
        .where(SolicitacaoAceite.versao_termo_id == versao_atual_id)
        .where(SolicitacaoAceite.status == "pendente")
        .where(SolicitacaoAceite.data_expiracao < agora)
        .values(status="expirado")
        .returning(SolicitacaoAceite.id, SolicitacaoAceite.unidade_id)
    )
    for linha in resultado:
        _auditar_expiracao(db, linha[0], linha[1])

    pendente = db.scalar(
        select(SolicitacaoAceite.id).where(
            SolicitacaoAceite.paciente_id == paciente.id,
            SolicitacaoAceite.versao_termo_id == versao_atual_id,
            SolicitacaoAceite.status == "pendente",
        )
    )
    if pendente is not None:
        raise Conflito(
            "Já existe solicitação pendente para este paciente e versão do termo."
        )

    expiracao = dados.data_expiracao
    if expiracao.tzinfo is None:
        expiracao = expiracao.replace(tzinfo=timezone.utc)
    if expiracao <= agora:
        raise RegraViolada("A data de expiração deve ser futura.")
    limite = agora + timedelta(days=MAX_DIAS_EXPIRACAO)
    if expiracao > limite:
        raise RegraViolada(
            f"A data de expiração não pode exceder {MAX_DIAS_EXPIRACAO} dias a partir de agora."
        )

    token = secrets.token_urlsafe(TOKEN_LEN)
    token_hash = hash_token(token)

    solicitacao = SolicitacaoAceite(
        paciente_id=paciente.id,
        versao_termo_id=versao_atual_id,
        status="pendente",
        token_hash=token_hash,
        data_expiracao=expiracao,
        unidade_id=termo.unidade_id,
    )
    db.add(solicitacao)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise Conflito(
            "Já existe solicitação pendente para este paciente e versão do termo."
        )

    registrar_auditoria(
        db,
        acao="termo.disponibilizar",
        entidade="solicitacao_aceite",
        entidade_id=solicitacao.id,
        unidade_id=solicitacao.unidade_id,
        usuario=usuario,
        detalhes={
            "paciente_id": paciente.id,
            "termo_id": termo.id,
            "versao_termo_id": versao_atual_id,
            "solicitacao_id": solicitacao.id,
            "status": "pendente",
            "categoria": termo.versao_atual.categoria if termo.versao_atual else "",
        },
    )
    db.commit()
    db.refresh(solicitacao)
    return solicitacao, token


# ---------- leitura pública via token ----------

def _buscar_por_token(db: Session, token: str) -> SolicitacaoAceite | None:
    token_hash = hash_token(token)
    return db.scalar(select(SolicitacaoAceite).where(SolicitacaoAceite.token_hash == token_hash))


def ler_termo_publico(db: Session, token: str) -> dict | None:
    """Leitura pública do conteúdo da versão preservada via token.
    Verifica expiração preguiçosa. Retorna None se não encontrado ou expirado.
    O conteúdo permanece acessível mesmo após aceite/recusa, até a expiração.
    """
    solicitacao = _buscar_por_token(db, token)
    if solicitacao is None:
        return None

    agora = agora_utc()
    if _expirar_solicitacao(db, solicitacao.id, agora):
        db.commit()
        return None  # expirou agora

    versao = solicitacao.versao_termo
    termo = versao.termo if versao else None
    if termo is None:
        return None

    return {
        "id": solicitacao.id,
        "termo_id": termo.id,
        "versao_termo_id": versao.id,
        "numero_versao": versao.numero_versao,
        "titulo": versao.titulo,
        "categoria": versao.categoria,
        "conteudo": versao.conteudo,
        "data_expiracao": solicitacao.data_expiracao,
        "status": solicitacao.status,
    }


# ---------- aceite / recusa ----------

def _aplicar_decisao(
    db: Session,
    token: str,
    novo_status: str,
    nome_declarado: str,
    ip: str | None,
    user_agent: str | None,
    usuario: Usuario | None,
) -> SolicitacaoAceite:
    """Aplica aceite/recusa com atualização atômica. Audita termo.aceitar / termo.recusar."""
    solicitacao = _buscar_por_token(db, token)
    if solicitacao is None:
        raise NaoEncontrado("Solicitação de aceite não encontrada.")

    agora = agora_utc()
    if _expirar_solicitacao(db, solicitacao.id, agora):
        db.commit()
        raise NaoEncontrado("O link expirou.")

    if solicitacao.status != "pendente":
        raise Conflito("Esta solicitação já foi respondida.")

    # quando há paciente autenticado, confere propriedade
    if usuario is not None and solicitacao.paciente_id != usuario.id:
        raise NaoEncontrado("Solicitação de aceite não encontrada.")

    nome_declarado = nome_declarado.strip()
    if not nome_declarado:
        raise RegraViolada("Informe o nome completo.")

    resultado = db.execute(
        update(SolicitacaoAceite)
        .where(SolicitacaoAceite.id == solicitacao.id)
        .where(SolicitacaoAceite.status == "pendente")
        .values(
            status=novo_status,
            data_resposta=agora,
            ip=ip,
            user_agent=user_agent,
            nome_declarado=nome_declarado,
        )
        .returning(SolicitacaoAceite.id, SolicitacaoAceite.unidade_id)
    )
    if resultado.fetchone() is None:
        raise Conflito("Esta solicitação já foi respondida.")

    acao = "termo.aceitar" if novo_status == "aceito" else "termo.recusar"
    registrar_auditoria(
        db,
        acao=acao,
        entidade="solicitacao_aceite",
        entidade_id=solicitacao.id,
        unidade_id=solicitacao.unidade_id,
        usuario=usuario,
        detalhes={
            "paciente_id": solicitacao.paciente_id,
            "termo_id": solicitacao.versao_termo.termo_id,
            "versao_termo_id": solicitacao.versao_termo_id,
            "solicitacao_id": solicitacao.id,
            "status": novo_status,
            "categoria": solicitacao.versao_termo.categoria,
        },
    )
    db.commit()
    db.refresh(solicitacao)
    return solicitacao


def aceitar(
    db: Session, token: str, nome_declarado: str, ip: str | None, user_agent: str | None,
    usuario: Usuario | None = None,
) -> SolicitacaoAceite:
    """Paciente aceita o termo. Atualização atômica. Audita termo.aceitar."""
    return _aplicar_decisao(
        db, token, "aceito", nome_declarado, ip, user_agent, usuario
    )


def recusar(
    db: Session, token: str, nome_declarado: str, ip: str | None, user_agent: str | None,
    usuario: Usuario | None = None,
) -> SolicitacaoAceite:
    """Paciente recusa o termo. Atualização atômica. Audita termo.recusar."""
    return _aplicar_decisao(
        db, token, "recusado", nome_declarado, ip, user_agent, usuario
    )


# ---------- histórico do paciente ----------

def minhas_solicitacoes(
    db: Session, usuario: Usuario, *, status: str | None = None,
    pagina: int = 1, por_pagina: int = POR_PAGINA_TERMOS,
) -> dict:
    """Paciente lista suas próprias solicitações. Expiração preguiçosa."""
    if usuario.perfil != "paciente":
        raise Proibido("Apenas pacientes podem consultar suas solicitações.")
    agora = agora_utc()
    _expirar_pendentes_paciente(db, usuario.id, agora)
    db.commit()

    consulta = select(SolicitacaoAceite).where(SolicitacaoAceite.paciente_id == usuario.id)
    if status is not None:
        consulta = consulta.where(SolicitacaoAceite.status == status)
    consulta = consulta.order_by(SolicitacaoAceite.criado_em.desc(), SolicitacaoAceite.id.desc())

    total = db.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    por_pagina = max(1, min(por_pagina, MAX_POR_PAGINA))
    pagina = max(pagina, 1)
    itens = db.scalars(
        consulta.limit(por_pagina).offset((pagina - 1) * por_pagina)
    ).unique().all()

    return {
        "itens": [_mapear_solicitacao_listagem(s) for s in itens],
        "total": total,
        "pagina": pagina,
        "paginas": max((total + por_pagina - 1) // por_pagina, 1),
    }


# ---------- PEP ----------

def termos_prontuario(
    db: Session, solicitante: Usuario, paciente_id: int, *, status: str | None = None,
    pagina: int = 1, por_pagina: int = POR_PAGINA_TERMOS,
) -> dict:
    """Termos do paciente no contexto do PEP. Política de visibilidade: paciente próprio
    ou profissional."""
    if solicitante.perfil == "paciente":
        if solicitante.id != paciente_id:
            raise Proibido("Você só pode consultar seus próprios termos.")
    elif solicitante.perfil != "profissional":
        raise Proibido("Perfil não autorizado para consultar termos no PEP.")

    agora = agora_utc()
    _expirar_pendentes_paciente(db, paciente_id, agora)
    db.commit()

    consulta = select(SolicitacaoAceite).where(SolicitacaoAceite.paciente_id == paciente_id)
    if status is not None:
        consulta = consulta.where(SolicitacaoAceite.status == status)
    consulta = consulta.order_by(SolicitacaoAceite.criado_em.desc(), SolicitacaoAceite.id.desc())

    total = db.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    por_pagina = max(1, min(por_pagina, MAX_POR_PAGINA))
    pagina = max(pagina, 1)
    itens = db.scalars(
        consulta.limit(por_pagina).offset((pagina - 1) * por_pagina)
    ).unique().all()

    return {
        "itens": [_mapear_solicitacao_listagem(s) for s in itens],
        "total": total,
        "pagina": pagina,
        "paginas": max((total + por_pagina - 1) // por_pagina, 1),
    }


def _mapear_solicitacao_listagem(s: SolicitacaoAceite) -> dict:
    versao = s.versao_termo
    return {
        "id": s.id,
        "status": s.status,
        "categoria": versao.categoria if versao else "",
        "titulo": versao.titulo if versao else "",
        "numero_versao": versao.numero_versao if versao else "",
        "data_expiracao": s.data_expiracao,
        "data_resposta": s.data_resposta,
        "criado_em": s.criado_em,
    }


# ---------- PDF ----------

def gerar_pdf(db: Session, solicitante: Usuario, solicitacao_id: int) -> bytes:
    """Gera PDF do termo aceito a partir da versão preservada."""
    solicitacao = db.get(SolicitacaoAceite, solicitacao_id)
    if solicitacao is None:
        raise NaoEncontrado("Solicitação de aceite não encontrada.")

    if solicitante.perfil == "paciente" and solicitacao.paciente_id != solicitante.id:
        raise NaoEncontrado("Solicitação de aceite não encontrada.")

    if solicitacao.status != "aceito":
        raise RegraViolada("O PDF só pode ser gerado para termos aceitos.")

    versao = solicitacao.versao_termo
    if versao is None:
        raise NaoEncontrado("Versão do termo não encontrada.")

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph(versao.titulo, styles["Title"]))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph(f"Categoria: {versao.categoria}", styles["Normal"]))
    story.append(Paragraph(f"Versão: {versao.numero_versao}", styles["Normal"]))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph(versao.conteudo, styles["Normal"]))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph("Dados de evidência do aceite", styles["Heading2"]))
    story.append(Paragraph(
        f"Paciente (nome declarado): {solicitacao.nome_declarado or 'não informado'}",
        styles["Normal"],
    ))
    if solicitacao.data_resposta:
        data_local = para_local(solicitacao.data_resposta)
        story.append(Paragraph(
            f"Data/hora da resposta: {data_local.strftime('%d/%m/%Y %H:%M:%S')}",
            styles["Normal"],
        ))
    if solicitacao.ip:
        story.append(Paragraph(f"IP: {solicitacao.ip}", styles["Normal"]))
    if solicitacao.user_agent:
        story.append(Paragraph(f"User-Agent: {solicitacao.user_agent}", styles["Normal"]))
    story.append(Paragraph(f"Versão do termo: {versao.numero_versao}", styles["Normal"]))

    doc.build(story)
    return buffer.getvalue()
