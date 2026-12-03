"""Regras de negócio que não dá para expressar só com restrições do banco.

Funções puras (sem acesso ao banco), para ficarem fáceis de testar.
"""

ROTACOES_VALIDAS = (0, 90, 180, 270)
VISIBILIDADES = ("PUBLICO", "NAO_LISTADO", "PRIVADO")


class RegraVioladaError(ValueError):
    """Erro com mensagem amigável, exibida ao usuário."""


def dimensoes_ocupadas(comprimento, largura, rotacao):
    """Retângulo ocupado pelo pedal no board, considerando a rotação."""
    comprimento, largura = float(comprimento), float(largura)
    if rotacao in (90, 270):
        return largura, comprimento
    return comprimento, largura


def validar_pedal_no_board(board, pedal, outros_pedais):
    """RN06: o pedal deve ficar dentro do board e sem sobrepor outros pedais.

    board: dict com comprimento e largura
    pedal / outros_pedais: dicts com posicao_x, posicao_y, rotacao,
                           comprimento e largura (do modelo do bloco)
    """
    if pedal["rotacao"] not in ROTACOES_VALIDAS:
        raise RegraVioladaError("A rotação deve ser 0, 90, 180 ou 270 graus.")
    x, y = pedal["posicao_x"], pedal["posicao_y"]
    if x is None or y is None or x < 0 or y < 0:
        raise RegraVioladaError("Informe a posição (x e y, não negativos) do pedal no board.")

    w, h = dimensoes_ocupadas(pedal["comprimento"], pedal["largura"], pedal["rotacao"])
    if x + w > float(board["comprimento"]) or y + h > float(board["largura"]):
        raise RegraVioladaError(
            f"O pedal ({w:g} × {h:g} cm) não cabe nessa posição: o board tem "
            f"{float(board['comprimento']):g} × {float(board['largura']):g} cm (RN06)."
        )

    for outro in outros_pedais:
        ow, oh = dimensoes_ocupadas(outro["comprimento"], outro["largura"], outro["rotacao"])
        ox, oy = outro["posicao_x"], outro["posicao_y"]
        sobrepoe = x < ox + ow and ox < x + w and y < oy + oh and oy < y + h
        if sobrepoe:
            raise RegraVioladaError(
                f"O pedal sobrepõe o pedal \"{outro['nome']}\" já posicionado no board (RN06)."
            )


def validar_cadeia(tipos):
    """RN08: depois de um GABINETE tem de vir um MICROFONE.

    `tipos` é a lista dos tipos dos blocos na ordem da cadeia. Um gabinete
    como último bloco é aceito enquanto a cadeia está sendo montada (fica
    marcada como incompleta), mas nunca pode ser seguido por outro tipo.
    """
    for atual, proximo in zip(tipos, tipos[1:]):
        if atual == "GABINETE" and proximo != "MICROFONE":
            raise RegraVioladaError(
                "Depois de um gabinete é obrigatório vir um microfone (RN08)."
            )


def cadeia_incompleta(tipos):
    return bool(tipos) and tipos[-1] == "GABINETE"


def validar_alteracao_cadeia(antes, depois):
    """Remover ou reordenar blocos não pode deixar incompleta uma cadeia que
    estava completa (ex.: tirar o microfone que vem depois do gabinete)."""
    validar_cadeia(depois)
    if cadeia_incompleta(depois) and not cadeia_incompleta(antes):
        raise RegraVioladaError(
            "Essa alteração deixaria um gabinete sem microfone depois dele (RN08)."
        )


def pode_ver(preset, usuario_id):
    """RN03: preset privado só pode ser acessado pelo criador."""
    return preset["visibilidade"] != "PRIVADO" or preset["id_usuario_criador"] == usuario_id


def aceita_interacao(preset):
    """RN13: presets privados não podem ser avaliados nem comentados."""
    return preset["visibilidade"] != "PRIVADO"
