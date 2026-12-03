"""Tratamento das imagens guardadas em colunas BYTEA."""

AVATAR_PADRAO = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    b'<rect width="64" height="64" rx="32" fill="#2b2f3a"/>'
    b'<circle cx="32" cy="25" r="11" fill="#9aa3b5"/>'
    b'<path d="M12 54c3-11 11-16 20-16s17 5 20 16" fill="#9aa3b5"/></svg>'
)

_ASSINATURAS = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF8", "image/gif"),
    (b"<svg", "image/svg+xml"),
)


def tipo_imagem(dados):
    """Descobre o tipo da imagem pelos primeiros bytes; None se não for imagem."""
    if dados is None:
        return None
    dados = bytes(dados)
    if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP":
        return "image/webp"
    for assinatura, mime in _ASSINATURAS:
        if dados.startswith(assinatura):
            return mime
    return None


def avatar_para_resposta(dados):
    """Os dados de exemplo da carga não são imagens reais; nesse caso usa o padrão."""
    mime = tipo_imagem(dados)
    if mime is None:
        return AVATAR_PADRAO, "image/svg+xml"
    return bytes(dados), mime
