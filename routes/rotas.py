import csv
import io
import math
import re
from io import BytesIO

from docx import Document
from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from forms import OrcamentoForm
from models import Alimento, db

rotas_blueprint = Blueprint("rotas", __name__)

COLUNAS_CSV_OBRIGATORIAS = ["nome", "quantidade", "tipo_animal"]
COLUNAS_CSV_OPCIONAIS = ["reserva", "id"]  # id é aceite e ignorado (export antigo)


def _erro_generico(acao):
    current_app.logger.exception("Erro ao %s", acao)
    flash(f"Erro ao {acao}. Tente novamente; se persistir, veja os logs do servidor.", "error")


def _parse_item_form():
    """Valida o formulário de item. Devolve (dados, mensagem_de_erro)."""
    nome = request.form.get("nome", "").strip()
    tipo_animal = request.form.get("tipo_animal", "").strip()
    if not nome or not tipo_animal:
        return None, "Nome e tipo de animal são obrigatórios."
    if len(nome) > 50:
        return None, "Nome deve ter no máximo 50 caracteres."
    if len(tipo_animal) > 20:
        return None, "Tipo de animal deve ter no máximo 20 caracteres."
    try:
        quantidade = int(request.form.get("quantidade", ""))
    except (ValueError, TypeError):
        return None, "Quantidade deve ser um número inteiro válido."
    if quantidade < 0:
        return None, "Quantidade não pode ser negativa."
    reserva = None
    reserva_raw = request.form.get("reserva", "").strip()
    if reserva_raw:
        try:
            reserva = int(reserva_raw)
        except (ValueError, TypeError):
            return None, "Reserva deve ser um número inteiro válido."
        if reserva < 0:
            return None, "Reserva não pode ser negativa."
    return {
        "nome": nome,
        "quantidade": quantidade,
        "tipo_animal": tipo_animal,
        "reserva": reserva,
    }, None


@rotas_blueprint.route("/")
def index():
    alimentos = Alimento.query.order_by(Alimento.nome).all()
    criticos = [a for a in alimentos if a.critico]
    return render_template("index.html", alimentos=alimentos, total_criticos=len(criticos))


@rotas_blueprint.route("/add", methods=["POST"])
def add():
    dados, erro = _parse_item_form()
    if erro:
        flash(erro, "error")
        return redirect(url_for("rotas.index"))
    try:
        db.session.add(Alimento(**dados))
        db.session.commit()
        flash("Item adicionado com sucesso!", "success")
    except Exception:
        db.session.rollback()
        _erro_generico("adicionar item")
    return redirect(url_for("rotas.index"))


@rotas_blueprint.route("/delete/<int:id>", methods=["POST"])
def delete(id):
    alimento = db.get_or_404(Alimento, id)
    try:
        db.session.delete(alimento)
        db.session.commit()
        flash("Item removido com sucesso!", "success")
    except Exception:
        db.session.rollback()
        _erro_generico("remover item")
    return redirect(url_for("rotas.index"))


@rotas_blueprint.route("/edit/<int:id>", methods=["GET", "POST"])
def edit(id):
    alimento = db.get_or_404(Alimento, id)
    if request.method == "POST":
        dados, erro = _parse_item_form()
        if erro:
            flash(erro, "error")
            return redirect(url_for("rotas.edit", id=id))
        try:
            for campo, valor in dados.items():
                setattr(alimento, campo, valor)
            db.session.commit()
            flash("Item atualizado com sucesso!", "success")
            return redirect(url_for("rotas.index"))
        except Exception:
            db.session.rollback()
            _erro_generico("atualizar item")
    return render_template("edit.html", alimento=alimento)


def _celula_csv_segura(valor):
    """Neutraliza CSV formula injection (=, +, -, @ no início da célula)."""
    texto = "" if valor is None else str(valor)
    if texto[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + texto
    return texto


@rotas_blueprint.route("/export")
def export():
    alimentos = Alimento.query.order_by(Alimento.nome).all()
    if not alimentos:
        flash("Não há itens para exportar.", "warning")
        return redirect(url_for("rotas.index"))
    saida = io.StringIO()
    escritor = csv.writer(saida)
    escritor.writerow(["nome", "quantidade", "tipo_animal", "reserva"])
    for a in alimentos:
        escritor.writerow(
            [
                _celula_csv_segura(a.nome),
                a.quantidade,
                _celula_csv_segura(a.tipo_animal),
                "" if a.reserva is None else a.reserva,
            ]
        )
    output = BytesIO(saida.getvalue().encode("utf-8-sig"))
    return send_file(
        output, mimetype="text/csv", as_attachment=True, download_name="estoque.csv"
    )


def _parse_inteiro_csv(valor, campo):
    """Aceita '10' e '10.0'; rejeita vazio, NaN, frações e negativos."""
    texto = (valor or "").strip()
    if not texto or texto.lower() in {"nan", "none", "null"}:
        raise ValueError(f"{campo} em falta")
    try:
        numero = float(texto.replace(",", "."))
    except ValueError:
        raise ValueError(f"{campo} inválido: {texto!r}") from None
    if not math.isfinite(numero) or numero != int(numero):
        raise ValueError(f"{campo} deve ser um número inteiro: {texto!r}")
    if numero < 0:
        raise ValueError(f"{campo} não pode ser negativo")
    return int(numero)


@rotas_blueprint.route("/import", methods=["POST"])
def import_data():
    file = request.files.get("file")
    if not file or not file.filename or not file.filename.lower().endswith(".csv"):
        flash("Por favor, selecione um arquivo CSV válido.", "error")
        return redirect(url_for("rotas.index"))

    try:
        texto = file.read().decode("utf-8-sig")
    except UnicodeDecodeError:
        flash("O arquivo não está em UTF-8. Exporte o CSV em UTF-8 e tente de novo.", "error")
        return redirect(url_for("rotas.index"))
    if not texto.strip():
        flash("O arquivo CSV está vazio.", "error")
        return redirect(url_for("rotas.index"))

    # Excel em pt-BR costuma exportar com ';'.
    primeira_linha = texto.splitlines()[0]
    delimitador = ";" if primeira_linha.count(";") > primeira_linha.count(",") else ","
    leitor = csv.DictReader(io.StringIO(texto), delimiter=delimitador)
    colunas = [(c or "").strip().lower() for c in (leitor.fieldnames or [])]
    leitor.fieldnames = colunas
    em_falta = [c for c in COLUNAS_CSV_OBRIGATORIAS if c not in colunas]
    if em_falta:
        flash(
            "Colunas obrigatórias ausentes: "
            + ", ".join(em_falta)
            + ". O CSV deve ter o cabeçalho: nome,quantidade,tipo_animal[,reserva].",
            "error",
        )
        return redirect(url_for("rotas.index"))

    existentes = {
        (a.nome.strip().lower(), a.tipo_animal.strip().lower()): a
        for a in Alimento.query.all()
    }
    criados = atualizados = 0
    erros = []
    for numero_linha, linha in enumerate(leitor, start=2):
        if linha is None or all(not (v or "").strip() for v in linha.values() if v):
            continue
        try:
            nome = (linha.get("nome") or "").strip()
            tipo_animal = (linha.get("tipo_animal") or "").strip()
            if not nome or nome.lower() == "nan":
                raise ValueError("nome em falta")
            if not tipo_animal or tipo_animal.lower() == "nan":
                raise ValueError("tipo_animal em falta")
            if len(nome) > 50:
                raise ValueError("nome com mais de 50 caracteres")
            if len(tipo_animal) > 20:
                raise ValueError("tipo_animal com mais de 20 caracteres")
            quantidade = _parse_inteiro_csv(linha.get("quantidade"), "quantidade")
            reserva_raw = (linha.get("reserva") or "").strip()
            reserva = (
                _parse_inteiro_csv(reserva_raw, "reserva") if reserva_raw else None
            )
        except ValueError as exc:
            erros.append(f"linha {numero_linha}: {exc}")
            continue

        chave = (nome.lower(), tipo_animal.lower())
        if chave in existentes:
            item = existentes[chave]
            item.quantidade = quantidade
            item.reserva = reserva
            atualizados += 1
        else:
            item = Alimento(
                nome=nome, quantidade=quantidade, tipo_animal=tipo_animal, reserva=reserva
            )
            db.session.add(item)
            existentes[chave] = item
            criados += 1

    if criados == 0 and atualizados == 0:
        db.session.rollback()
        detalhe = ("; ".join(erros[:5])) if erros else "nenhuma linha válida"
        flash(f"Nenhum item importado. Erros: {detalhe}", "error")
        return redirect(url_for("rotas.index"))

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        _erro_generico("importar dados")
        return redirect(url_for("rotas.index"))

    mensagem = f"Importação concluída: {criados} item(ns) criado(s), {atualizados} atualizado(s)."
    if erros:
        mensagem += f" {len(erros)} linha(s) ignorada(s): " + "; ".join(erros[:5])
        flash(mensagem, "warning")
    else:
        flash(mensagem, "success")
    return redirect(url_for("rotas.index"))


def _gerar_docx_orcamento(nome_empresa, alimento, quantidade, valor_unitario):
    """O .docx contém exatamente o que a pré-visualização mostra."""
    total = quantidade * valor_unitario
    doc = Document()
    doc.add_heading(f"Orçamento - {nome_empresa}", 0)
    tabela = doc.add_table(rows=1, cols=4)
    tabela.style = "Table Grid"
    for celula, titulo in zip(
        tabela.rows[0].cells, ["Produto", "Quantidade", "Valor unitário", "Total"]
    ):
        celula.text = titulo
    linha = tabela.add_row().cells
    linha[0].text = alimento
    linha[1].text = str(quantidade)
    linha[2].text = f"R$ {valor_unitario:.2f}"
    linha[3].text = f"R$ {total:.2f}"
    doc.add_paragraph(f"Total do orçamento: R$ {total:.2f}")
    output = BytesIO()
    doc.save(output)
    output.seek(0)
    return output


@rotas_blueprint.route("/orcamento", methods=["GET", "POST"])
@rotas_blueprint.route("/gerar_orcamento", methods=["POST"])
def orcamento():
    """Fluxo único: GET mostra o formulário; POST válido gera o .docx."""
    form = OrcamentoForm()
    if form.validate_on_submit():
        try:
            output = _gerar_docx_orcamento(
                form.nome_empresa.data.strip(),
                form.alimento.data.strip(),
                form.quantidade.data,
                form.valor_alimento.data,
            )
        except Exception:
            _erro_generico("gerar orçamento")
            return render_template("orcamento.html", form=form)
        filename = re.sub(r"[^\w\-]", "_", form.nome_empresa.data.strip()) or "empresa"
        return send_file(
            output,
            as_attachment=True,
            download_name=f"orcamento_{filename}.docx",
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    if request.method == "POST":
        flash("Verifique os campos do orçamento e tente novamente.", "error")
    return render_template("orcamento.html", form=form)


@rotas_blueprint.route("/generate_document")
def generate_document():
    """Pedido de reposição: só itens abaixo do estoque mínimo."""
    criticos = [a for a in Alimento.query.order_by(Alimento.nome).all() if a.critico]
    if not criticos:
        flash(
            "Nenhum item abaixo do estoque mínimo; não há reposição a pedir.",
            "warning",
        )
        return redirect(url_for("rotas.index"))
    try:
        document = Document()
        document.add_heading("Pedido de Reposição de Estoque", level=1)
        document.add_paragraph(
            "Itens abaixo do estoque mínimo (reserva definida ou padrão de 10), "
            "com a quantidade a pedir para voltar ao mínimo:"
        )
        tabela = document.add_table(rows=1, cols=5)
        tabela.style = "Table Grid"
        for celula, titulo in zip(
            tabela.rows[0].cells,
            ["Item", "Animal", "Quantidade atual", "Estoque mínimo", "Quantidade a pedir"],
        ):
            celula.text = titulo
        for a in criticos:
            linha = tabela.add_row().cells
            linha[0].text = a.nome
            linha[1].text = a.tipo_animal
            linha[2].text = str(a.quantidade)
            linha[3].text = str(a.estoque_minimo)
            linha[4].text = str(a.quantidade_reposicao)
        output = BytesIO()
        document.save(output)
        output.seek(0)
        return send_file(
            output,
            download_name="pedido_reposicao.docx",
            as_attachment=True,
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    except Exception:
        _erro_generico("gerar pedido de reposição")
        return redirect(url_for("rotas.index"))


@rotas_blueprint.route("/api/alimentos", methods=["GET"])
def obter_alimentos():
    alimentos = Alimento.query.order_by(Alimento.nome).all()
    return jsonify([a.to_dict() for a in alimentos])
