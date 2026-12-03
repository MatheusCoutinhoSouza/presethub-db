-- =====================================================================
-- PresetHub - Script de carga inicial (PostgreSQL)
-- Versão corrigida da seção 8 do documento. Mudanças marcadas com [CORREÇÃO].
-- Senha de todos os usuários de exemplo: presethub123 (guardada como hash).
-- =====================================================================

-- [CORREÇÃO] senha guardada como hash (pbkdf2) em vez de texto puro e coluna bio (opcional)
INSERT INTO Usuario (nome_usuario, email, senha, avatar, bio)
VALUES
('Gabriel',  'gabriel@gmail.com',  'pbkdf2:sha256:1000000$gE2mnRIA9qojKk60$3438e5ef269210c497b22bda90a8d71123a28ed58cab471bdabe3cd85691670e', '\x48656c6c6f20576f726c64', 'Guitarrista de rock e blues.'),
('Calmon',   'calmon@gmail.com',   'pbkdf2:sha256:1000000$wqP9kPfL2KMIkBL6$700fa0989e07e3545aa47309200efb66697c4c7f36314791c37b26c5892c22c4', '\x48656c6c6f20576f726c64', 'Timbres clean e worship.'),
('Matheus',  'matheus@gmail.com',  'pbkdf2:sha256:1000000$MMLbNp8p1M6vyay6$7cecba49d793bfb4b56aa6bd2b6708aaf0ffa0288f94d67aff573e679fb3c18b', '\x48656c6c6f20576f726c64', NULL),
('Nelson',   'nelson@gmail.com',   'pbkdf2:sha256:1000000$Ou0iPVCacRh8F9DU$047853a1fd0c13311d96dcad5a11910b0fcce1f4cbf36a8ef6fb107b2b21a967', '\x48656c6c6f20576f726c64', 'Toco na banda da igreja.'),
('Weverton', 'weverton@gmail.com', 'pbkdf2:sha256:1000000$OlRvvLvHWXECeUfn$db9da9ad7c42e92de67e5b082a141a89809fad24db26a8be781477e897738474', '\x48656c6c6f20576f726c64', NULL);

INSERT INTO ImagemBoard (comprimento, largura, imagem)
VALUES
(45.7, 14.0, '\x48656c6c6f20576f726c64'),
(50.8, 20.3, '\x48656c6c6f20576f726c64'),
(61.0, 31.7, '\x48656c6c6f20576f726c64'),
(83.2, 41.4, '\x48656c6c6f20576f726c64'),
(61.0, 36.8, '\x48656c6c6f20576f726c64');

INSERT INTO Categoria (nome)
VALUES ('Crunch'), ('Vintage'), ('Clean'), ('Wet'), ('Lead');

INSERT INTO TipoParametro (nome)
VALUES ('Ganho'), ('Volume'), ('Feedback'), ('Agudos'), ('Tone');

-- [CORREÇÃO] pedais (Tube Screamer e RV-6) sem arquivo de IR, como diz a seção 5;
-- blocos que não vão para o board continuam sem dimensões (agora permitido)
INSERT INTO ModeloBlocoEfeito (nome, tipo, imagem, comprimento, largura, arquivo_ir)
VALUES
('Tube Screamer', 'PEDAL',        '\x48656c6c6f20576f726c64', 12.4, 7.4, NULL),
('BOSS RV-6',     'PEDAL',        '\x48656c6c6f20576f726c64', 12.9, 7.3, NULL),
('Shure SM57-LC', 'MICROFONE',    '\x48656c6c6f20576f726c64', NULL, NULL, '\x48656c6c6f20576f726c64'),
('Vox AC30',      'AMPLIFICADOR', '\x48656c6c6f20576f726c64', NULL, NULL, NULL),
('4x12" V30',     'GABINETE',     '\x48656c6c6f20576f726c64', NULL, NULL, '\x48656c6c6f20576f726c64');

-- [CORREÇÃO] inclusão da artista Ado (id 6): "Tot Musica" precisa de ao menos um
-- artista (cardinalidade 1,n de Musica em ArtistaMusica)
INSERT INTO Artista (nome)
VALUES ('Arctic Monkeys'), ('Linkin Park'), ('Citizens'), ('Mauro Henrique'), ('Oficina G3'), ('Ado');

-- [CORREÇÃO] preset 3 como NAO_LISTADO, igual à tabela da seção 6
INSERT INTO Preset (nome, visibilidade, id_usuario_criador, id_imagem_board)
VALUES
('American Clean', 'PUBLICO',     2, 1),
('British Crunch', 'PRIVADO',     3, 2),
('Rock',           'NAO_LISTADO', 5, 3),
('Worship',        'PUBLICO',     4, 4),
('Lead',           'PRIVADO',     2, 5);

INSERT INTO Avaliacao (voto, dt_publicacao, id_preset, id_usuario_autor)
VALUES
(TRUE,  '2026-09-01 12:00:00', 1, 4),
(TRUE,  '2026-09-15 12:00:00', 3, 3),
(TRUE,  '2026-09-12 12:00:00', 4, 5),
(FALSE, '2026-09-20 12:00:00', 4, 2),
(FALSE, '2026-09-15 12:00:00', 1, 2);

-- [CORREÇÃO] INSERT de Comentario que faltava; comentário 4 movido do preset 5
-- (PRIVADO, viola RN13) para o preset 4 (PUBLICO)
INSERT INTO Comentario (texto, dt_publicacao, id_comentario_respondido, id_usuario_autor, id_preset)
VALUES
('Esse ficou bom para tocar Guns n'' roses', '2026-09-01 19:30:00', NULL, 4, 3),
('Achei que ficou muito drive',              '2026-09-04 20:10:00', NULL, 3, 1),
('Foi pensado para isso mesmo',              '2026-09-03 08:45:00', 1,    5, 3),
('Um pouquinho mais de delay ficaria top',   '2026-08-30 21:00:00', NULL, 2, 4),
('🤘',                                        '2026-09-04 10:00:00', 3,    1, 3);

INSERT INTO GeneroMusical (nome)
VALUES ('Worship'), ('Rock'), ('Pop'), ('Indie'), ('Progressive');

INSERT INTO Musica (titulo, dt_lancamento)
VALUES
('The Contract',    '2025-06-12'),
('Do I Wanna Know', '2013-06-19'),
('Tot Musica',      '2022-09-10'),
('Herege',          '2020-08-18'),
('Compartilhar',    '2013-04-30');

-- ---------------------------------------------------------------------
-- [CORREÇÃO] A partir daqui: cargas que faltavam no documento
-- ---------------------------------------------------------------------

-- Cadeias de efeitos (pedais têm posição/rotação; demais blocos não)
INSERT INTO BlocoUtilizado (id_preset, id_modelo_bloco, posicao_x, posicao_y, rotacao, ordem)
VALUES
(1, 1,    2,    3,  0, 1),   -- 1: American Clean  > Tube Screamer
(1, 4, NULL, NULL, NULL, 2), -- 2: American Clean  > Vox AC30
(1, 5, NULL, NULL, NULL, 3), -- 3: American Clean  > 4x12" V30
(1, 3, NULL, NULL, NULL, 4), -- 4: American Clean  > SM57 (RN08: mic após gabinete)
(3, 1,    5,   10,  0, 1),   -- 5: Rock            > Tube Screamer
(3, 2,   20,   10,  0, 2),   -- 6: Rock            > BOSS RV-6
(3, 4, NULL, NULL, NULL, 3), -- 7: Rock            > Vox AC30
(4, 2,   10,   15, 90, 1),   -- 8: Worship         > BOSS RV-6 (girado 90°)
(4, 4, NULL, NULL, NULL, 2), -- 9: Worship         > Vox AC30
(4, 5, NULL, NULL, NULL, 3), -- 10: Worship        > 4x12" V30
(4, 3, NULL, NULL, NULL, 4); -- 11: Worship        > SM57

-- Parâmetros aceitos por cada modelo de bloco
INSERT INTO BlocoParametro (id_modelo_bloco, id_parametro)
VALUES
(1, 1), (1, 2), (1, 5),        -- Tube Screamer: Ganho, Volume, Tone
(2, 2), (2, 3), (2, 5),        -- BOSS RV-6: Volume, Feedback, Tone
(3, 2),                        -- SM57: Volume
(4, 1), (4, 2), (4, 4),        -- Vox AC30: Ganho, Volume, Agudos
(5, 2);                        -- 4x12" V30: Volume

-- Valores dos parâmetros em cada bloco utilizado
INSERT INTO ParametroBlocoUtilizado (id_bloco_utilizado, id_parametro, valor_parametro)
VALUES
(1, 1, 4), (1, 2, 8), (1, 5, 7),
(2, 1, 5), (2, 2, 6), (2, 4, 6),
(3, 2, 10),
(4, 2, 7),
(5, 1, 7), (5, 2, 6), (5, 5, 5),
(6, 2, 5), (6, 3, 4), (6, 5, 6),
(7, 1, 8), (7, 2, 7), (7, 4, 5),
(8, 2, 6), (8, 3, 3), (8, 5, 5),
(9, 1, 3), (9, 2, 7), (9, 4, 6),
(10, 2, 9),
(11, 2, 8);

INSERT INTO PresetCategoria (id_preset, id_categoria)
VALUES (1, 3), (2, 1), (2, 2), (3, 1), (4, 3), (4, 4), (5, 5);

INSERT INTO PresetMusica (id_preset, id_musica)
VALUES (1, 2), (3, 1), (3, 2), (4, 5), (5, 4);

INSERT INTO PresetArtista (id_preset, id_artista)
VALUES (1, 1), (3, 2), (4, 3), (4, 4), (5, 5);

INSERT INTO PresetGeneroMusical (id_preset, id_genero_musical)
VALUES (1, 4), (2, 2), (3, 2), (4, 1), (5, 5);

INSERT INTO ArtistaMusica (id_artista, id_musica)
VALUES (2, 1), (1, 2), (6, 3), (5, 4), (4, 5);

INSERT INTO MusicaGeneroMusical (id_musica, id_genero_musical)
VALUES (1, 2), (2, 4), (2, 2), (3, 3), (4, 2), (4, 5), (5, 1);

INSERT INTO ArtistaGeneroMusical (id_artista, id_genero_musical)
VALUES (1, 4), (1, 2), (2, 2), (3, 1), (4, 1), (5, 2), (5, 5), (6, 3);
