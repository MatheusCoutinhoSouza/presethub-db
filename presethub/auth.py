"""Cadastro, login e logout de usuários (RF01, RN02)."""
from functools import wraps

import psycopg
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from . import db
from .imagens import AVATAR_PADRAO, tipo_imagem

AVATAR_TIPOS_ACEITOS = ("image/png", "image/jpeg", "image/gif", "image/webp")

bp = Blueprint("auth", __name__)


def login_obrigatorio(view):
    """RN02: só usuários autenticados criam, editam ou excluem."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.usuario is None:
            flash("Entre na sua conta para continuar.", "erro")
            return redirect(url_for("auth.login", proximo=request.path))
        return view(*args, **kwargs)

    return wrapper


@bp.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    if request.method == "POST":
        nome = request.form.get("nome_usuario", "").strip()
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")
        bio = request.form.get("bio", "").strip() or None
        arquivo = request.files.get("avatar")
        avatar = arquivo.read() if arquivo and arquivo.filename else AVATAR_PADRAO

        if not nome or not email or len(senha) < 6:
            flash("Preencha nome, e-mail e uma senha com pelo menos 6 caracteres.", "erro")
            return render_template("auth/cadastro.html"), 400
        if bio and len(bio) > 500:
            flash("A bio pode ter no máximo 500 caracteres.", "erro")
            return render_template("auth/cadastro.html"), 400
        if avatar is not AVATAR_PADRAO and tipo_imagem(avatar) not in AVATAR_TIPOS_ACEITOS:
            flash("A foto de perfil deve ser PNG, JPEG, GIF ou WEBP.", "erro")
            return render_template("auth/cadastro.html"), 400
        try:
            novo = db.query_one(
                """INSERT INTO Usuario (nome_usuario, email, senha, avatar, bio)
                   VALUES (%s, %s, %s, %s, %s) RETURNING id""",
                (nome, email, generate_password_hash(senha, method="pbkdf2:sha256"), avatar, bio),
            )
            db.get_conn().commit()
        except psycopg.errors.UniqueViolation:
            db.get_conn().rollback()
            flash("Já existe um usuário com esse nome ou e-mail.", "erro")
            return render_template("auth/cadastro.html"), 400

        session.clear()
        session["uid"] = novo["id"]
        flash(f"Bem-vindo ao PresetHub, {nome}!", "ok")
        return redirect(url_for("presets.catalogo"))
    return render_template("auth/cadastro.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")
        usuario = db.query_one("SELECT id, senha FROM Usuario WHERE email = %s", (email,))
        if usuario is None or not check_password_hash(usuario["senha"], senha):
            flash("E-mail ou senha incorretos.", "erro")
            return render_template("auth/login.html"), 401
        session.clear()
        session["uid"] = usuario["id"]
        proximo = request.args.get("proximo", "")
        if not proximo.startswith("/") or proximo.startswith("//"):
            proximo = url_for("presets.catalogo")
        return redirect(proximo)
    return render_template("auth/login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("presets.catalogo"))
