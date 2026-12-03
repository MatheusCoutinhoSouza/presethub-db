"""CRUD de presets e da sua cadeia de efeitos (RF02, RF03, RF04, RF05, RF06, RF07,
RF09, RF10, RF19), com as regras RN01-RN10 e RN13."""
from flask import (Blueprint, abort, flash, g, redirect, render_template, request,
                   url_for)

from . import db
from .auth import login_obrigatorio
from .regras import (VISIBILIDADES, RegraVioladaError, aceita_interacao,
                     cadeia_incompleta, pode_ver, validar_alteracao_cadeia,
                     validar_cadeia, validar_pedal_no_board)

bp = Blueprint("presets", __name__)

# Associações N:N do preset: campo do formulário -> (tabela, coluna, tabela de origem)
ASSOCIACOES = {
    "categorias": ("PresetCategoria", "id_categoria", "Categoria"),
    "musicas": ("PresetMusica", "id_musica", "Musica"),
    "artistas": ("PresetArtista", "id_artista", "Artista"),
    "generos": ("PresetGeneroMusical", "id_genero_musical", "GeneroMusical"),
}

VALOR_PADRAO_PARAMETRO = 5


# ---------------------------------------------------------------------------
# Funções auxiliares
# ---------------------------------------------------------------------------

def uid():
    return g.usuario["id"] if g.usuario else None


def carregar_preset(preset_id):
    """Busca o preset e aplica a RN03 (privado só para o criador)."""
    preset = db.query_one(
        """SELECT p.*, u.nome_usuario AS criador,
                  b.comprimento AS board_comprimento, b.largura AS board_largura
             FROM Preset p
             JOIN Usuario u     ON u.id = p.id_usuario_criador
             JOIN ImagemBoard b ON b.id = p.id_imagem_board
            WHERE p.id = %s""",
        (preset_id,),
    )
    if preset is None or not pode_ver(preset, uid()):
        abort(404)
    return preset


def carregar_preset_do_dono(preset_id):
    """RN04: somente o criador pode alterar o preset."""
    preset = carregar_preset(preset_id)
    if preset["id_usuario_criador"] != uid():
        abort(403)
    return preset


def opcoes_formulario():
    return {
        "boards": db.query("SELECT * FROM ImagemBoard ORDER BY comprimento, largura"),
        "categorias": db.query("SELECT id, nome FROM Categoria ORDER BY nome"),
        "musicas": db.query("SELECT id, titulo AS nome FROM Musica ORDER BY titulo"),
        "artistas": db.query("SELECT id, nome FROM Artista ORDER BY nome"),
        "generos": db.query("SELECT id, nome FROM GeneroMusical ORDER BY nome"),
    }


def ids_do_formulario(campo):
    try:
        return sorted({int(v) for v in request.form.getlist(campo) if v})
    except ValueError:
        abort(400)


def blocos_do_preset(preset_id):
    return db.query(
        """SELECT bu.*, m.nome, m.tipo, m.comprimento, m.largura
             FROM BlocoUtilizado bu
             JOIN ModeloBlocoEfeito m ON m.id = bu.id_modelo_bloco
            WHERE bu.id_preset = %s
            ORDER BY bu.ordem""",
        (preset_id,),
    )


def pedais_posicionados(blocos, ignorar_id=None):
    return [b for b in blocos if b["tipo"] == "PEDAL" and b["id"] != ignorar_id]


def ler_inteiro(campo, padrao=None):
    valor = request.form.get(campo, "").strip()
    if valor == "":
        return padrao
    try:
        return int(valor)
    except ValueError:
        raise RegraVioladaError(f"O campo \"{campo}\" deve ser um número inteiro.")


def salvar_associacoes(preset_id):
    for campo, (tabela, coluna, _origem) in ASSOCIACOES.items():
        db.get_conn().execute(f"DELETE FROM {tabela} WHERE id_preset = %s", (preset_id,))
        for item_id in ids_do_formulario(campo):
            db.get_conn().execute(
                f"INSERT INTO {tabela} (id_preset, {coluna}) VALUES (%s, %s)",
                (preset_id, item_id),
            )


def ler_dados_preset():
    nome = request.form.get("nome", "").strip()
    visibilidade = request.form.get("visibilidade", "")
    if not nome or len(nome) > 100:
        raise RegraVioladaError("O nome do preset é obrigatório (até 100 caracteres).")
    if visibilidade not in VISIBILIDADES:
        raise RegraVioladaError("Escolha uma visibilidade válida.")
    board_id = ler_inteiro("id_imagem_board")
    board = db.query_one("SELECT * FROM ImagemBoard WHERE id = %s", (board_id,))
    if board is None:
        raise RegraVioladaError("Escolha um board.")
    return nome, visibilidade, board


def renumerar(preset_id, a_partir_de):
    """Fecha o buraco deixado na ordem da cadeia sem violar UNIQUE(id_preset, ordem)."""
    conn = db.get_conn()
    conn.execute(
        "UPDATE BlocoUtilizado SET ordem = ordem + 1000 WHERE id_preset = %s AND ordem > %s",
        (preset_id, a_partir_de),
    )
    conn.execute(
        "UPDATE BlocoUtilizado SET ordem = ordem - 1001 WHERE id_preset = %s AND ordem > 1000",
        (preset_id,),
    )


# ---------------------------------------------------------------------------
# Catálogo e pesquisa (RF07) - só presets públicos
# ---------------------------------------------------------------------------

@bp.route("/")
def catalogo():
    filtros = {
        "q": request.args.get("q", "").strip(),
        "artista": request.args.get("artista", type=int),
        "musica": request.args.get("musica", type=int),
        "genero": request.args.get("genero", type=int),
        "categoria": request.args.get("categoria", type=int),
        "ordem": request.args.get("ordem", "populares"),
    }
    condicoes, params = ["p.visibilidade = 'PUBLICO'"], []

    if filtros["q"]:
        condicoes.append("p.nome ILIKE %s")
        params.append(f"%{filtros['q']}%")
    if filtros["artista"]:
        # associação direta OU artista de uma música associada ao preset
        condicoes.append(
            """(EXISTS (SELECT 1 FROM PresetArtista pa
                         WHERE pa.id_preset = p.id AND pa.id_artista = %s)
                OR EXISTS (SELECT 1 FROM PresetMusica pm
                             JOIN ArtistaMusica am ON am.id_musica = pm.id_musica
                            WHERE pm.id_preset = p.id AND am.id_artista = %s))"""
        )
        params += [filtros["artista"]] * 2
    if filtros["musica"]:
        condicoes.append(
            "EXISTS (SELECT 1 FROM PresetMusica pm WHERE pm.id_preset = p.id AND pm.id_musica = %s)"
        )
        params.append(filtros["musica"])
    if filtros["genero"]:
        # associação direta OU gênero de uma música associada ao preset
        condicoes.append(
            """(EXISTS (SELECT 1 FROM PresetGeneroMusical pg
                         WHERE pg.id_preset = p.id AND pg.id_genero_musical = %s)
                OR EXISTS (SELECT 1 FROM PresetMusica pm
                             JOIN MusicaGeneroMusical mg ON mg.id_musica = pm.id_musica
                            WHERE pm.id_preset = p.id AND mg.id_genero_musical = %s))"""
        )
        params += [filtros["genero"]] * 2
    if filtros["categoria"]:
        condicoes.append(
            "EXISTS (SELECT 1 FROM PresetCategoria pc WHERE pc.id_preset = p.id AND pc.id_categoria = %s)"
        )
        params.append(filtros["categoria"])

    ordenacao = {
        "populares": "saldo DESC, likes DESC, p.nome",
        "nome": "p.nome",
        "recentes": "p.id DESC",
    }.get(filtros["ordem"], "saldo DESC, likes DESC, p.nome")

    presets = db.query(
        f"""SELECT p.id, p.nome, u.id AS id_criador, u.nome_usuario AS criador,
                   COUNT(a.id) FILTER (WHERE a.voto)     AS likes,
                   COUNT(a.id) FILTER (WHERE NOT a.voto) AS dislikes,
                   COUNT(a.id) FILTER (WHERE a.voto) - COUNT(a.id) FILTER (WHERE NOT a.voto) AS saldo,
                   (SELECT string_agg(c.nome, ', ' ORDER BY c.nome)
                      FROM PresetCategoria pc JOIN Categoria c ON c.id = pc.id_categoria
                     WHERE pc.id_preset = p.id) AS categorias,
                   (SELECT string_agg(gm.nome, ', ' ORDER BY gm.nome)
                      FROM PresetGeneroMusical pg JOIN GeneroMusical gm ON gm.id = pg.id_genero_musical
                     WHERE pg.id_preset = p.id) AS generos,
                   (SELECT string_agg(ar.nome, ', ' ORDER BY ar.nome)
                      FROM PresetArtista pa JOIN Artista ar ON ar.id = pa.id_artista
                     WHERE pa.id_preset = p.id) AS artistas
              FROM Preset p
              JOIN Usuario u        ON u.id = p.id_usuario_criador
              LEFT JOIN Avaliacao a ON a.id_preset = p.id
             WHERE {' AND '.join(condicoes)}
             GROUP BY p.id, u.id
             ORDER BY {ordenacao}""",
        params,
    )
    return render_template("presets/catalogo.html", presets=presets, filtros=filtros,
                           **opcoes_formulario())


# ---------------------------------------------------------------------------
# Visualização (C R U D -> R)
# ---------------------------------------------------------------------------

@bp.route("/presets/<int:preset_id>")
def detalhe(preset_id):
    preset = carregar_preset(preset_id)

    associacoes = {}
    for campo, (tabela, coluna, origem) in ASSOCIACOES.items():
        rotulo = "titulo" if origem == "Musica" else "nome"
        associacoes[campo] = db.query(
            f"""SELECT o.id, o.{rotulo} AS nome FROM {tabela} t
                  JOIN {origem} o ON o.id = t.{coluna}
                 WHERE t.id_preset = %s ORDER BY 2""",
            (preset_id,),
        )

    blocos = blocos_do_preset(preset_id)
    parametros = db.query(
        """SELECT bu.id AS id_bloco, tp.id AS id_parametro, tp.nome, pbu.valor_parametro
             FROM BlocoUtilizado bu
             JOIN BlocoParametro bp ON bp.id_modelo_bloco = bu.id_modelo_bloco
             JOIN TipoParametro tp  ON tp.id = bp.id_parametro
             LEFT JOIN ParametroBlocoUtilizado pbu
                    ON pbu.id_bloco_utilizado = bu.id AND pbu.id_parametro = tp.id
            WHERE bu.id_preset = %s
            ORDER BY tp.nome""",
        (preset_id,),
    )
    for bloco in blocos:
        bloco["parametros"] = [p for p in parametros if p["id_bloco"] == bloco["id"]]

    votos = db.query_one(
        """SELECT COUNT(*) FILTER (WHERE voto)     AS likes,
                  COUNT(*) FILTER (WHERE NOT voto) AS dislikes,
                  BOOL_OR(voto) FILTER (WHERE id_usuario_autor = %s) AS meu_voto,
                  COUNT(*) FILTER (WHERE id_usuario_autor = %s) AS votei
             FROM Avaliacao WHERE id_preset = %s""",
        (uid(), uid(), preset_id),
    )

    comentarios = db.query(
        """SELECT c.*, u.nome_usuario
             FROM Comentario c
             LEFT JOIN Usuario u ON u.id = c.id_usuario_autor
            WHERE c.id_preset = %s
            ORDER BY c.dt_publicacao""",
        (preset_id,),
    )
    for c in comentarios:
        c["respostas"] = [r for r in comentarios if r["id_comentario_respondido"] == c["id"]]
    raizes = [c for c in comentarios if c["id_comentario_respondido"] is None]

    return render_template(
        "presets/detalhe.html",
        preset=preset,
        associacoes=associacoes,
        blocos=blocos,
        incompleta=cadeia_incompleta([b["tipo"] for b in blocos]),
        votos=votos,
        comentarios=raizes,
        interacao=aceita_interacao(preset),
        dono=preset["id_usuario_criador"] == uid(),
        modelos=db.query("SELECT * FROM ModeloBlocoEfeito ORDER BY tipo, nome"),
    )


# ---------------------------------------------------------------------------
# Criação, edição e exclusão (C U D)
# ---------------------------------------------------------------------------

@bp.route("/presets/novo", methods=["GET", "POST"])
@login_obrigatorio
def novo():
    if request.method == "POST":
        try:
            nome, visibilidade, board = ler_dados_preset()
        except RegraVioladaError as erro:
            flash(str(erro), "erro")
            return render_template("presets/form.html", preset=None, selecionados={},
                                   **opcoes_formulario()), 400
        # RN01: todo preset tem um criador (o usuário logado)
        criado = db.query_one(
            """INSERT INTO Preset (nome, visibilidade, id_usuario_criador, id_imagem_board)
               VALUES (%s, %s, %s, %s) RETURNING id""",
            (nome, visibilidade, uid(), board["id"]),
        )
        salvar_associacoes(criado["id"])
        db.get_conn().commit()
        flash("Preset criado! Agora monte a cadeia de efeitos.", "ok")
        return redirect(url_for("presets.detalhe", preset_id=criado["id"]))
    return render_template("presets/form.html", preset=None, selecionados={},
                           **opcoes_formulario())


@bp.route("/presets/<int:preset_id>/editar", methods=["GET", "POST"])
@login_obrigatorio
def editar(preset_id):
    preset = carregar_preset_do_dono(preset_id)
    selecionados = {
        campo: {r[coluna] for r in db.query(
            f"SELECT {coluna} FROM {tabela} WHERE id_preset = %s", (preset_id,))}
        for campo, (tabela, coluna, _o) in ASSOCIACOES.items()
    }
    if request.method == "POST":
        try:
            nome, visibilidade, board = ler_dados_preset()
            # Ao trocar de board, todos os pedais têm de continuar cabendo (RN06)
            pedais = pedais_posicionados(blocos_do_preset(preset_id))
            for i, pedal in enumerate(pedais):
                validar_pedal_no_board(board, pedal, pedais[:i])
        except RegraVioladaError as erro:
            flash(str(erro), "erro")
            return render_template("presets/form.html", preset=preset,
                                   selecionados=selecionados, **opcoes_formulario()), 400
        db.get_conn().execute(
            "UPDATE Preset SET nome = %s, visibilidade = %s, id_imagem_board = %s WHERE id = %s",
            (nome, visibilidade, board["id"], preset_id),
        )
        salvar_associacoes(preset_id)
        db.get_conn().commit()
        flash("Preset atualizado.", "ok")
        return redirect(url_for("presets.detalhe", preset_id=preset_id))
    return render_template("presets/form.html", preset=preset, selecionados=selecionados,
                           **opcoes_formulario())


@bp.route("/presets/<int:preset_id>/excluir", methods=["POST"])
@login_obrigatorio
def excluir(preset_id):
    carregar_preset_do_dono(preset_id)
    # ON DELETE CASCADE remove blocos, valores, associações, comentários e avaliações
    db.get_conn().execute("DELETE FROM Preset WHERE id = %s", (preset_id,))
    db.get_conn().commit()
    flash("Preset excluído.", "ok")
    return redirect(url_for("usuarios.meu_perfil"))


@bp.route("/presets/<int:preset_id>/copiar", methods=["POST"])
@login_obrigatorio
def copiar(preset_id):
    """RF02: copiar gera um novo preset do usuário com a mesma configuração."""
    carregar_preset(preset_id)  # só copia o que pode acessar
    conn = db.get_conn()
    novo_preset = db.query_one(
        """INSERT INTO Preset (nome, visibilidade, id_usuario_criador, id_imagem_board)
           SELECT LEFT(nome, 92) || ' (cópia)', 'PRIVADO', %s, id_imagem_board
             FROM Preset WHERE id = %s
           RETURNING id""",
        (uid(), preset_id),
    )["id"]
    for tabela, coluna, _o in ASSOCIACOES.values():
        conn.execute(
            f"""INSERT INTO {tabela} (id_preset, {coluna})
                SELECT %s, {coluna} FROM {tabela} WHERE id_preset = %s""",
            (novo_preset, preset_id),
        )
    for bloco in blocos_do_preset(preset_id):
        novo_bloco = db.query_one(
            """INSERT INTO BlocoUtilizado
                   (id_preset, id_modelo_bloco, posicao_x, posicao_y, rotacao, ordem)
               VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
            (novo_preset, bloco["id_modelo_bloco"], bloco["posicao_x"], bloco["posicao_y"],
             bloco["rotacao"], bloco["ordem"]),
        )["id"]
        conn.execute(
            """INSERT INTO ParametroBlocoUtilizado (id_bloco_utilizado, id_parametro, valor_parametro)
               SELECT %s, id_parametro, valor_parametro
                 FROM ParametroBlocoUtilizado WHERE id_bloco_utilizado = %s""",
            (novo_bloco, bloco["id"]),
        )
    conn.commit()
    flash("Preset copiado para a sua conta como privado.", "ok")
    return redirect(url_for("presets.detalhe", preset_id=novo_preset))


# ---------------------------------------------------------------------------
# Cadeia de efeitos: blocos utilizados (RF05, RF06, RF10, RN06-RN09)
# ---------------------------------------------------------------------------

def _voltar(preset_id):
    return redirect(url_for("presets.detalhe", preset_id=preset_id) + "#cadeia")


def _posicao_do_formulario(modelo, board, outros_pedais):
    """RN09: só pedais vão para o board; os demais blocos ficam sem posição."""
    if modelo["tipo"] != "PEDAL":
        return None, None, None
    pedal = {
        "posicao_x": ler_inteiro("posicao_x", 0),
        "posicao_y": ler_inteiro("posicao_y", 0),
        "rotacao": ler_inteiro("rotacao", 0),
        "comprimento": modelo["comprimento"],
        "largura": modelo["largura"],
    }
    validar_pedal_no_board(board, pedal, outros_pedais)
    return pedal["posicao_x"], pedal["posicao_y"], pedal["rotacao"]


@bp.route("/presets/<int:preset_id>/blocos", methods=["POST"])
@login_obrigatorio
def adicionar_bloco(preset_id):
    preset = carregar_preset_do_dono(preset_id)
    board = {"comprimento": preset["board_comprimento"], "largura": preset["board_largura"]}
    blocos = blocos_do_preset(preset_id)
    try:
        modelo = db.query_one("SELECT * FROM ModeloBlocoEfeito WHERE id = %s",
                              (ler_inteiro("id_modelo_bloco"),))
        if modelo is None:
            raise RegraVioladaError("Escolha um bloco de efeito do catálogo.")
        x, y, rot = _posicao_do_formulario(modelo, board, pedais_posicionados(blocos))
        # RF06/RN07: o novo bloco entra no fim da cadeia linear (sem ciclos)
        validar_cadeia([b["tipo"] for b in blocos] + [modelo["tipo"]])
    except RegraVioladaError as erro:
        flash(str(erro), "erro")
        return _voltar(preset_id)

    bloco_id = db.query_one(
        """INSERT INTO BlocoUtilizado
               (id_preset, id_modelo_bloco, posicao_x, posicao_y, rotacao, ordem)
           VALUES (%s, %s, %s, %s, %s,
                   (SELECT COALESCE(MAX(ordem), 0) + 1 FROM BlocoUtilizado WHERE id_preset = %s))
           RETURNING id""",
        (preset_id, modelo["id"], x, y, rot, preset_id),
    )["id"]
    # todo bloco utilizado configura os parâmetros aceitos pelo seu modelo
    db.get_conn().execute(
        """INSERT INTO ParametroBlocoUtilizado (id_bloco_utilizado, id_parametro, valor_parametro)
           SELECT %s, id_parametro, %s FROM BlocoParametro WHERE id_modelo_bloco = %s""",
        (bloco_id, VALOR_PADRAO_PARAMETRO, modelo["id"]),
    )
    db.get_conn().commit()
    flash(f"\"{modelo['nome']}\" adicionado à cadeia.", "ok")
    return _voltar(preset_id)


def _bloco_do_preset(preset_id, bloco_id):
    bloco = db.query_one(
        """SELECT bu.*, m.nome, m.tipo, m.comprimento, m.largura
             FROM BlocoUtilizado bu JOIN ModeloBlocoEfeito m ON m.id = bu.id_modelo_bloco
            WHERE bu.id = %s AND bu.id_preset = %s""",
        (bloco_id, preset_id),
    )
    if bloco is None:
        abort(404)
    return bloco


@bp.route("/presets/<int:preset_id>/blocos/<int:bloco_id>/editar", methods=["POST"])
@login_obrigatorio
def editar_bloco(preset_id, bloco_id):
    preset = carregar_preset_do_dono(preset_id)
    bloco = _bloco_do_preset(preset_id, bloco_id)
    board = {"comprimento": preset["board_comprimento"], "largura": preset["board_largura"]}
    conn = db.get_conn()
    try:
        x, y, rot = _posicao_do_formulario(
            bloco, board, pedais_posicionados(blocos_do_preset(preset_id), ignorar_id=bloco_id))
        aceitos = db.query(
            """SELECT tp.id, tp.nome FROM BlocoParametro bp
                 JOIN TipoParametro tp ON tp.id = bp.id_parametro
                WHERE bp.id_modelo_bloco = %s""",
            (bloco["id_modelo_bloco"],),
        )
        valores = {}
        for parametro in aceitos:
            bruto = request.form.get(f"param_{parametro['id']}", "").replace(",", ".").strip()
            try:
                valores[parametro["id"]] = float(bruto)
            except ValueError:
                raise RegraVioladaError(f"Valor inválido para \"{parametro['nome']}\".")
    except RegraVioladaError as erro:
        flash(str(erro), "erro")
        return _voltar(preset_id)

    conn.execute(
        "UPDATE BlocoUtilizado SET posicao_x = %s, posicao_y = %s, rotacao = %s WHERE id = %s",
        (x, y, rot, bloco_id),
    )
    for parametro_id, valor in valores.items():
        conn.execute(
            """INSERT INTO ParametroBlocoUtilizado (id_bloco_utilizado, id_parametro, valor_parametro)
               VALUES (%s, %s, %s)
               ON CONFLICT (id_bloco_utilizado, id_parametro)
               DO UPDATE SET valor_parametro = EXCLUDED.valor_parametro""",
            (bloco_id, parametro_id, valor),
        )
    conn.commit()
    flash(f"\"{bloco['nome']}\" atualizado.", "ok")
    return _voltar(preset_id)


@bp.route("/presets/<int:preset_id>/blocos/<int:bloco_id>/excluir", methods=["POST"])
@login_obrigatorio
def excluir_bloco(preset_id, bloco_id):
    carregar_preset_do_dono(preset_id)
    bloco = _bloco_do_preset(preset_id, bloco_id)
    blocos = blocos_do_preset(preset_id)
    restantes = [b["tipo"] for b in blocos if b["id"] != bloco_id]
    try:
        validar_alteracao_cadeia([b["tipo"] for b in blocos], restantes)
    except RegraVioladaError as erro:
        flash(str(erro), "erro")
        return _voltar(preset_id)
    db.get_conn().execute("DELETE FROM BlocoUtilizado WHERE id = %s", (bloco_id,))
    renumerar(preset_id, bloco["ordem"])
    db.get_conn().commit()
    flash(f"\"{bloco['nome']}\" removido da cadeia.", "ok")
    return _voltar(preset_id)


@bp.route("/presets/<int:preset_id>/blocos/<int:bloco_id>/mover", methods=["POST"])
@login_obrigatorio
def mover_bloco(preset_id, bloco_id):
    carregar_preset_do_dono(preset_id)
    blocos = blocos_do_preset(preset_id)
    posicao = next((i for i, b in enumerate(blocos) if b["id"] == bloco_id), None)
    if posicao is None:
        abort(404)
    destino = posicao - 1 if request.form.get("direcao") == "cima" else posicao + 1
    if not 0 <= destino < len(blocos):
        return _voltar(preset_id)

    nova_ordem = list(blocos)
    nova_ordem[posicao], nova_ordem[destino] = nova_ordem[destino], nova_ordem[posicao]
    try:
        validar_alteracao_cadeia([b["tipo"] for b in blocos], [b["tipo"] for b in nova_ordem])
    except RegraVioladaError as erro:
        flash(str(erro), "erro")
        return _voltar(preset_id)

    a, b = blocos[posicao], blocos[destino]
    conn = db.get_conn()
    # troca as posições passando por um valor temporário (UNIQUE(id_preset, ordem))
    conn.execute("UPDATE BlocoUtilizado SET ordem = %s WHERE id = %s", (10_000, a["id"]))
    conn.execute("UPDATE BlocoUtilizado SET ordem = %s WHERE id = %s", (a["ordem"], b["id"]))
    conn.execute("UPDATE BlocoUtilizado SET ordem = %s WHERE id = %s", (b["ordem"], a["id"]))
    conn.commit()
    return _voltar(preset_id)


# ---------------------------------------------------------------------------
# Avaliações e comentários (RF04, RF19, RN05, RN10, RN12, RN13)
# ---------------------------------------------------------------------------

@bp.route("/presets/<int:preset_id>/avaliar", methods=["POST"])
@login_obrigatorio
def avaliar(preset_id):
    preset = carregar_preset(preset_id)
    if not aceita_interacao(preset):
        abort(403)
    escolha = request.form.get("voto")
    conn = db.get_conn()
    if escolha == "remover":
        conn.execute("DELETE FROM Avaliacao WHERE id_preset = %s AND id_usuario_autor = %s",
                     (preset_id, uid()))
    elif escolha in ("like", "dislike"):
        # RN05: no máximo uma avaliação por usuário; votar de novo troca a opção
        conn.execute(
            """INSERT INTO Avaliacao (voto, dt_publicacao, id_preset, id_usuario_autor)
               VALUES (%s, NOW(), %s, %s)
               ON CONFLICT (id_preset, id_usuario_autor)
               DO UPDATE SET voto = EXCLUDED.voto, dt_publicacao = EXCLUDED.dt_publicacao""",
            (escolha == "like", preset_id, uid()),
        )
    else:
        abort(400)
    conn.commit()
    return redirect(url_for("presets.detalhe", preset_id=preset_id))


@bp.route("/presets/<int:preset_id>/comentarios", methods=["POST"])
@login_obrigatorio
def comentar(preset_id):
    preset = carregar_preset(preset_id)
    if not aceita_interacao(preset):
        abort(403)
    texto = request.form.get("texto", "").strip()
    resposta_a = request.form.get("resposta_a", type=int)
    destino = url_for("presets.detalhe", preset_id=preset_id) + "#comentarios"
    if not texto or len(texto) > 2000:
        flash("O comentário deve ter entre 1 e 2000 caracteres.", "erro")
        return redirect(destino)
    if resposta_a is not None:
        original = db.query_one(
            "SELECT id FROM Comentario WHERE id = %s AND id_preset = %s AND dt_publicacao <= NOW()",
            (resposta_a, preset_id),
        )
        if original is None:  # resposta precisa ser a um comentário anterior do mesmo preset (RN10)
            abort(400)
    db.get_conn().execute(
        """INSERT INTO Comentario (texto, dt_publicacao, id_comentario_respondido,
                                   id_usuario_autor, id_preset)
           VALUES (%s, NOW(), %s, %s, %s)""",
        (texto, resposta_a, uid(), preset_id),
    )
    db.get_conn().commit()
    return redirect(destino)
