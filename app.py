import os

from app_factory import create_app

app = create_app()


def _env_bool(name, default=False):
    valor = os.environ.get(name)
    if valor is None:
        return default
    return valor.strip().lower() in {"1", "true", "sim", "yes", "on"}


if __name__ == "__main__":
    # Sem autenticação: por omissão só escuta em 127.0.0.1 (uso local).
    # HOST/PORT/FLASK_DEBUG vêm do ambiente; debug desligado por omissão.
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=_env_bool("FLASK_DEBUG", False),
    )
