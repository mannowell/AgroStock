import io

from docx import Document

from conftest import adicionar, csrf_token
from models import Alimento, db


def texto_docx(resposta):
    doc = Document(io.BytesIO(resposta.data))
    partes = [p.text for p in doc.paragraphs]
    for tabela in doc.tables:
        for linha in tabela.rows:
            partes.append(" | ".join(c.text for c in linha.cells))
    return "\n".join(partes)


# --- Arranque / rotas principais -------------------------------------------

def test_arranque_base_nova_e_dashboard(client):
    resposta = client.get("/")
    assert resposta.status_code == 200
    assert "Resumo do Estoque" in resposta.get_data(as_text=True)


def test_api_vazia_e_com_itens(app, client):
    assert client.get("/api/alimentos").get_json() == []
    adicionar(app, "Milho", 5, reserva=10)
    dados = client.get("/api/alimentos").get_json()
    assert dados[0]["nome"] == "Milho"
    assert dados[0]["critico"] is True
    assert dados[0]["estoque_minimo"] == 10


def test_crud_com_csrf(app, client):
    token = csrf_token(client)
    r = client.post(
        "/add",
        data={
            "csrf_token": token,
            "nome": "Ração",
            "quantidade": "20",
            "tipo_animal": "Bovinos",
            "reserva": "5",
        },
    )
    assert r.status_code == 302
    with app.app_context():
        item = Alimento.query.one()
        item_id = item.id
    token = csrf_token(client, f"/edit/{item_id}")
    r = client.post(
        f"/edit/{item_id}",
        data={
            "csrf_token": token,
            "nome": "Ração",
            "quantidade": "3",
            "tipo_animal": "Bovinos",
            "reserva": "5",
        },
    )
    assert r.status_code == 302
    with app.app_context():
        assert db.session.get(Alimento, item_id).quantidade == 3
    token = csrf_token(client)
    assert client.post(f"/delete/{item_id}", data={"csrf_token": token}).status_code == 302
    with app.app_context():
        assert Alimento.query.count() == 0


def test_post_sem_csrf_e_rejeitado(client):
    r = client.post(
        "/add", data={"nome": "Milho", "quantidade": "1", "tipo_animal": "Aves"}
    )
    assert r.status_code == 400


def test_sem_tinymce_morto(client):
    html = client.get("/").get_data(as_text=True)
    assert "tinymce" not in html.lower()
    assert "no-api-key" not in html


# --- Orçamento --------------------------------------------------------------

def test_orcamento_docx_com_dados_reais_e_total(client):
    token = csrf_token(client, "/orcamento")
    r = client.post(
        "/orcamento",
        data={
            "csrf_token": token,
            "nome_empresa": "AgroTech Ltda",
            "alimento": "Ração para Aves",
            "quantidade": "4",
            "valor_alimento": "25.50",
        },
    )
    assert r.status_code == 200
    assert "orcamento_AgroTech_Ltda.docx" in r.headers["Content-Disposition"]
    texto = texto_docx(r)
    assert "Orçamento - AgroTech Ltda" in texto
    assert "Ração para Aves" in texto
    assert "R$ 25.50" in texto
    assert "Total do orçamento: R$ 102.00" in texto
    # Nada da pré-visualização fictícia antiga.
    assert "IAT" not in texto
    assert "Justificativa" not in texto


def test_orcamento_sem_csrf_400_e_invalido_nao_gera(client):
    r = client.post(
        "/orcamento",
        data={"nome_empresa": "X", "alimento": "Y", "quantidade": "1", "valor_alimento": "1"},
    )
    assert r.status_code == 400
    token = csrf_token(client, "/orcamento")
    r = client.post(
        "/orcamento",
        data={
            "csrf_token": token,
            "nome_empresa": "",
            "alimento": "Y",
            "quantidade": "0",
            "valor_alimento": "-1",
        },
    )
    assert r.status_code == 200  # volta ao formulário, sem .docx
    assert "attachment" not in r.headers.get("Content-Disposition", "")


def test_previsualizacao_igual_ao_docx(client):
    html = client.get("/orcamento").get_data(as_text=True)
    for rotulo in ["Produto", "Quantidade", "Valor unitário", "Total do orçamento"]:
        assert rotulo in html
    assert "IAT" not in html
    assert "csrf_token" in html


# --- Reposição só críticos --------------------------------------------------

def test_reposicao_so_criticos_com_quantidade_a_pedir(app, client):
    adicionar(app, "Milho", 3, reserva=10)          # crítico: pedir 7
    adicionar(app, "Soja", 50, reserva=10)          # normal: fora
    adicionar(app, "Feno", 8, reserva=None)         # crítico pelo padrão 10: pedir 2
    adicionar(app, "Sal mineral", 2, reserva=0)     # mínimo 0: não crítico
    r = client.get("/generate_document")
    assert r.status_code == 200
    texto = texto_docx(r)
    assert "Milho" in texto and "Feno" in texto
    assert "Soja" not in texto
    assert "Sal mineral" not in texto
    assert "Quantidade a pedir" in texto
    assert "Milho | Aves | 3 | 10 | 7" in texto
    assert "Feno | Aves | 8 | 10 | 2" in texto


def test_reposicao_sem_criticos_avisa(app, client):
    adicionar(app, "Soja", 50, reserva=10)
    r = client.get("/generate_document", follow_redirects=True)
    assert r.status_code == 200
    assert "Nenhum item abaixo do estoque mínimo" in r.get_data(as_text=True)


# --- CSV --------------------------------------------------------------------

def _upload(client, conteudo, nome="estoque.csv"):
    token = csrf_token(client)
    return client.post(
        "/import",
        data={"csrf_token": token, "file": (io.BytesIO(conteudo), nome)},
        content_type="multipart/form-data",
        follow_redirects=True,
    )


def test_import_csv_valido_e_reimportacao_atualiza(app, client):
    csv1 = b"nome,quantidade,tipo_animal,reserva\nMilho,10.0,Aves,5\nSoja,20,Bovinos,\n"
    r = _upload(client, csv1, "ESTOQUE.CSV")  # extensão maiúscula aceite
    assert "2 item(ns) criado(s)" in r.get_data(as_text=True)
    r = _upload(client, b"nome,quantidade,tipo_animal\nMilho,7,Aves\n")
    assert "1 atualizado(s)" in r.get_data(as_text=True)
    with app.app_context():
        assert Alimento.query.count() == 2
        milho = Alimento.query.filter_by(nome="Milho").one()
        assert milho.quantidade == 7


def test_import_csv_ponto_e_virgula(app, client):
    r = _upload(client, "nome;quantidade;tipo_animal\nFeno;12;Bovinos\n".encode())
    assert "1 item(ns) criado(s)" in r.get_data(as_text=True)


def test_import_csv_invalido_erros_claros_sem_rebentar(app, client):
    # Sem colunas obrigatórias.
    r = _upload(client, b"produto,qtd\nMilho,3\n")
    assert "Colunas obrigatórias ausentes" in r.get_data(as_text=True)
    # Linhas inválidas: NaN, quantidade fracionária/negativa/texto.
    r = _upload(
        client,
        b"nome,quantidade,tipo_animal\n,3,Aves\nMilho,nan,Aves\nSoja,2.5,Bovinos\nFeno,-1,Bovinos\n",
    )
    html = r.get_data(as_text=True)
    assert "Nenhum item importado" in html
    with app.app_context():
        assert Alimento.query.count() == 0
    # Ficheiro vazio e não-UTF8.
    assert "está vazio" in _upload(client, b"").get_data(as_text=True)
    assert "UTF-8" in _upload(client, b"\xff\xfe\x00bad").get_data(as_text=True)


def test_import_csv_misto_importa_validos_e_reporta(app, client):
    r = _upload(
        client,
        b"nome,quantidade,tipo_animal\nMilho,10,Aves\nQuebrado,abc,Aves\n",
    )
    html = r.get_data(as_text=True)
    assert "1 item(ns) criado(s)" in html
    assert "linha 3" in html
    with app.app_context():
        assert Alimento.query.count() == 1


def test_export_csv_neutraliza_formula(app, client):
    adicionar(app, "=2+2", 10)
    r = client.get("/export")
    assert r.status_code == 200
    assert "'=2+2" in r.get_data(as_text=True)
