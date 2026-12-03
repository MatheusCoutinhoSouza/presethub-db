-- =====================================================================
-- PresetHub - Script de criação do esquema (PostgreSQL)
-- Versão corrigida da seção 7 do documento. Mudanças marcadas com [CORREÇÃO].
-- =====================================================================

DROP TABLE IF EXISTS ParametroBlocoUtilizado, BlocoParametro, ArtistaGeneroMusical,
    MusicaGeneroMusical, ArtistaMusica, PresetGeneroMusical, PresetArtista,
    PresetMusica, PresetCategoria, BlocoUtilizado, Avaliacao, Comentario, Preset,
    TipoParametro, ModeloBlocoEfeito, GeneroMusical, Musica, Artista, Categoria,
    ImagemBoard, Usuario CASCADE;

CREATE TABLE Usuario (
    id            SERIAL PRIMARY KEY,
    nome_usuario  VARCHAR(50)  NOT NULL UNIQUE,
    email         VARCHAR(255) NOT NULL UNIQUE,
    senha         VARCHAR(255) NOT NULL,   -- guarda o hash da senha, nunca o texto puro
    avatar        BYTEA        NOT NULL,
    -- [CORREÇÃO] bio opcional, exibida na página de perfil (protótipo "Meu perfil")
    bio           VARCHAR(500)
);

CREATE TABLE ImagemBoard (
    id           SERIAL PRIMARY KEY,
    -- [CORREÇÃO] INT -> NUMERIC(5,1): as medidas têm casas decimais (ex.: 45.7 cm)
    comprimento  NUMERIC(5,1) NOT NULL CHECK (comprimento > 0),
    largura      NUMERIC(5,1) NOT NULL CHECK (largura > 0),
    imagem       BYTEA NOT NULL
);

CREATE TABLE Categoria (
    id    SERIAL PRIMARY KEY,
    nome  VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE Artista (
    id    SERIAL PRIMARY KEY,
    nome  VARCHAR(150) NOT NULL
);

CREATE TABLE Musica (
    id             SERIAL PRIMARY KEY,
    titulo         VARCHAR(200) NOT NULL,
    dt_lancamento  DATE NOT NULL
);

CREATE TABLE GeneroMusical (
    id    SERIAL PRIMARY KEY,
    nome  VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE ModeloBlocoEfeito (
    id           SERIAL PRIMARY KEY,
    nome         VARCHAR(100) NOT NULL,
    tipo         VARCHAR(15)  NOT NULL
                 CHECK (tipo IN ('PEDAL', 'AMPLIFICADOR', 'GABINETE', 'MICROFONE')),
    imagem       BYTEA        NOT NULL,
    -- [CORREÇÃO] NUMERIC(5,1) e opcionais: só pedais vão para o board,
    -- então só eles precisam obrigatoriamente de dimensões (ver CHECK abaixo)
    comprimento  NUMERIC(5,1) CHECK (comprimento > 0),
    largura      NUMERIC(5,1) CHECK (largura > 0),
    arquivo_ir   BYTEA,       -- opcional
    -- [CORREÇÃO] pedal sempre tem dimensões
    CONSTRAINT ck_pedal_dimensoes
        CHECK (tipo <> 'PEDAL' OR (comprimento IS NOT NULL AND largura IS NOT NULL))
);

CREATE TABLE TipoParametro (
    id    SERIAL PRIMARY KEY,
    nome  VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE Preset (
    id                  SERIAL PRIMARY KEY,
    nome                VARCHAR(100) NOT NULL,
    -- [CORREÇÃO] VARCHAR(10) -> VARCHAR(11) e inclusão de 'NAO_LISTADO'
    visibilidade        VARCHAR(11)  NOT NULL
                        CHECK (visibilidade IN ('PUBLICO', 'PRIVADO', 'NAO_LISTADO')),
    id_usuario_criador  INT NOT NULL REFERENCES Usuario (id)     ON DELETE CASCADE,
    id_imagem_board     INT NOT NULL REFERENCES ImagemBoard (id) ON DELETE RESTRICT
);

CREATE TABLE Comentario (
    id                        SERIAL PRIMARY KEY,
    texto                     VARCHAR   NOT NULL,
    dt_publicacao             TIMESTAMP NOT NULL,
    id_comentario_respondido  INT REFERENCES Comentario (id) ON DELETE CASCADE,  -- opcional
    -- [CORREÇÃO] RN11: autor opcional e ON DELETE SET NULL (comentário fica anônimo)
    id_usuario_autor          INT REFERENCES Usuario (id) ON DELETE SET NULL,
    id_preset                 INT NOT NULL REFERENCES Preset (id) ON DELETE CASCADE,
    CHECK (id_comentario_respondido <> id)
);

CREATE TABLE Avaliacao (
    id                SERIAL PRIMARY KEY,
    voto              BOOLEAN NOT NULL, -- TRUE = LIKE, FALSE = DISLIKE
    dt_publicacao     TIMESTAMP NOT NULL,
    id_preset         INT NOT NULL REFERENCES Preset (id) ON DELETE CASCADE,
    -- [CORREÇÃO] RN11: autor opcional e ON DELETE SET NULL (avaliação fica anônima)
    id_usuario_autor  INT REFERENCES Usuario (id) ON DELETE SET NULL,
    UNIQUE (id_preset, id_usuario_autor) -- um voto por usuário em cada preset
);

CREATE TABLE BlocoUtilizado (
    id               SERIAL PRIMARY KEY,
    id_preset        INT NOT NULL REFERENCES Preset (id)            ON DELETE CASCADE,
    id_modelo_bloco  INT NOT NULL REFERENCES ModeloBlocoEfeito (id) ON DELETE RESTRICT,
    posicao_x        INT CHECK (posicao_x >= 0),   -- opcional (só pedais)
    posicao_y        INT CHECK (posicao_y >= 0),   -- opcional (só pedais)
    rotacao          INT,                          -- opcional (só pedais)
    ordem            INT NOT NULL CHECK (ordem >= 1),
    CONSTRAINT uq_bloco_ordem UNIQUE (id_preset, ordem)
);

-- Tabelas associativas
-- RESTRICT no lado cuja exclusão poderia violar um mínimo (1,n);
-- CASCADE nos demais.

CREATE TABLE PresetCategoria (
    id_preset     INT REFERENCES Preset (id)    ON DELETE CASCADE,
    id_categoria  INT REFERENCES Categoria (id) ON DELETE RESTRICT,
    PRIMARY KEY (id_preset, id_categoria)
);

CREATE TABLE PresetMusica (
    id_preset  INT REFERENCES Preset (id) ON DELETE CASCADE,
    id_musica  INT REFERENCES Musica (id) ON DELETE CASCADE,
    PRIMARY KEY (id_preset, id_musica)
);

CREATE TABLE PresetArtista (
    id_preset   INT REFERENCES Preset (id)  ON DELETE CASCADE,
    id_artista  INT REFERENCES Artista (id) ON DELETE CASCADE,
    PRIMARY KEY (id_preset, id_artista)
);

CREATE TABLE PresetGeneroMusical (
    id_preset          INT REFERENCES Preset (id) ON DELETE CASCADE,
    id_genero_musical  INT REFERENCES GeneroMusical (id) ON DELETE CASCADE,
    PRIMARY KEY (id_preset, id_genero_musical)
);

CREATE TABLE ArtistaMusica (
    id_artista  INT REFERENCES Artista (id) ON DELETE RESTRICT,
    id_musica   INT REFERENCES Musica (id)  ON DELETE CASCADE,
    PRIMARY KEY (id_artista, id_musica)
);

CREATE TABLE MusicaGeneroMusical (
    id_musica          INT REFERENCES Musica (id) ON DELETE CASCADE,
    id_genero_musical  INT REFERENCES GeneroMusical (id) ON DELETE RESTRICT,
    PRIMARY KEY (id_musica, id_genero_musical)
);

CREATE TABLE ArtistaGeneroMusical (
    id_artista         INT REFERENCES Artista (id) ON DELETE CASCADE,
    id_genero_musical  INT REFERENCES GeneroMusical (id) ON DELETE RESTRICT,
    PRIMARY KEY (id_artista, id_genero_musical)
);

CREATE TABLE BlocoParametro (
    id_modelo_bloco  INT REFERENCES ModeloBlocoEfeito (id) ON DELETE CASCADE,
    id_parametro     INT REFERENCES TipoParametro (id) ON DELETE RESTRICT,
    PRIMARY KEY (id_modelo_bloco, id_parametro)
);

CREATE TABLE ParametroBlocoUtilizado (
    id_bloco_utilizado  INT REFERENCES BlocoUtilizado (id) ON DELETE CASCADE,
    id_parametro        INT REFERENCES TipoParametro (id) ON DELETE RESTRICT,
    valor_parametro     FLOAT NOT NULL,  -- booleano = 0/1; opção = índice da opção
    PRIMARY KEY (id_bloco_utilizado, id_parametro)
);
