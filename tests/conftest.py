import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app_factory import create_app  # noqa: E402
from models import Alimento, db  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    # Base SQLite nova num caminho ainda inexistente (clone fresco).
    uri = "sqlite:///" + str(tmp_path / "nova" / "estoque.db")
    aplicacao = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": uri,
            "SECRET_KEY": "test-only",
            "WTF_CSRF_ENABLED": True,
        }
    )
    yield aplicacao
    with aplicacao.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def csrf_token(client, path="/"):
    import re

    html = client.get(path).get_data(as_text=True)
    m = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    assert m, "token CSRF não encontrado na página"
    return m.group(1)


def adicionar(app, nome, quantidade, tipo_animal="Aves", reserva=None):
    with app.app_context():
        item = Alimento(
            nome=nome, quantidade=quantidade, tipo_animal=tipo_animal, reserva=reserva
        )
        db.session.add(item)
        db.session.commit()
        return item.id
