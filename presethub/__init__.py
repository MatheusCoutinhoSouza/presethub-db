"""PresetHub - programa de acesso ao banco de dados (Trabalho de BD)."""
import os

from flask import Flask, g, session

from . import db


def create_app(config=None):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "troque-esta-chave")
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # avatar de até 2 MB
    if config:
        app.config.update(config)

    app.teardown_appcontext(db.close_conn)

    @app.before_request
    def carregar_usuario():
        g.usuario = None
        uid = session.get("uid")
        if uid is not None:
            g.usuario = db.query_one(
                "SELECT id, nome_usuario, email, bio FROM Usuario WHERE id = %s", (uid,)
            )
            if g.usuario is None:
                session.clear()

    from .auth import bp as auth_bp
    from .presets import bp as presets_bp
    from .usuarios import bp as usuarios_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(presets_bp)
    app.register_blueprint(usuarios_bp)

    @app.template_filter("visibilidade")
    def nome_visibilidade(valor):
        return {"PUBLICO": "Público", "PRIVADO": "Privado", "NAO_LISTADO": "Não listado"}.get(
            valor, valor
        )

    return app
