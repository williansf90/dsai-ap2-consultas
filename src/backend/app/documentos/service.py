"""Documentos do prontuário: envio pelo paciente, leitura sob a política de visibilidade
existente e auditoria sem conteúdo clínico.

SPEC/2026-11-29-documentos-exames-prontuario.md — o binário fica no PostgreSQL (decisão
documentada na seção 5), as listagens nunca carregam `conteudo` (deferred) e o acesso do
profissional reutiliza `anotacao_autorizada()` sem duplicar a política.
"""
import posixpath
from urllib.parse import quote

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, defer

from app.agendamento.models import Consulta
from app.atendimento.service import anotacao_autorizada
from app.auditoria.service import registrar as registrar_auditoria
from app.auth.models import Usuario
from app.clinicas.models import Profissional
from app.core.erros import NaoEncontrado, Proibido, RegraViolada
from app.core.paginacao import paginar
from app.documentos.models import TAMANHO_MAXIMO, Documento
from app.documentos.schemas import MAX_TITULO

POR_PAGINA_DOCUMENTOS = 10
MAX_POR_PAGINA = 50

# assinatura do conteúdo (magic bytes) → MIME real
ASSINATURAS = {
    b"%PDF-": "application/pdf",
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
}
# extensão → MIME esperado (a extensão precisa ser consistente com a assinatura)
EXTENSOES = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}
MSG_EXCEDE = "O arquivo excede o limite de 10 MB."


def validar_arquivo(nome: str, conteudo: bytes) -> tuple[str, str]:
    """RN3/RN4: conteúdo não vazio e dentro do limite, extensão permitida e assinatura
    consistente com a extensão. Devolve `(mime_real, nome_sanitizado)`.

    O `Content-Type` declarado pelo cliente é ignorado (não confiável).
    """
    if not conteudo:
        raise RegraViolada("Envie um arquivo com conteúdo.")
    if len(conteudo) > TAMANHO_MAXIMO:
        raise RegraViolada(MSG_EXCEDE)
    # o nome nunca vira caminho: somente o basename, usado apenas no download
    basename = posixpath.basename(nome.replace("\\", "/")).strip()
    extensao = posixpath.splitext(basename)[1].lower()
    esperado = EXTENSOES.get(extensao)
    if esperado is None:
        raise RegraViolada("Formato não permitido. Envie PDF, JPG, JPEG ou PNG.")
    real = next((mime for assinatura, mime in ASSINATURAS.items() if conteudo.startswith(assinatura)), None)
    if real != esperado:
        raise RegraViolada("O conteúdo do arquivo não corresponde à extensão enviada.")
    limpo = "".join(c for c in basename if c.isprintable() and c not in '"\\\r\n').strip()
    if not limpo:
        limpo = f"documento{extensao}"
    if len(limpo) > 255:
        limpo = limpo[: 255 - len(extensao)] + extensao
    return esperado, limpo


def _paciente(db: Session, paciente_id: int) -> Usuario:
    paciente = db.get(Usuario, paciente_id)
    if paciente is None or paciente.perfil != "paciente":
        raise NaoEncontrado("Paciente não encontrado.")
    return paciente


def _para_saida(documento: Documento) -> dict:
    """Metadados do documento; o conteúdo nunca sai em listagens."""
    return {
        "id": documento.id,
        "titulo": documento.titulo,
        "categoria": documento.categoria,
        "mime": documento.mime,
        "tamanho": documento.tamanho,
        "nome_arquivo": documento.nome_arquivo,
        "criado_em": documento.criado_em,
        "consulta": (
            {
                "id": documento.consulta.id,
                "inicio": documento.consulta.inicio,
                "status": documento.consulta.status,
            }
            if documento.consulta is not None
            else None
        ),
    }


# ---------- envio (paciente) ----------

def enviar(
    db: Session,
    paciente: Usuario,
    nome: str,
    conteudo: bytes,
    titulo: str,
    categoria: str,
    consulta_id: int | None,
) -> Documento:
    """RN2/RN3/RN10: valida arquivo e título, vincula à consulta própria quando houver e
    grava documento + auditoria na mesma transação."""
    titulo = titulo.strip()
    if not titulo:
        raise RegraViolada("Informe o título do documento.")
    if len(titulo) > MAX_TITULO:
        raise RegraViolada(f"O título deve ter no máximo {MAX_TITULO} caracteres.")
    mime, nome_arquivo = validar_arquivo(nome, conteudo)
    consulta = None
    if consulta_id is not None:
        consulta = db.get(Consulta, consulta_id)
        if consulta is None or consulta.paciente_id != paciente.id:
            raise NaoEncontrado("Consulta não encontrada.")
    documento = Documento(
        paciente_id=paciente.id,
        consulta_id=consulta.id if consulta is not None else None,
        titulo=titulo,
        categoria=categoria,
        nome_arquivo=nome_arquivo,
        mime=mime,
        tamanho=len(conteudo),
        conteudo=conteudo,
        enviado_por_id=paciente.id,
    )
    db.add(documento)
    db.flush()
    registrar_auditoria(
        db,
        acao="documento.enviar",
        entidade="documento",
        entidade_id=documento.id,
        unidade_id=consulta.unidade_id if consulta is not None else None,
        usuario=paciente,
        detalhes={
            "paciente_id": paciente.id,
            **({"consulta_id": consulta.id} if consulta is not None else {}),
            "categoria": categoria,
            "tamanho": documento.tamanho,
            "mime": mime,
        },
    )
    db.commit()
    return documento


# ---------- leitura ----------

def _consultas_autorizadas(db: Session, paciente_id: int, autor: Usuario, eu: Profissional | None) -> set[int]:
    """Ids das consultas do paciente em que a política existente autoriza o profissional
    (autor da consulta ou mesma especialidade)."""
    consultas = db.scalars(select(Consulta).where(Consulta.paciente_id == paciente_id)).all()
    return {c.id for c in consultas if anotacao_autorizada(db, c, autor, eu=eu)}


def _paginar_metadados(db: Session, condicoes: list, pagina: int, por_pagina: int) -> dict:
    """Paginação sem carregar `conteudo`: o count usa a tabela diretamente (sem a subquery
    da entidade, que incluiria a coluna binária) e os itens usam `defer`."""
    consulta = (
        select(Documento)
        .options(defer(Documento.conteudo))
        .where(*condicoes)
        .order_by(Documento.criado_em.desc(), Documento.id.desc())
    )
    total = db.scalar(select(func.count(Documento.id)).where(*condicoes)) or 0
    return paginar(db, consulta, pagina, por_pagina, total=total)


def _pagina(paciente: Usuario, resultado: dict) -> dict:
    return {
        "paciente": {"id": paciente.id, "nome": paciente.nome},
        "itens": [_para_saida(d) for d in resultado["itens"]],
        "total": resultado["total"],
        "pagina": resultado["pagina"],
        "paginas": resultado["paginas"],
    }


def listar(
    db: Session,
    usuario: Usuario,
    paciente_id: int,
    *,
    categoria: str | None = None,
    pagina: int = 1,
    por_pagina: int = POR_PAGINA_DOCUMENTOS,
) -> dict:
    """RN5/RN6: paciente vê os próprios; profissional vê apenas os autorizados (vinculado
    à consulta autorizada ou geral quando existe alguma consulta autorizada). O conteúdo
    fica fora das consultas SQL (count direto + defer)."""
    paciente = _paciente(db, paciente_id)
    if usuario.perfil == "paciente" and paciente.id != usuario.id:
        raise NaoEncontrado("Paciente não encontrado.")
    por_pagina = max(1, min(por_pagina, MAX_POR_PAGINA))
    condicoes = [Documento.paciente_id == paciente.id]
    if categoria is not None:
        condicoes.append(Documento.categoria == categoria)
    if usuario.perfil == "profissional":
        eu = db.scalar(select(Profissional).where(Profissional.usuario_id == usuario.id))
        autorizadas = _consultas_autorizadas(db, paciente.id, usuario, eu)
        if not autorizadas:
            resultado = {"itens": [], "total": 0, "pagina": max(pagina, 1), "paginas": 1}
        else:
            condicoes.append(
                or_(Documento.consulta_id.in_(autorizadas), Documento.consulta_id.is_(None))
            )
            resultado = _paginar_metadados(db, condicoes, pagina, por_pagina)
        registrar_auditoria(
            db,
            acao="documento.consultar",
            entidade="paciente",
            entidade_id=paciente.id,
            unidade_id=None,
            usuario=usuario,
            detalhes={
                "paciente_id": paciente.id,
                "profissional_id": eu.id if eu is not None else None,
                "total": resultado["total"],
            },
        )
        db.commit()
        return _pagina(paciente, resultado)
    resultado = _paginar_metadados(db, condicoes, pagina, por_pagina)
    return _pagina(paciente, resultado)


def arquivo(db: Session, usuario: Usuario, documento_id: int) -> tuple[bytes, str, str]:
    """RN7: conteúdo, MIME e nome para o download. Paciente: só o próprio (404 de outro);
    profissional: só com autorização (403) e o download é auditado."""
    documento = db.get(Documento, documento_id)
    if documento is None:
        raise NaoEncontrado("Documento não encontrado.")
    if usuario.perfil == "paciente":
        if documento.paciente_id != usuario.id:
            raise NaoEncontrado("Documento não encontrado.")
        return documento.conteudo, documento.mime, documento.nome_arquivo
    eu = db.scalar(select(Profissional).where(Profissional.usuario_id == usuario.id))
    if documento.consulta_id is not None:
        autorizado = anotacao_autorizada(db, documento.consulta, usuario, eu=eu)
    else:
        autorizado = bool(_consultas_autorizadas(db, documento.paciente_id, usuario, eu))
    if not autorizado:
        raise Proibido("Você não tem acesso a este documento.")
    registrar_auditoria(
        db,
        acao="documento.baixar",
        entidade="documento",
        entidade_id=documento.id,
        unidade_id=documento.consulta.unidade_id if documento.consulta is not None else None,
        usuario=usuario,
        detalhes={
            "paciente_id": documento.paciente_id,
            "profissional_id": eu.id if eu is not None else None,
            **({"consulta_id": documento.consulta_id} if documento.consulta_id is not None else {}),
            "categoria": documento.categoria,
            "tamanho": documento.tamanho,
            "mime": documento.mime,
        },
    )
    db.commit()
    return documento.conteudo, documento.mime, documento.nome_arquivo


def cabecalho_anexo(nome: str) -> str:
    """`Content-Disposition` de anexo: fallback ASCII seguro + nome em UTF-8 (RFC 5987)."""
    seguro = "".join(c for c in nome if c.isascii() and (c.isalnum() or c in "._-")) or "documento"
    return f'attachment; filename="{seguro}"; filename*=UTF-8\'\'{quote(nome)}'
