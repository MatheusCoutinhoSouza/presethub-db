"""Páginas de perfil (RF20), foto de perfil e exclusão de conta (RN11)."""
from flask import (Blueprint, Response, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash

from . import db
from .auth import login_obrigatorio
from .imagens import avatar_para_resposta

bp = Blueprint("usuarios", __name__)

_PRESETS_DO_USUARIO = """
    SELECT p.id, p.nome, p.visibilidade,
           COUNT(a.id) FILTER (WHERE a.voto)     AS likes,
           COUNT(a.id) FILTER (WHERE NOT a.voto) AS dislikes,
           (SELECT COUNT(*) FROM BlocoUtilizado bu WHERE bu.id_preset = p.id) AS blocos
      FROM Preset p
      LEFT JOIN Avaliacao a ON a.id_preset = p.id
     WHERE p.id_usuario_criador = %s {filtro}
     GROUP BY p.id
     ORDER BY p.nome
"""


def _metricas(usuario_id):
    return db.query_one(
        """SELECT COUNT(DISTINCT p.id) FILTER (WHERE p.visibilidade = 'PUBLICO') AS publicados,
                  COUNT(a.id) FILTER (WHERE a.voto)     AS likes,
                  COUNT(a.id) FILTER (WHERE NOT a.voto) AS dislikes,
                  -- avaliação média: percentual de likes entre as avaliações recebidas
                  ROUND(100.0 * COUNT(a.id) FILTER (WHERE a.voto) / NULLIF(COUNT(a.id), 0)) AS aprovacao
             FROM Preset p
             LEFT JOIN Avaliacao a ON a.id_preset = p.id
            WHERE p.id_usuario_criador = %s""",
        (usuario_id,),
    )


@bp.route("/perfil")
@login_obrigatorio
def meu_perfil():
    presets = db.query(_PRESETS_DO_USUARIO.format(filtro=""), (g.usuario["id"],))
    grupos = {v: [p for p in presets if p["visibilidade"] == v]
              for v in ("PUBLICO", "NAO_LISTADO", "PRIVADO")}
    return render_template("usuarios/meu_perfil.html", grupos=grupos,
                           metricas=_metricas(g.usuario["id"]))


@bp.route("/usuarios/<int:usuario_id>")
def perfil_publico(usuario_id):
    usuario = db.query_one("SELECT id, nome_usuario, bio FROM Usuario WHERE id = %s", (usuario_id,))
    if usuario is None:
        abort(404)
    # a página pública mostra apenas os presets públicos
    presets = db.query(_PRESETS_DO_USUARIO.format(filtro="AND p.visibilidade = 'PUBLICO'"),
                       (usuario_id,))
    return render_template("usuarios/perfil_publico.html", usuario=usuario, presets=presets,
                           metricas=_metricas(usuario_id))


@bp.route("/perfil/bio", methods=["POST"])
@login_obrigatorio
def editar_bio():
    bio = request.form.get("bio", "").strip() or None
    if bio and len(bio) > 500:
        flash("A bio pode ter no máximo 500 caracteres.", "erro")
        return redirect(url_for("usuarios.meu_perfil"))
    db.get_conn().execute("UPDATE Usuario SET bio = %s WHERE id = %s", (bio, g.usuario["id"]))
    db.get_conn().commit()
    flash("Bio atualizada.", "ok")
    return redirect(url_for("usuarios.meu_perfil"))


@bp.route("/usuarios/<int:usuario_id>/avatar")
def avatar(usuario_id):
    linha = db.query_one("SELECT avatar FROM Usuario WHERE id = %s", (usuario_id,))
    if linha is None:
        abort(404)
    dados, mime = avatar_para_resposta(linha["avatar"])
    return Response(dados, mimetype=mime, headers={"Cache-Control": "max-age=300"})


@bp.route("/perfil/excluir", methods=["POST"])
@login_obrigatorio
def excluir_conta():
    """RN11: apaga os dados pessoais; comentários e avaliações ficam anônimos
    (id_usuario_autor vira NULL por causa do ON DELETE SET NULL)."""
    linha = db.query_one("SELECT senha FROM Usuario WHERE id = %s", (g.usuario["id"],))
    if not check_password_hash(linha["senha"], request.form.get("senha", "")):
        flash("Senha incorreta. A conta não foi excluída.", "erro")
        return redirect(url_for("usuarios.meu_perfil"))
    db.get_conn().execute("DELETE FROM Usuario WHERE id = %s", (g.usuario["id"],))
    db.get_conn().commit()
    session.clear()
    flash("Sua conta e seus dados pessoais foram excluídos.", "ok")
    return redirect(url_for("presets.catalogo"))
