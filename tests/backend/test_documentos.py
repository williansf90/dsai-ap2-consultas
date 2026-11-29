"""Spec: documentos e exames no prontuário — envio, validação do arquivo, autorização por
perfil, associação opcional com consulta e auditoria sem conteúdo clínico."""
from datetime import datetime

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError

from app.auditoria.models import RegistroAuditoria
from app.core.db import engine
from app.core.tempo import Relogio
from app.documentos.models import TAMANHO_MAXIMO, Documento
from apoio import (
    auth,
    criar_consulta,
    criar_especialidade,
    criar_profissional,
    criar_unidade,
    criar_usuario,
    local,
)

PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< >>\n%%EOF"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
JPG = b"\xff\xd8\xff\xe0" + b"0" * 32


@pytest.fixture
def c(db):
    """Maria com consultas de três profissionais (Cardiologia e Dermatologia), o paciente
    José (isolamento) e a Dra. Sem (Pediatria, sem consultas com Maria)."""
    Relogio.atual = local("2026-11-20 08:00")
    centro = criar_unidade(db)
    esp_cardio = criar_especialidade(db, nome="Cardiologia", tipos=(("Consulta", 30, 25000),))
    esp_derma = criar_especialidade(db, nome="Dermatologia", tipos=(("Avaliação", 30, 30000),))
    esp_pediatria = criar_especialidade(db, nome="Pediatria", tipos=(("Consulta", 30, 25000),))
    # João e Bia compartilham Cardiologia; Outro é só Dermatologia; Sem é só Pediatria
    # e nunca atendeu Maria (nenhuma consulta autorizada)
    joao_usuario = criar_usuario(db, "profissional", nome="Dr. João Souza")
    joao = criar_profissional(db, especialidades=[esp_cardio], unidades=[centro], usuario=joao_usuario)
    bia_usuario = criar_usuario(db, "profissional", nome="Dra. Bia Beta")
    bia = criar_profissional(db, especialidades=[esp_cardio], unidades=[centro], usuario=bia_usuario)
    outro_usuario = criar_usuario(db, "profissional", nome="Dr. Outro Oto")
    outro = criar_profissional(db, especialidades=[esp_derma], unidades=[centro], usuario=outro_usuario)
    sem_usuario = criar_usuario(db, "profissional", nome="Dra. Sem Souza")
    sem = criar_profissional(db, especialidades=[esp_pediatria], unidades=[centro], usuario=sem_usuario)
    maria = criar_usuario(db, nome="Maria Paciente", cpf="12345678901")
    jose = criar_usuario(db, nome="José Paciente", cpf="10987654321")
    tipo_cardio = esp_cardio.tipos[0]
    tipo_derma = esp_derma.tipos[0]
    c1 = criar_consulta(db, maria, joao, centro, tipo_cardio, local("2026-11-02 09:00"), status="realizada")
    c2 = criar_consulta(db, maria, bia, centro, tipo_cardio, local("2026-11-05 10:00"), status="realizada")
    c3 = criar_consulta(db, maria, outro, centro, tipo_derma, local("2026-11-08 11:00"), status="realizada")
    c_jose = criar_consulta(db, jose, joao, centro, tipo_cardio, local("2026-11-03 09:00"), status="realizada")
    return {"joao": joao, "joao_usuario": joao_usuario, "bia": bia, "bia_usuario": bia_usuario,
            "outro": outro, "outro_usuario": outro_usuario, "sem": sem, "sem_usuario": sem_usuario,
            "maria": maria, "jose": jose, "centro": centro,
            "c1": c1, "c2": c2, "c3": c3, "c_jose": c_jose,
            "recepcao": criar_usuario(db, "recepcao"), "admin": criar_usuario(db, "admin")}


def enviar(client, usuario, *, arquivo=PDF, nome="exame.pdf", tipo="application/pdf",
           titulo="Exame de sangue", categoria="exames", consulta_id=None):
    dados = {"titulo": titulo, "categoria": categoria}
    if consulta_id is not None:
        dados["consulta_id"] = str(consulta_id)
    return client.post(
        "/api/documentos",
        headers=auth(usuario),
        data=dados,
        files={"arquivo": (nome, arquivo, tipo)},
    )


def listar(client, usuario, paciente_id, **params):
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return client.get(f"/api/documentos/paciente/{paciente_id}?{query}", headers=auth(usuario))


def baixar(client, usuario, documento_id):
    return client.get(f"/api/documentos/{documento_id}/arquivo", headers=auth(usuario))


def registros(db, acao=None):
    consulta = select(RegistroAuditoria)
    if acao:
        consulta = consulta.where(RegistroAuditoria.acao == acao)
    return list(db.scalars(consulta))


def total_documentos(db):
    return db.scalar(select(func.count()).select_from(Documento)) or 0


# ---------- envio ----------

def test_paciente_envia_pdf_e_lista_com_metadados_corretos(client, c, db):
    r = enviar(client, c["maria"], consulta_id=c["c1"].id)
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["titulo"] == "Exame de sangue"
    assert corpo["categoria"] == "exames"
    assert corpo["mime"] == "application/pdf"
    assert corpo["tamanho"] == len(PDF)
    assert corpo["nome_arquivo"] == "exame.pdf"
    assert corpo["consulta"]["id"] == c["c1"].id
    assert datetime.fromisoformat(corpo["consulta"]["inicio"]) == c["c1"].inicio
    assert corpo["consulta"]["status"] == "realizada"
    r = listar(client, c["maria"], c["maria"].id)
    assert r.status_code == 200, r.text
    pagina = r.json()
    assert pagina["paciente"] == {"id": c["maria"].id, "nome": "Maria Paciente"}
    assert pagina["total"] == 1
    assert pagina["itens"][0]["id"] == corpo["id"]


def test_mime_gravado_e_o_real_ignorando_o_declarado_pelo_cliente(client, c):
    r = enviar(client, c["maria"], arquivo=PDF, nome="exame.pdf", tipo="text/plain")
    assert r.status_code == 201, r.text
    assert r.json()["mime"] == "application/pdf"


def test_envia_png_e_jpeg(client, c):
    assert enviar(client, c["maria"], arquivo=PNG, nome="foto.png", tipo="image/png").status_code == 201
    assert enviar(client, c["maria"], arquivo=JPG, nome="foto.jpeg", tipo="image/jpeg").status_code == 201
    r = listar(client, c["maria"], c["maria"].id)
    assert {i["mime"] for i in r.json()["itens"]} == {"image/png", "image/jpeg"}


def test_envio_sem_consulta_fica_geral(client, c):
    r = enviar(client, c["maria"])
    assert r.status_code == 201, r.text
    assert r.json()["consulta"] is None


def test_nome_com_caminho_e_sanitizado(client, c):
    r = enviar(client, c["maria"], nome="C:\\fakepath\\Exame de sangue.pdf")
    assert r.status_code == 201, r.text
    assert r.json()["nome_arquivo"] == "Exame de sangue.pdf"


# ---------- validação do arquivo ----------

@pytest.mark.parametrize(
    "arquivo,nome,tipo,mensagem",
    [
        (PDF, "exame.txt", "text/plain", "Formato não permitido"),
        (PDF, "foto.png", "image/png", "não corresponde à extensão"),
        (PNG, "exame.pdf", "application/pdf", "não corresponde à extensão"),
        (b"", "exame.pdf", "application/pdf", "conteúdo"),
        (PDF + b"0" * TAMANHO_MAXIMO, "exame.pdf", "application/pdf", "limite de 10 MB"),
    ],
    ids=["extensao-nao-permitida", "pdf-em-png", "png-em-pdf", "vazio", "acima-do-limite"],
)
def test_arquivo_invalido_devolve_422_sem_gravar(client, c, db, arquivo, nome, tipo, mensagem):
    r = enviar(client, c["maria"], arquivo=arquivo, nome=nome, tipo=tipo)
    assert r.status_code == 422, r.text
    assert mensagem in r.json()["detail"]
    assert total_documentos(db) == 0
    assert registros(db) == []


def test_titulo_vazio_ou_longo_devolve_422(client, c, db):
    r = enviar(client, c["maria"], titulo="   ")
    assert r.status_code == 422
    assert "título" in r.json()["detail"]
    r = enviar(client, c["maria"], titulo="x" * 201)
    assert r.status_code == 422
    assert total_documentos(db) == 0


def test_categoria_invalida_devolve_422(client, c, db):
    r = enviar(client, c["maria"], categoria="fotos")
    assert r.status_code == 422
    assert total_documentos(db) == 0


def test_consulta_de_outro_paciente_ou_inexistente_devolve_404(client, c, db):
    r = enviar(client, c["maria"], consulta_id=c["c_jose"].id)
    assert r.status_code == 404, r.text
    assert "Consulta não encontrada" in r.json()["detail"]
    r = enviar(client, c["maria"], consulta_id=999999)
    assert r.status_code == 404
    assert total_documentos(db) == 0
    assert registros(db) == []


# ---------- perfis e isolamento ----------

def test_recepcao_e_admin_recebem_403_e_sem_autenticacao_401(client, c):
    for usuario in (c["recepcao"], c["admin"]):
        assert enviar(client, usuario).status_code == 403
        assert listar(client, usuario, c["maria"].id).status_code == 403
        assert baixar(client, usuario, 1).status_code == 403
    assert client.post("/api/documentos").status_code == 401
    assert client.get(f"/api/documentos/paciente/{c['maria'].id}").status_code == 401
    assert client.get("/api/documentos/1/arquivo").status_code == 401


def test_paciente_nao_acessa_documentos_de_outro(client, c):
    enviar(client, c["maria"])
    r = listar(client, c["jose"], c["maria"].id)
    assert r.status_code == 404, r.text
    r = baixar(client, c["jose"], 1)
    assert r.status_code == 404
    # José não vê nada da Maria na própria listagem
    r = listar(client, c["jose"], c["jose"].id)
    assert r.status_code == 200 and r.json()["total"] == 0


# ---------- autorização do profissional ----------

@pytest.fixture
def docs(client, c):
    """Três documentos da Maria: exame na consulta do João, laudo na da Bia e um geral."""
    d1 = enviar(client, c["maria"], titulo="ECG", consulta_id=c["c1"].id).json()
    d2 = enviar(client, c["maria"], titulo="Laudo geral", categoria="laudos",
                arquivo=PNG, nome="laudo.png", tipo="image/png", consulta_id=c["c2"].id).json()
    d3 = enviar(client, c["maria"], titulo="Receita antiga", categoria="receitas_externas",
                arquivo=JPG, nome="receita.jpg", tipo="image/jpeg").json()
    return {"c1": d1, "c2": d2, "geral": d3}


def test_profissional_lista_apenas_documentos_autorizados(client, c, docs):
    # João: autor da c1 e mesma especialidade da c2 + documentos gerais
    r = listar(client, c["joao_usuario"], c["maria"].id)
    assert r.status_code == 200, r.text
    assert {i["id"] for i in r.json()["itens"]} == {docs["c1"]["id"], docs["c2"]["id"], docs["geral"]["id"]}
    # Bia: mesma especialidade do João (c1), autora da c2 + gerais
    r = listar(client, c["bia_usuario"], c["maria"].id)
    assert {i["id"] for i in r.json()["itens"]} == {docs["c1"]["id"], docs["c2"]["id"], docs["geral"]["id"]}
    # Outro: só a própria consulta (c3 — sem documento) e os gerais
    r = listar(client, c["outro_usuario"], c["maria"].id)
    assert {i["id"] for i in r.json()["itens"]} == {docs["geral"]["id"]}
    # Sem: nenhuma consulta com a Maria → nenhum documento
    r = listar(client, c["sem_usuario"], c["maria"].id)
    assert r.status_code == 200 and r.json()["total"] == 0 and r.json()["itens"] == []


def test_profissional_baixa_apenas_documentos_autorizados(client, c, docs):
    r = baixar(client, c["joao_usuario"], docs["c1"]["id"])
    assert r.status_code == 200
    assert r.content == PDF
    assert r.headers["content-type"] == "application/pdf"
    assert "attachment" in r.headers["content-disposition"]
    # Outro não acessa documento da consulta do João; Sem não acessa nem o geral
    assert baixar(client, c["outro_usuario"], docs["c1"]["id"]).status_code == 403
    assert baixar(client, c["sem_usuario"], docs["geral"]["id"]).status_code == 403


def test_profissional_com_consulta_autorizada_baixa_documento_geral(client, c, docs):
    r = baixar(client, c["outro_usuario"], docs["geral"]["id"])
    assert r.status_code == 200
    assert r.content == JPG


def test_download_do_paciente_com_headers_corretos(client, c, docs):
    r = baixar(client, c["maria"], docs["c1"]["id"])
    assert r.status_code == 200
    assert r.content == PDF
    assert r.headers["content-type"] == "application/pdf"
    disposicao = r.headers["content-disposition"]
    assert disposicao.startswith("attachment")
    assert "exame.pdf" in disposicao


# ---------- listagem: ordenação, filtro e paginação ----------

def test_listagem_paginada_com_filtro_por_categoria_e_limite(client, c, docs):
    r = listar(client, c["maria"], c["maria"].id, por_pagina=2)
    corpo = r.json()
    assert corpo["total"] == 3 and corpo["pagina"] == 1 and corpo["paginas"] == 2
    assert len(corpo["itens"]) == 2
    # mais recente primeiro (ids crescentes)
    assert [i["id"] for i in corpo["itens"]] == [docs["geral"]["id"], docs["c2"]["id"]]
    r = listar(client, c["maria"], c["maria"].id, por_pagina=2, pagina=2)
    assert [i["id"] for i in r.json()["itens"]] == [docs["c1"]["id"]]
    # por_pagina acima do máximo é limitado a 50
    r = listar(client, c["maria"], c["maria"].id, por_pagina=999)
    assert r.json()["paginas"] == 1 and len(r.json()["itens"]) == 3
    # filtro por categoria
    r = listar(client, c["maria"], c["maria"].id, categoria="laudos")
    assert [i["id"] for i in r.json()["itens"]] == [docs["c2"]["id"]]


def test_listagem_nao_seleciona_a_coluna_de_conteudo(client, c, docs):
    """O binário fica fora da consulta SQL de listagem (RN6)."""
    statements = []

    def coletar(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", coletar)
    try:
        r = listar(client, c["maria"], c["maria"].id)
    finally:
        event.remove(engine, "before_cursor_execute", coletar)
    assert r.status_code == 200, r.text
    selects = [s for s in statements if "documentos" in s.lower()]
    assert selects, "esperava consulta à tabela documentos"
    assert all("conteudo" not in s for s in selects)


# ---------- auditoria ----------

def test_envio_registra_auditoria_sem_conteudo_nem_nome(client, c, db, docs):
    registro = registros(db, acao="documento.enviar")[-1]
    assert registro.entidade == "documento"
    assert registro.entidade_id == docs["geral"]["id"]
    assert registro.usuario_id == c["maria"].id and registro.perfil == "paciente"
    assert registro.unidade_id is None  # documento geral
    assert registro.detalhes == {
        "paciente_id": c["maria"].id, "categoria": "receitas_externas",
        "tamanho": len(JPG), "mime": "image/jpeg",
    }
    for chave in ("conteudo", "arquivo", "nome_arquivo"):
        assert chave not in registro.detalhes
    # envio vinculado carrega a unidade e o id da consulta
    registro_c1 = registros(db, acao="documento.enviar")[0]
    assert registro_c1.unidade_id == c["centro"].id
    assert registro_c1.detalhes["consulta_id"] == c["c1"].id


def test_listagem_e_download_do_profissional_sao_auditados(client, c, db, docs):
    listar(client, c["joao_usuario"], c["maria"].id)
    baixar(client, c["joao_usuario"], docs["c1"]["id"])
    consulta = registros(db, acao="documento.consultar")
    assert len(consulta) == 1
    assert consulta[0].entidade == "paciente" and consulta[0].entidade_id == c["maria"].id
    assert consulta[0].usuario_id == c["joao_usuario"].id
    assert consulta[0].unidade_id is None
    assert consulta[0].detalhes == {
        "paciente_id": c["maria"].id, "profissional_id": c["joao"].id, "total": 3,
    }
    download = registros(db, acao="documento.baixar")
    assert len(download) == 1
    assert download[0].entidade == "documento" and download[0].entidade_id == docs["c1"]["id"]
    assert download[0].unidade_id == c["centro"].id
    assert download[0].detalhes["consulta_id"] == c["c1"].id
    assert download[0].detalhes["categoria"] == "exames"
    assert "conteudo" not in download[0].detalhes and "nome_arquivo" not in download[0].detalhes


def test_leitura_do_proprio_paciente_nao_gera_auditoria(client, c, db, docs):
    antes = len(registros(db))
    listar(client, c["maria"], c["maria"].id)
    baixar(client, c["maria"], docs["c1"]["id"])
    assert len(registros(db)) == antes
    assert registros(db, acao="documento.consultar") == []
    assert registros(db, acao="documento.baixar") == []


# ---------- rede de segurança no banco ----------

def test_checks_do_banco_recusam_categoria_e_tamanho_invalidos(db, c):
    with pytest.raises(IntegrityError):
        db.add(Documento(
            paciente_id=c["maria"].id, titulo="X", categoria="fotos", nome_arquivo="x.pdf",
            mime="application/pdf", tamanho=1, conteudo=PDF, enviado_por_id=c["maria"].id,
        ))
        db.commit()
    db.rollback()
    with pytest.raises(IntegrityError):
        db.add(Documento(
            paciente_id=c["maria"].id, titulo="X", categoria="exames", nome_arquivo="x.pdf",
            mime="application/pdf", tamanho=TAMANHO_MAXIMO + 1, conteudo=PDF,
            enviado_por_id=c["maria"].id,
        ))
        db.commit()
    db.rollback()
