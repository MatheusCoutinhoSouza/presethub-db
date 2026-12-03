"""Testes de ponta a ponta contra um PostgreSQL de verdade.

Rode com:  TEST_DATABASE_URL=postgresql://... pytest
(o banco indicado é APAGADO e recriado a cada teste)
"""
import os
import re

import psycopg
import pytest

from init_db import inicializar
from presethub import create_app
from presethub.regras import RegraVioladaError, validar_cadeia, validar_pedal_no_board

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="defina TEST_DATABASE_URL")
SENHA = "presethub123"
# ids da carga inicial
CALMON, MATHEUS, NELSON, WEVERTON = 2, 3, 4, 5


@pytest.fixture
def client():
    inicializar(URL)
    os.environ["DATABASE_URL"] = URL
    app = create_app({"TESTING": True})
    return app.test_client()


def sql(consulta, params=None):
    with psycopg.connect(URL) as conn:
        cur = conn.execute(consulta, params)
        return cur.fetchall() if cur.description else None


def entrar(client, email):
    r = client.post("/login", data={"email": email, "senha": SENHA})
    assert r.status_code == 302


def novo_preset(client, **extra):
    dados = {"nome": "Teste", "visibilidade": "PUBLICO", "id_imagem_board": "1", **extra}
    r = client.post("/presets/novo", data=dados)
    assert r.status_code == 302, r.data
    return int(re.search(r"/presets/(\d+)", r.headers["Location"]).group(1))


# --- regras puras -----------------------------------------------------------

def test_regra_pedal_fora_do_board():
    board = {"comprimento": 20, "largura": 10}
    pedal = {"posicao_x": 10, "posicao_y": 0, "rotacao": 0, "comprimento": 12.4, "largura": 7.4}
    with pytest.raises(RegraVioladaError):
        validar_pedal_no_board(board, pedal, [])


def test_regra_rotacao_troca_dimensoes():
    board = {"comprimento": 10, "largura": 14}
    pedal = {"posicao_x": 0, "posicao_y": 0, "rotacao": 90, "comprimento": 12.4, "largura": 7.4}
    validar_pedal_no_board(board, pedal, [])  # 7.4 x 12.4 cabe em 10 x 14


def test_regra_gabinete_seguido_de_microfone():
    validar_cadeia(["PEDAL", "GABINETE", "MICROFONE"])
    validar_cadeia(["PEDAL", "GABINETE"])  # incompleta, mas permitida
    with pytest.raises(RegraVioladaError):
        validar_cadeia(["GABINETE", "PEDAL"])


# --- leitura / visibilidade -------------------------------------------------

def test_catalogo_mostra_so_publicos(client):
    html = client.get("/").get_data(as_text=True)
    assert "American Clean" in html and "Worship" in html
    assert "British Crunch" not in html  # privado
    assert "Rock</a>" not in html        # não listado


def test_nao_listado_acessivel_pelo_link(client):
    assert client.get("/presets/3").status_code == 200


def test_privado_so_para_o_criador(client):
    assert client.get("/presets/2").status_code == 404
    entrar(client, "calmon@gmail.com")
    assert client.get("/presets/2").status_code == 404
    entrar(client, "matheus@gmail.com")
    assert client.get("/presets/2").status_code == 200


def test_busca_por_artista_inclui_artista_da_musica(client):
    # tira a associação direta; o preset continua aparecendo pela música
    sql("DELETE FROM PresetArtista WHERE id_preset = 1")
    html = client.get("/?artista=1").get_data(as_text=True)  # Arctic Monkeys
    assert "American Clean" in html  # via música "Do I Wanna Know"


def test_busca_por_genero_e_categoria(client):
    html = client.get("/?genero=1&categoria=3").get_data(as_text=True)  # Worship + Clean
    assert "Worship" in html and "American Clean" not in html


# --- CRUD -------------------------------------------------------------------

def test_criar_editar_excluir_preset(client):
    assert client.get("/presets/novo").status_code == 302  # RN02: precisa de login
    entrar(client, "gabriel@gmail.com")
    pid = novo_preset(client, nome="Meu Clean", categorias=["3"], artistas=["2"])
    assert sql("SELECT id_usuario_criador FROM Preset WHERE id = %s", (pid,))[0][0] == 1
    assert sql("SELECT id_categoria FROM PresetCategoria WHERE id_preset = %s", (pid,)) == [(3,)]

    r = client.post(f"/presets/{pid}/editar", data={
        "nome": "Meu Clean v2", "visibilidade": "NAO_LISTADO", "id_imagem_board": "2",
        "categorias": ["3", "4"]})
    assert r.status_code == 302
    assert sql("SELECT nome, visibilidade FROM Preset WHERE id = %s", (pid,)) == [("Meu Clean v2", "NAO_LISTADO")]
    assert sql("SELECT COUNT(*) FROM PresetArtista WHERE id_preset = %s", (pid,))[0][0] == 0

    assert client.post(f"/presets/{pid}/excluir").status_code == 302
    assert sql("SELECT COUNT(*) FROM Preset WHERE id = %s", (pid,))[0][0] == 0


def test_so_criador_altera(client):  # RN04
    entrar(client, "gabriel@gmail.com")
    assert client.post("/presets/1/editar", data={"nome": "x", "visibilidade": "PUBLICO",
                                                 "id_imagem_board": "1"}).status_code == 403
    assert client.post("/presets/1/excluir").status_code == 403


def test_copiar_preset(client):
    entrar(client, "gabriel@gmail.com")
    r = client.post("/presets/4/copiar")
    novo = int(re.search(r"/presets/(\d+)", r.headers["Location"]).group(1))
    assert sql("SELECT nome, visibilidade, id_usuario_criador FROM Preset WHERE id = %s",
               (novo,)) == [("Worship (cópia)", "PRIVADO", 1)]
    assert sql("SELECT COUNT(*) FROM BlocoUtilizado WHERE id_preset = %s", (novo,))[0][0] == 4
    assert sql("""SELECT COUNT(*) FROM ParametroBlocoUtilizado p JOIN BlocoUtilizado b
                  ON b.id = p.id_bloco_utilizado WHERE b.id_preset = %s""", (novo,))[0][0] == 8


# --- cadeia de efeitos ------------------------------------------------------

def test_adicionar_pedal_valida_board(client):
    entrar(client, "gabriel@gmail.com")
    pid = novo_preset(client)  # board 1: 45.7 x 14.0
    client.post(f"/presets/{pid}/blocos", data={"id_modelo_bloco": "1", "posicao_x": "40", "posicao_y": "0", "rotacao": "0"})
    assert sql("SELECT COUNT(*) FROM BlocoUtilizado WHERE id_preset = %s", (pid,))[0][0] == 0  # não cabe
    client.post(f"/presets/{pid}/blocos", data={"id_modelo_bloco": "1", "posicao_x": "0", "posicao_y": "0", "rotacao": "0"})
    client.post(f"/presets/{pid}/blocos", data={"id_modelo_bloco": "2", "posicao_x": "5", "posicao_y": "2", "rotacao": "0"})
    assert sql("SELECT COUNT(*) FROM BlocoUtilizado WHERE id_preset = %s", (pid,))[0][0] == 1  # sobreposição
    client.post(f"/presets/{pid}/blocos", data={"id_modelo_bloco": "2", "posicao_x": "20", "posicao_y": "2", "rotacao": "0"})
    linhas = sql("SELECT ordem, id_modelo_bloco FROM BlocoUtilizado WHERE id_preset = %s ORDER BY ordem", (pid,))
    assert linhas == [(1, 1), (2, 2)]
    # parâmetros aceitos criados com valor padrão
    assert sql("""SELECT COUNT(*) FROM ParametroBlocoUtilizado p JOIN BlocoUtilizado b
                  ON b.id = p.id_bloco_utilizado WHERE b.id_preset = %s""", (pid,))[0][0] == 6


def test_amplificador_fica_sem_posicao(client):  # RN09
    entrar(client, "gabriel@gmail.com")
    pid = novo_preset(client)
    client.post(f"/presets/{pid}/blocos", data={"id_modelo_bloco": "4", "posicao_x": "3", "posicao_y": "3"})
    assert sql("SELECT posicao_x, posicao_y, rotacao FROM BlocoUtilizado WHERE id_preset = %s",
               (pid,)) == [(None, None, None)]


def test_gabinete_exige_microfone(client):  # RN08
    entrar(client, "gabriel@gmail.com")
    pid = novo_preset(client)
    for modelo in ("4", "5"):
        client.post(f"/presets/{pid}/blocos", data={"id_modelo_bloco": modelo})
    client.post(f"/presets/{pid}/blocos", data={"id_modelo_bloco": "4"})  # amp depois do gabinete
    assert sql("SELECT COUNT(*) FROM BlocoUtilizado WHERE id_preset = %s", (pid,))[0][0] == 2
    client.post(f"/presets/{pid}/blocos", data={"id_modelo_bloco": "3"})  # microfone: ok
    assert sql("SELECT COUNT(*) FROM BlocoUtilizado WHERE id_preset = %s", (pid,))[0][0] == 3


def test_remover_e_mover_blocos(client):
    entrar(client, "calmon@gmail.com")
    # preset 1: TS(1) AC30(2) 4x12(3) SM57(4)
    client.post("/presets/1/blocos/4/excluir")  # tirar o mic deixaria o gabinete sem mic: bloqueado
    assert sql("SELECT COUNT(*) FROM BlocoUtilizado WHERE id_preset = 1")[0][0] == 4
    client.post("/presets/1/blocos/2/excluir")  # tirar o amplificador: ok, ordem é refeita
    assert sql("SELECT id, ordem FROM BlocoUtilizado WHERE id_preset = 1 ORDER BY ordem") == [(1, 1), (3, 2), (4, 3)]
    # subir o gabinete o colocaria antes de um pedal (RN08): fica como está
    client.post("/presets/1/blocos/3/mover", data={"direcao": "cima"})
    assert sql("SELECT id FROM BlocoUtilizado WHERE id_preset = 1 ORDER BY ordem") == [(1,), (3,), (4,)]


def test_mover_respeita_rn08(client):
    entrar(client, "calmon@gmail.com")
    client.post("/presets/1/blocos/4/mover", data={"direcao": "cima"})  # mic antes do gabinete
    assert sql("SELECT id FROM BlocoUtilizado WHERE id_preset = 1 ORDER BY ordem") == [(1,), (2,), (3,), (4,)]
    client.post("/presets/1/blocos/2/mover", data={"direcao": "cima"})  # amp antes do pedal
    assert sql("SELECT id FROM BlocoUtilizado WHERE id_preset = 1 ORDER BY ordem") == [(2,), (1,), (3,), (4,)]


def test_editar_parametros(client):
    entrar(client, "calmon@gmail.com")
    client.post("/presets/1/blocos/1/editar", data={"param_1": "9", "param_2": "3,5", "param_5": "1",
                                                     "posicao_x": "30", "posicao_y": "5", "rotacao": "0"})
    assert sql("SELECT id_parametro, valor_parametro FROM ParametroBlocoUtilizado WHERE id_bloco_utilizado = 1 ORDER BY 1") \
        == [(1, 9.0), (2, 3.5), (5, 1.0)]
    assert sql("SELECT posicao_x FROM BlocoUtilizado WHERE id = 1") == [(30,)]


# --- avaliações e comentários ----------------------------------------------

def test_avaliacao_unica_e_alteravel(client):  # RN05
    entrar(client, "gabriel@gmail.com")
    client.post("/presets/4/avaliar", data={"voto": "like"})
    client.post("/presets/4/avaliar", data={"voto": "dislike"})
    assert sql("SELECT voto FROM Avaliacao WHERE id_preset = 4 AND id_usuario_autor = 1") == [(False,)]
    client.post("/presets/4/avaliar", data={"voto": "remover"})
    assert sql("SELECT COUNT(*) FROM Avaliacao WHERE id_preset = 4 AND id_usuario_autor = 1")[0][0] == 0


def test_privado_nao_recebe_interacao(client):  # RN13
    entrar(client, "calmon@gmail.com")
    assert client.post("/presets/5/avaliar", data={"voto": "like"}).status_code == 403
    assert client.post("/presets/5/comentarios", data={"texto": "oi"}).status_code == 403


def test_comentar_e_responder(client):
    entrar(client, "gabriel@gmail.com")
    client.post("/presets/3/comentarios", data={"texto": "Muito bom", "resposta_a": "1"})
    assert sql("SELECT id_comentario_respondido FROM Comentario WHERE texto = 'Muito bom'") == [(1,)]
    # responder comentário de outro preset não é permitido
    assert client.post("/presets/1/comentarios", data={"texto": "x", "resposta_a": "1"}).status_code == 400


def test_excluir_conta_anonimiza(client):  # RN11
    entrar(client, "nelson@gmail.com")
    client.post("/perfil/excluir", data={"senha": SENHA})
    assert sql("SELECT COUNT(*) FROM Usuario WHERE id = %s", (NELSON,))[0][0] == 0
    assert sql("SELECT id_usuario_autor FROM Comentario WHERE id = 1") == [(None,)]
    assert sql("SELECT id_usuario_autor FROM Avaliacao WHERE id = 1") == [(None,)]
    assert sql("SELECT COUNT(*) FROM Preset WHERE id = 4")[0][0] == 0  # presets dele somem
    assert "Usuário anônimo" in client.get("/presets/3").get_data(as_text=True)


def test_cadastro_e_perfis(client):
    r = client.post("/cadastro", data={"nome_usuario": "ana", "email": "ana@x.com", "senha": "123456",
                                       "bio": "Baixista"})
    assert r.status_code == 302
    assert sql("SELECT bio FROM Usuario WHERE nome_usuario = 'ana'") == [("Baixista",)]
    client.post("/perfil/bio", data={"bio": "Baixista de jazz"})
    assert "Baixista de jazz" in client.get("/perfil").get_data(as_text=True)
    assert client.get("/perfil").status_code == 200
    html = client.get("/usuarios/2").get_data(as_text=True)
    assert "Timbres clean e worship." in html and "avaliação média" in html
    assert client.get("/usuarios/2/avatar").mimetype == "image/svg+xml"
    r = client.post("/cadastro", data={"nome_usuario": "ana", "email": "outra@x.com", "senha": "123456"})
    assert r.status_code == 400  # nome repetido
