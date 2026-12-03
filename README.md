# PresetHub — Programa com acesso ao banco de dados

Programa da **seção 10 do Trabalho Prático de Banco de Dados (PresetHub)**.
É uma aplicação web em **Python + Flask** que acessa o banco **PostgreSQL** do
projeto com SQL escrito à mão (sem ORM), usando a biblioteca **psycopg 3**.

O foco é o **CRUD de Presets** (RF02, RF03 e RF09), com a montagem da cadeia de efeitos e
as interações da comunidade:

| Funcionalidade | Requisitos / regras |
|---|---|
| Cadastro, login e logout de usuários (senha guardada como hash) | RF01, RN02 |
| **Criar, ver, editar e excluir presets**, escolhendo visibilidade (público, não listado, privado), board, categorias, músicas, artistas e gêneros | RF02, RF03, RF09, RN01, RN03, RN04 |
| Copiar um preset acessível (gera um preset privado do usuário, com blocos e parâmetros) | RF02 |
| Catálogo com busca por nome, artista, música, gênero e categoria, ordenado por avaliação; a busca por artista/gênero também acha os presets pelas **músicas** associadas | RF07 |
| Cadeia de efeitos: adicionar, remover, reordenar blocos e ajustar parâmetros; menu de blocos agrupado por tipo e com pesquisa por nome | RF06, RF10, RN07, RN08 |
| Board visual: pedais com posição e rotação, validados para ficarem dentro do board e sem sobreposição; só pedais vão para o board | RF05, RN06, RN09 |
| Like/dislike (um por usuário, pode trocar ou remover) e comentários com respostas; presets privados não recebem nenhum dos dois | RF04, RF19, RN05, RN10, RN12, RN13 |
| Perfil próprio (bio editável, presets separados por visibilidade, métricas e avaliação média), perfil público e exclusão de conta com anonimização de comentários e avaliações | RF01, RF20, RN11 |

## Estrutura

```
sql/01_schema.sql      script de criação do esquema (seção 7, versão corrigida)
sql/02_carga.sql       script de carga inicial (seção 8, versão corrigida)
init_db.py             apaga, recria e carrega o banco
app.py                 ponto de entrada da aplicação
presethub/
  db.py                conexão e funções de consulta
  regras.py            regras de negócio validadas na aplicação (RN06, RN08, RN03, RN13)
  auth.py              cadastro e login
  presets.py           CRUD de presets, cadeia de efeitos, avaliações e comentários
  usuarios.py          perfis, avatar e exclusão de conta
  templates/, static/  telas (Jinja2 + CSS)
tests/                 testes automatizados (pytest) contra um PostgreSQL real
```

## Como rodar

Pré-requisitos: **Python 3.10+** e **PostgreSQL 14+**. Se tiver Docker, ele pode subir o banco para você.

```bash
# 1. Baixe o projeto
git clone https://github.com/MatheusCoutinhoSouza/presethub-db.git
cd presethub-db

# 2. Crie um ambiente virtual e instale as dependências
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Suba um PostgreSQL. Opção A, com Docker:
docker compose up -d
#    Opção B, com um PostgreSQL já instalado: crie um banco vazio
#    createdb presethub

# 4. Informe onde está o banco (o valor abaixo é o padrão do docker-compose)
export DATABASE_URL="postgresql://postgres:postgres@localhost:5432/presethub"
#    Windows (PowerShell): $env:DATABASE_URL="postgresql://postgres:postgres@localhost:5432/presethub"

# 5. Crie as tabelas e carregue os dados iniciais
python init_db.py

# 6. Rode a aplicação
python app.py
```

Abra **http://127.0.0.1:5000**. Os usuários da carga inicial entram com o próprio
e-mail e a senha **`presethub123`**. Por exemplo, `calmon@gmail.com` é o dono dos presets
"American Clean" e "Lead", e `nelson@gmail.com` é o dono do "Worship".

> `init_db.py` apaga e recria todas as tabelas. Rode de novo sempre que quiser voltar aos dados iniciais.

Também dá para rodar só os scripts SQL, sem a aplicação:

```bash
psql "$DATABASE_URL" -f sql/01_schema.sql -f sql/02_carga.sql
```

## Testes

Os testes usam um banco **separado**, que é apagado a cada teste:

```bash
createdb presethub_test     # ou crie pelo pgAdmin
export TEST_DATABASE_URL="postgresql://postgres:postgres@localhost:5432/presethub_test"
pytest
```

## Correções em relação ao documento

Os scripts em `sql/` são as versões corrigidas das seções 7 e 8 do relatório. As mudanças
estão marcadas com `[CORREÇÃO]` nos arquivos e explicadas na aba
**"Correções e Programa"** do documento do trabalho. Em resumo:

- `NAO_LISTADO` passa a ser aceito em `Preset.visibilidade` (e a coluna cresceu para 11 caracteres);
- as medidas de board e de blocos viraram `NUMERIC(5,1)`, e só pedais são obrigados a ter dimensões. Antes a carga quebrava;
- o autor de comentários e avaliações virou `ON DELETE SET NULL` (anonimização da RN11);
- a carga passou a incluir comentários, blocos utilizados, parâmetros e todas as tabelas associativas;
- o comentário que estava num preset privado (violando a RN13) foi movido para um preset público;
- `Usuario` ganhou a coluna opcional `bio`, que aparece no protótipo "Meu perfil".
