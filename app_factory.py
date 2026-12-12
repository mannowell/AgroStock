import os
import secrets

from flask import Flask, flash, redirect, url_for
from flask_wtf.csrf import CSRFProtect
from werkzeug.exceptions import RequestEntityTooLarge

from config import Config
from models import db, migrate

csrf = CSRFProtect()


def _ensure_secret_key(app):
    """SECRET_KEY do ambiente ou chave aleatória persistida em instance/.

    Evita o comportamento anterior (chave nova a cada arranque, que
    invalidava sessões e tokens CSRF a cada restart) sem pôr nenhum
    segredo no código.
    """
    if app.config.get("SECRET_KEY"):
        return
    if app.config.get("TESTING"):
        app.config["SECRET_KEY"] = "test-only"
        return
    os.makedirs(app.instance_path, exist_ok=True)
    key_path = os.path.join(app.instance_path, ".secret_key")
    try:
        with open(key_path, encoding="utf-8") as fh:
            key = fh.read().strip()
    except OSError:
        key = ""
    if not key:
        key = secrets.token_hex(32)
        fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(key)
        app.logger.warning(
            "SECRET_KEY não definida; gerada chave local em instance/.secret_key. "
            "Defina SECRET_KEY no ambiente para uso fora desta máquina."
        )
    app.config["SECRET_KEY"] = key


def _ensure_sqlite_dir(app):
    uri = app.config.get("SQLALCHEMY_DATABASE_URI", "")
    if uri.startswith("sqlite:///") and ":memory:" not in uri:
        path = uri[len("sqlite:///"):]
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)


def create_app(config_overrides=None):
    app = Flask(__name__, instance_relative_config=False)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)

    _ensure_secret_key(app)
    _ensure_sqlite_dir(app)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    from routes.rotas import rotas_blueprint

    app.register_blueprint(rotas_blueprint)

    # Arranque num clone fresco: cria a pasta e as tabelas se não existirem.
    # (Flask-Migrate continua disponível para evoluções futuras do esquema.)
    with app.app_context():
        db.create_all()

    @app.errorhandler(RequestEntityTooLarge)
    def ficheiro_demasiado_grande(_erro):
        flash("Arquivo muito grande. O limite de upload é 2 MB.", "error")
        return redirect(url_for("rotas.index"))

    return app
