import os

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def _database_uri():
    """DATABASE_URL do ambiente ou SQLite local em instance/estoque.db."""
    url = os.environ.get("DATABASE_URL")
    if url:
        # Heroku/alguns provedores ainda usam o esquema antigo.
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        return url
    instance_dir = os.path.join(BASE_DIR, "instance")
    return "sqlite:///" + os.path.join(instance_dir, "estoque.db")


class Config:
    BASE_DIR = BASE_DIR
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Sem SECRET_KEY no ambiente, app_factory gera e persiste uma chave
    # aleatória em instance/.secret_key (nunca versionada). Definir
    # SECRET_KEY no ambiente/.env é o recomendado fora do uso local.
    SECRET_KEY = os.environ.get("SECRET_KEY") or None
    # Limite de upload (CSV): 2 MB por omissão.
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH", 2 * 1024 * 1024))
