"""Faturamento de convênios, TISS, autorizações, guias, lotes, glosas e recursos (SPEC/2026-11-30-faturamento-convenios-tiss-glosas-recursos.md)."""

from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.auth.models import Usuario
from app.clinicas.models import Profissional, Unidade
from app.convenios.models import Carteirinha, Convenio, PlanoConvenio
from app.core.db import SessionLocal, engine
from app.core.tempo import Relogio
from app.faturamento import service
from app.faturamento.models import (
    Autorizacao,
    CatalogoTUSS,
    Glosa,
    Guia,
    ItemGuia,
    ItemHonorario,
    Lote,
    Recurso,
    Recebimento,
    TabelaHonorario,
)
from app.faturamento.schemas import (
    AutorizacaoIn,
    GlosaIn,
    GuiaIn,
    ItemAutorizacaoIn,
    ItemGuiaIn,
    ItemHonorarioIn,
    LoteIn,
    RecursoIn,
    RecebimentoIn,
    TabelaHonorarioIn,
)
from apoio import auth, criar_unidade, criar_usuario


# ---------- helpers ----------

def _convenio(db, nome="Unimed", ans="012345", ativo=True):
    from app.core.texto import normalizar
    convenio = Convenio(nome=nome, nome_busca=normalizar(nome), codigo_ans=ans, ativo=ativo)
    db.add(convenio)
    db.commit()
    return convenio


def _plano(db, convenio, nome="Essencial"):
    from app.core.texto import normalizar
    plano = PlanoConvenio(convenio_id=convenio.id, nome=nome, nome_busca=normalizar(nome))
    db.add(plano)
    db.commit()
    return plano


def _carteirinha(db, paciente, convenio, plano, numero="1234567890"):
    carteirinha = Carteirinha(
        paciente_id=paciente.id, convenio_id=convenio.id, plano_id=plano.id,
        numero=numero, validade=date(2026, 12, 31),
    )
    db.add(carteirinha)
    db.commit()
    return carteirinha


def _profissional(db, usuario=None, nome="Dr. João Souza"):
    total = db.query(Profissional).count()
    profissional = Profissional(
        nome=nome, nome_busca=nome.lower(), conselho="CRM",
        registro_numero=str(20000 + total), registro_uf="PA",
        usuario_id=usuario.id if usuario else None,
    )
    db.add(profissional)
    db.commit()
    return profissional


def _vincular_recepcao(db, usuario, unidade):
    from app.atendimento.models import recepcao_unidade
    db.execute(recepcao_unidade.insert().values(usuario_id=usuario.id, unidade_id=unidade.id))
    db.commit()


# ---------- Tabela de honorários ----------

def test_admin_cria_tabela_honorario(db):
    admin = criar_usuario(db, perfil="admin")
    unidade = criar_unidade(db)
    convenio = _convenio(db)
    plano = _plano(db, convenio)

    tabela = service.criar_tabela_honorario(
        db,
        TabelaHonorarioIn(
            unidade_id=unidade.id,
            convenio_id=convenio.id,
            plano_id=plano.id,
            nome="Tabela 2026",
            versao="1.0",
            vigencia_inicial=date(2026, 1, 1),
            vigencia_final=date(2026, 12, 31),
            itens=[
                ItemHonorarioIn(
                    codigo_tuss="0101010010",
                    descricao="Consulta médica",
                    valor_centavos=15000,
                    quantidade_maxima=10,
                ),
            ],
        ),
        admin,
    )
    assert tabela.id is not None
    assert tabela.nome == "Tabela 2026"
    assert len(tabela.itens) == 1
    assert tabela.itens[0].valor_centavos == 15000
    assert tabela.itens[0].codigo_tuss == "0101010010"


def test_tabela_honorario_valida_plano_de_outro_convenio(db):
    admin = criar_usuario(db, perfil="admin")
    convenio_a = _convenio(db, nome="Amil", ans="011111")
    convenio_b = _convenio(db, nome="Unimed", ans="012222")
    plano_b = _plano(db, convenio_b)

    with pytest.raises(Exception):
        service.criar_tabela_honorario(
            db,
            TabelaHonorarioIn(
                convenio_id=convenio_a.id,
                plano_id=plano_b.id,
                nome="Tabela",
                versao="1.0",
                vigencia_inicial=date(2026, 1, 1),
            ),
            admin,
        )


def test_admin_edita_tabela_honorario(db):
    admin = criar_usuario(db, perfil="admin")
    convenio = _convenio(db)
    plano = _plano(db, convenio)
    tabela = service.criar_tabela_honorario(
        db,
        TabelaHonorarioIn(
            convenio_id=convenio.id, plano_id=plano.id,
            nome="Tabela", versao="1.0",
            vigencia_inicial=date(2026, 1, 1),
        ),
        admin,
    )

    from app.faturamento.schemas import TabelaHonorarioEdicao
    atualizada = service.editar_tabela_honorario(
        db, tabela.id,
        TabelaHonorarioEdicao(nome="Tabela Atualizada", ativo=False),
        admin,
    )
    assert atualizada.nome == "Tabela Atualizada"
    assert atualizada.ativo is False


# ---------- Autorizações ----------

def test_cria_autorizacao_com_itens(db):
    recepcao = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, recepcao, unidade)
    convenio = _convenio(db)
    plano = _plano(db, convenio)
    paciente = criar_usuario(db, perfil="paciente")
    profissional = _profissional(db)

    autorizacao = service.criar_autorizacao(
        db,
        AutorizacaoIn(
            unidade_id=unidade.id,
            convenio_id=convenio.id,
            plano_id=plano.id,
            paciente_id=paciente.id,
            profissional_solicitante_id=profissional.id,
            numero_solicitacao="SOL-001",
            status="rascunho",
            itens=[
                ItemAutorizacaoIn(
                    codigo_tuss="0101010010",
                    descricao="Consulta médica",
                    quantidade=2,
                    valor_solicitado_centavos=30000,
                ),
            ],
        ),
        recepcao,
    )
    assert autorizacao.id is not None
    assert autorizacao.numero_solicitacao == "SOL-001"
    assert len(autorizacao.itens) == 1
    assert autorizacao.itens[0].quantidade == 2


def test_autorizacao_numero_duplicado_rejeitado(db):
    recepcao = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, recepcao, unidade)
    convenio = _convenio(db)
    plano = _plano(db, convenio)
    paciente = criar_usuario(db, perfil="paciente")

    service.criar_autorizacao(
        db,
        AutorizacaoIn(
            convenio_id=convenio.id, plano_id=plano.id,
            paciente_id=paciente.id,
            numero_solicitacao="SOL-DUP",
        ),
        recepcao,
    )
    with pytest.raises(Exception):
        service.criar_autorizacao(
            db,
            AutorizacaoIn(
                convenio_id=convenio.id, plano_id=plano.id,
                paciente_id=paciente.id,
                numero_solicitacao="SOL-DUP",
            ),
            recepcao,
        )


def test_cancelar_autorizacao(db):
    recepcao = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, recepcao, unidade)
    convenio = _convenio(db)
    plano = _plano(db, convenio)
    paciente = criar_usuario(db, perfil="paciente")

    autorizacao = service.criar_autorizacao(
        db,
        AutorizacaoIn(
            convenio_id=convenio.id, plano_id=plano.id,
            paciente_id=paciente.id,
            numero_solicitacao="SOL-CANCEL",
        ),
        recepcao,
    )
    cancelada = service.cancelar_autorizacao(db, autorizacao.id, recepcao)
    assert cancelada.status == "cancelada"
    assert cancelada.cancelado_em is not None


# ---------- Guias ----------

def test_cria_guia_com_itens(db):
    recepcao = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, recepcao, unidade)
    convenio = _convenio(db)
    plano = _plano(db, convenio)
    paciente = criar_usuario(db, perfil="paciente")
    profissional = _profissional(db)

    guia = service.criar_guia(
        db,
        GuiaIn(
            unidade_id=unidade.id,
            convenio_id=convenio.id,
            plano_id=plano.id,
            paciente_id=paciente.id,
            profissional_executante_id=profissional.id,
            numero_guia="GUIA-001",
            tipo_guia="consulta",
            data_atendimento=date(2026, 11, 1),
            data_emissao=date(2026, 11, 1),
            itens=[
                ItemGuiaIn(
                    codigo_tuss="0101010010",
                    descricao="Consulta médica",
                    quantidade=1,
                    valor_unitario_centavos=15000,
                    valor_total_centavos=15000,
                ),
            ],
        ),
        recepcao,
    )
    assert guia.id is not None
    assert guia.numero_guia == "GUIA-001"
    assert guia.valor_bruto_centavos == 15000
    assert len(guia.itens) == 1


def test_guia_data_emissao_nao_pode_ser_antes_do_atendimento(db):
    recepcao = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, recepcao, unidade)
    convenio = _convenio(db)
    plano = _plano(db, convenio)
    paciente = criar_usuario(db, perfil="paciente")

    with pytest.raises(Exception):
        service.criar_guia(
            db,
            GuiaIn(
                convenio_id=convenio.id, plano_id=plano.id,
                paciente_id=paciente.id,
                numero_guia="GUIA-DATA",
                tipo_guia="consulta",
                data_atendimento=date(2026, 11, 5),
                data_emissao=date(2026, 11, 1),  # antes do atendimento
            ),
            recepcao,
        )


def test_cancelar_guia(db):
    recepcao = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, recepcao, unidade)
    convenio = _convenio(db)
    plano = _plano(db, convenio)
    paciente = criar_usuario(db, perfil="paciente")

    guia = service.criar_guia(
        db,
        GuiaIn(
            convenio_id=convenio.id, plano_id=plano.id,
            paciente_id=paciente.id,
            numero_guia="GUIA-CANCEL",
            tipo_guia="consulta",
            data_atendimento=date(2026, 11, 1),
            data_emissao=date(2026, 11, 1),
        ),
        recepcao,
    )
    cancelada = service.cancelar_guia(db, guia.id, recepcao, motivo="Pedido do paciente")
    assert cancelada.situacao == "cancelada"
    assert cancelada.motivo_cancelamento == "Pedido do paciente"


# ---------- Lotes ----------

def test_cria_e_fecha_lote(db):
    equipe = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, equipe, unidade)
    convenio = _convenio(db)

    lote = service.criar_lote(
        db,
        LoteIn(
            convenio_id=convenio.id,
            unidade_id=unidade.id,
            numero_lote="LOTE-2026-11",
            competencia="2026-11",
            status="aberto",
        ),
        equipe,
    )
    assert lote.id is not None
    assert lote.status == "aberto"

    fechado = service.fechar_lote(db, lote.id, equipe)
    assert fechado.status == "fechado"
    assert fechado.fechado_em is not None


def test_lote_numero_duplicado_rejeitado(db):
    equipe = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, equipe, unidade)
    convenio = _convenio(db)

    service.criar_lote(
        db,
        LoteIn(
            convenio_id=convenio.id, unidade_id=unidade.id,
            numero_lote="LOTE-DUP", competencia="2026-11",
        ),
        equipe,
    )
    with pytest.raises(Exception):
        service.criar_lote(
            db,
            LoteIn(
                convenio_id=convenio.id, unidade_id=unidade.id,
                numero_lote="LOTE-DUP", competencia="2026-11",
            ),
            equipe,
        )


def test_reabrir_lote(db):
    equipe = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, equipe, unidade)
    convenio = _convenio(db)

    lote = service.criar_lote(
        db,
        LoteIn(
            convenio_id=convenio.id, unidade_id=unidade.id,
            numero_lote="LOTE-REOPEN", competencia="2026-11",
        ),
        equipe,
    )
    service.fechar_lote(db, lote.id, equipe)
    reaberto = service.reabrir_lote(db, lote.id, equipe)
    assert reaberto.status == "reaberto"
    assert reaberto.reaberto_em is not None


# ---------- Guias associadas a lotes ----------

def test_associar_guia_ao_lote(db):
    equipe = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, equipe, unidade)
    convenio = _convenio(db)
    plano = _plano(db, convenio)
    paciente = criar_usuario(db, perfil="paciente")

    lote = service.criar_lote(
        db,
        LoteIn(
            convenio_id=convenio.id, unidade_id=unidade.id,
            numero_lote="LOTE-ASSOC", competencia="2026-11",
        ),
        equipe,
    )
    guia = service.criar_guia(
        db,
        GuiaIn(
            convenio_id=convenio.id, plano_id=plano.id,
            paciente_id=paciente.id,
            numero_guia="GUIA-ASSOC",
            tipo_guia="consulta",
            data_atendimento=date(2026, 11, 1),
            data_emissao=date(2026, 11, 1),
        ),
        equipe,
    )
    assoc = service.associar_guia_ao_lote(db, lote.id, guia.id, equipe)
    assert assoc.lote_id == lote.id
    assert assoc.guia_id == guia.id

    lote_atualizado = db.get(Lote, lote.id)
    assert lote_atualizado.total_guias == 1


# ---------- Glosas ----------

def test_cria_glosa(db):
    equipe = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, equipe, unidade)
    convenio = _convenio(db)
    plano = _plano(db, convenio)
    paciente = criar_usuario(db, perfil="paciente")

    guia = service.criar_guia(
        db,
        GuiaIn(
            convenio_id=convenio.id, plano_id=plano.id,
            paciente_id=paciente.id,
            numero_guia="GUIA-GLOSA",
            tipo_guia="consulta",
            data_atendimento=date(2026, 11, 1),
            data_emissao=date(2026, 11, 1),
            itens=[
                ItemGuiaIn(
                    codigo_tuss="0101010010",
                    descricao="Consulta",
                    quantidade=1,
                    valor_unitario_centavos=15000,
                    valor_total_centavos=15000,
                ),
            ],
        ),
        equipe,
    )
    item_guia = guia.itens[0]

    glosa = service.criar_glosa(
        db,
        GlosaIn(
            guia_id=guia.id,
            item_guia_id=item_guia.id,
            tipo_glosa="parcial",
            valor_apresentado_centavos=15000,
            valor_glosado_centavos=5000,
            codigo_motivo="G001",
            descricao_motivo="Procedimento não coberto",
            responsabilidade="externa",
            data_recebimento=date(2026, 11, 5),
        ),
        equipe,
    )
    assert glosa.id is not None
    assert glosa.valor_glosado_centavos == 5000
    assert glosa.status == "recebida"


def test_glosa_valor_glosado_nao_excede_apresentado(db):
    equipe = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, equipe, unidade)
    convenio = _convenio(db)
    plano = _plano(db, convenio)
    paciente = criar_usuario(db, perfil="paciente")

    guia = service.criar_guia(
        db,
        GuiaIn(
            convenio_id=convenio.id, plano_id=plano.id,
            paciente_id=paciente.id,
            numero_guia="GUIA-GLOSA2",
            tipo_guia="consulta",
            data_atendimento=date(2026, 11, 1),
            data_emissao=date(2026, 11, 1),
        ),
        equipe,
    )
    with pytest.raises(Exception):
        service.criar_glosa(
            db,
            GlosaIn(
                guia_id=guia.id,
                tipo_glosa="parcial",
                valor_apresentado_centavos=10000,
                valor_glosado_centavos=15000,  # excede apresentado
                codigo_motivo="G001",
                descricao_motivo="Teste",
                responsabilidade="externa",
                data_recebimento=date(2026, 11, 5),
            ),
            equipe,
        )


# ---------- Recursos ----------

def test_cria_recurso_de_glosa(db):
    equipe = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, equipe, unidade)
    convenio = _convenio(db)
    plano = _plano(db, convenio)
    paciente = criar_usuario(db, perfil="paciente")

    guia = service.criar_guia(
        db,
        GuiaIn(
            convenio_id=convenio.id, plano_id=plano.id,
            paciente_id=paciente.id,
            numero_guia="GUIA-RECURSO",
            tipo_guia="consulta",
            data_atendimento=date(2026, 11, 1),
            data_emissao=date(2026, 11, 1),
        ),
        equipe,
    )
    glosa = service.criar_glosa(
        db,
        GlosaIn(
            guia_id=guia.id,
            tipo_glosa="total",
            valor_apresentado_centavos=15000,
            valor_glosado_centavos=15000,
            codigo_motivo="G002",
            descricao_motivo="Sem autorização",
            responsabilidade="externa",
            data_recebimento=date(2026, 11, 5),
        ),
        equipe,
    )

    recurso = service.criar_recurso(
        db,
        RecursoIn(
            guia_id=guia.id,
            fundamentacao="Procedimento está autorizado no contrato.",
            valor_solicitado_centavos=15000,
            status="preparado",
        ),
        equipe,
    )
    assert recurso.id is not None
    assert recurso.glosa_id == glosa.id
    assert recurso.saldo_glosado_centavos == 15000


# ---------- Recebimentos ----------

def test_cria_recebimento_para_lote(db):
    equipe = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, equipe, unidade)
    convenio = _convenio(db)

    lote = service.criar_lote(
        db,
        LoteIn(
            convenio_id=convenio.id, unidade_id=unidade.id,
            numero_lote="LOTE-RECEB", competencia="2026-11",
        ),
        equipe,
    )
    lote.valor_aprovado_centavos = 50000
    db.commit()

    recebimento = service.criar_recebimento(
        db,
        RecebimentoIn(
            lote_id=lote.id,
            valor_recebido_centavos=48000,
            data_recebimento=date(2026, 12, 1),
            status="divergente",
        ),
        equipe,
    )
    assert recebimento.id is not None
    assert recebimento.diferenca_centavos == -2000
    assert recebimento.status == "divergente"


# ---------- Importações ----------

def test_registrar_importacao(db):
    equipe = criar_usuario(db, perfil="recepcao")
    unidade = criar_unidade(db)
    _vincular_recepcao(db, equipe, unidade)

    historico = service.criar_importacao_historico(
        db,
        tipo_arquivo="retorno_tiss",
        nome_arquivo="retorno_202611.xml",
        usuario=equipe,
        unidade_id=unidade.id,
        hash_arquivo="abc123",
        versao_layout="04.03.00",
        protocolo="PROT-001",
        status="processado",
        registros_processados=10,
        registros_rejeitados=0,
    )
    assert historico.id is not None
    assert historico.tipo_arquivo == "retorno_tiss"
    assert historico.registros_processados == 10


# ---------- Catalogo TUSS ----------

def test_importar_catalogo_tuss(db):
    admin = criar_usuario(db, perfil="admin")
    registros = [
        {
            "codigo_tuss": "0101010010",
            "descricao": "Consulta médica",
            "grupo": "01",
            "subgrupo": "0101",
            "vigencia_inicial": date(2026, 1, 1),
            "vigencia_final": None,
            "status": "ativo",
        },
        {
            "codigo_tuss": "0201010010",
            "descricao": "Consulta especialista",
            "grupo": "02",
            "subgrupo": "0201",
            "vigencia_inicial": date(2026, 1, 1),
            "vigencia_final": None,
            "status": "ativo",
        },
    ]
    criados = service.importar_catalogo_tuss(db, registros, "202609", admin)
    assert criados == 2

    # segunda importação não duplica
    criados2 = service.importar_catalogo_tuss(db, registros, "202609", admin)
    assert criados2 == 0


def test_listar_catalogo_tuss(db):
    admin = criar_usuario(db, perfil="admin")
    service.importar_catalogo_tuss(
        db,
        [{"codigo_tuss": "0101010010", "descricao": "Consulta",
          "grupo": "01", "subgrupo": "0101",
          "vigencia_inicial": date(2026, 1, 1),
          "vigencia_final": None, "status": "ativo"}],
        "202609", admin,
    )
    resultado = service.listar_catalogo_tuss(db, pagina=1, por_pagina=20)
    assert resultado["total"] >= 1
    assert any(r.codigo_tuss == "0101010010" for r in resultado["itens"])


# ---------- API: permissoes ----------

def test_api_apenas_equipe_pode_criar_autorizacao(client, db):
    admin = criar_usuario(db, perfil="admin")
    paciente = criar_usuario(db, perfil="paciente")
    convenio = _convenio(db)
    plano = _plano(db, convenio)

    # paciente nao pode criar autorizacao (403)
    resposta = client.post(
        "/api/faturamento/autorizacoes",
        json={
            "convenio_id": convenio.id, "plano_id": plano.id,
            "paciente_id": paciente.id,
            "numero_solicitacao": "SOL-API",
        },
        headers=auth(paciente),
    )
    assert resposta.status_code == 403


def test_api_listar_autorizacoes_sem_auth_retorna_lista(client, db):
    # endpoint exige apenas autenticacao (qualquer perfil autenticado)
    resposta = client.get("/api/faturamento/autorizacoes")
    # sem header de auth -> 401 ou 403 dependendo do middleware
    assert resposta.status_code in (401, 403)
