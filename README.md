# Sistema de Recomendação de Filmes

[![CI](https://github.com/olucaszaquila/movie-recommendations/actions/workflows/ci.yml/badge.svg)](https://github.com/olucaszaquila/movie-recommendations/actions/workflows/ci.yml)

API em **Python + FastAPI + PostgreSQL** que recomenda filmes a partir do histórico de
visualização e das avaliações de cada usuário, levando em conta **gêneros, diretores e atores
favoritos**. O recomendador é **híbrido** (conteúdo + filtragem colaborativa item-item +
popularidade), explica cada recomendação e foi ajustado com uma **avaliação offline**.

- Catálogo real: **4.803 filmes** do dataset TMDB 5000, com gêneros, diretores e elenco.
- 500 usuários sintéticos com gostos coerentes, para haver histórico desde o primeiro acesso.
- Recomendações em ~20 ms por requisição, com modelo pré-calculado e cache por usuário.
- Documentação interativa (Swagger) em `/docs`, 64 testes automatizados e CI no GitHub Actions.

## Sumário

- [Como rodar](#como-rodar)
- [Endpoints](#endpoints)
- [Como a recomendação funciona](#como-a-recomendação-funciona)
- [Avaliação offline](#avaliação-offline)
- [Dados](#dados)
- [Arquitetura](#arquitetura)

## Como rodar

### Pré-requisitos

Só o [Docker](https://docs.docker.com/get-docker/) com Docker Compose. Não é preciso baixar
nenhum dataset: o repositório já traz uma **versão reduzida dos dados** (veja abaixo).

### Dados: versão reduzida (padrão) ou completa (opcional)

O catálogo vem do [TMDB 5000 Movie Dataset](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata),
cujos CSVs originais têm 45 MB e exigem uma conta no Kaggle para baixar. Por isso há duas fontes,
e o seed escolhe sozinho:

| Fonte | Onde | Quando é usada |
|---|---|---|
| **Completa** (CSVs originais do Kaggle) | `data/tmdb_5000_movies.csv` e `data/tmdb_5000_credits.csv` (não versionados) | Sempre que os dois arquivos estiverem em `data/` |
| **Reduzida** (versionada, 1,3 MB) | `data/tmdb_5000_reduzido.json.gz` | Quando os CSVs não estão lá: é o caso padrão logo após o clone |

A versão reduzida é gerada a partir dos CSVs e guarda **todos os 4.803 filmes**, só com os
campos que a aplicação usa (título, sinopse, data, duração, nota, gêneros, diretores e elenco
principal). O resultado é o mesmo nas duas fontes: mesmo banco, mesmos usuários sintéticos,
mesmas recomendações. A versão completa só é útil para regenerar o arquivo reduzido
(`python -m app.seed.tmdb`, que também confere se os dois batem) ou para evoluir o projeto
com campos que ainda não usamos, como palavras-chave.

Para usar a versão completa: baixe os CSVs, coloque-os em `data/` e popule o banco do zero
(`docker compose down -v` antes de subir de novo, porque o seed não roda se o banco já tem dados).
O log da API mostra qual fonte foi usada.

### Passo a passo

1. Clone o repositório:

   ```bash
   git clone https://github.com/olucaszaquila/movie-recommendations.git
   cd movie-recommendations
   ```

2. Suba tudo com um comando:

   ```bash
   docker compose up --build
   ```

   Na primeira execução o container da API aplica as migrations, popula o banco (~15 s) e
   constrói o modelo de recomendação. Está pronto quando aparecer
   `Uvicorn running on http://0.0.0.0:8000`. Nas execuções seguintes o seed é ignorado.

3. Abra a documentação interativa em **http://localhost:8000/docs** (ou `/redoc`).

Para parar: `docker compose down`. Para apagar o banco e recomeçar do zero: `docker compose down -v`.

### Configuração

Os valores padrão funcionam sem nenhum ajuste. Para mudar algo, copie `.env.example` para `.env`:

| Variável | Padrão | Para quê |
|---|---|---|
| `POSTGRES_PORT` | `5432` | Porta do Postgres na sua máquina |
| `API_PORT` | `8000` | Porta da API na sua máquina |
| `SEED_ON_STARTUP` | `true` | Popula o banco na inicialização, se estiver vazio |
| `SEED_USUARIOS` / `SEED_RANDOM` | `500` / `42` | Quantidade de usuários sintéticos e semente (reprodutível) |
| `MODELO_INTERVALO_ATUALIZACAO_S` | `300` | De quanto em quanto tempo o modelo é reconstruído, se houver dados novos |
| `CACHE_RECOMENDACOES_TTL_S` | `300` | Validade do cache de recomendações |

### Rodando a API fora do Docker (desenvolvimento)

Com Python 3.12+ e o Postgres do compose no ar (`docker compose up -d db`):

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
cp .env.example .env               # ajuste DATABASE_URL se mudar a porta do banco
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

### Testes e qualidade

```bash
pytest                 # 64 testes: unitários + integração
ruff check . && ruff format --check .
mypy app tests         # modo strict
python -m app.recommender.avaliacao_offline   # métricas do recomendador
```

Os testes de integração criam um banco temporário (`<banco>_test`) no Postgres do
`DATABASE_URL`, aplicam as migrations e o removem no final. Sem Postgres disponível eles são
pulados (no CI, falham). O CI roda lint, tipos, todos os testes e o build da imagem a cada push.

## Endpoints

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/filmes` | Lista o catálogo, paginado, com filtros `genero`, `busca` (título) e `ano` e `ordenar_por` |
| `GET` | `/filmes/{filme_id}` | Detalhes do filme: sinopse, diretores, elenco principal |
| `GET` | `/filmes/{usuario_id}/recomendacoes` | **Recomendações personalizadas** (`limite`, `genero`) |
| `GET` | `/generos` | Gêneros disponíveis |
| `GET` `POST` | `/usuarios` | Lista e cadastra usuários |
| `GET` | `/usuarios/{usuario_id}` | Dados do usuário e totais de avaliações e visualizações |
| `GET` | `/usuarios/{usuario_id}/perfil` | Gêneros, diretores e atores favoritos inferidos do histórico |
| `GET` | `/usuarios/{usuario_id}/avaliacoes` | Avaliações do usuário |
| `PUT` `DELETE` | `/usuarios/{usuario_id}/avaliacoes/{filme_id}` | Avalia (1 a 5 estrelas) ou remove a avaliação |
| `GET` | `/usuarios/{usuario_id}/visualizacoes` | Filmes assistidos |
| `PUT` | `/usuarios/{usuario_id}/visualizacoes/{filme_id}` | Registra que o usuário assistiu ao filme |
| `GET` | `/health` | Saúde da API e do banco |

Listas são paginadas com `pagina` (a partir de 1) e `tamanho` (até 100). Erros de negócio
retornam `{"detail": "mensagem"}` com 404, 409 ou 422. A referência completa, com exemplos e
schemas, está no Swagger (`/docs`).

### Exemplo de uso

```bash
# Cria um usuário (sem histórico, ele recebe recomendações por popularidade)
curl -X POST localhost:8000/usuarios -H "Content-Type: application/json" \
     -d '{"nome": "Ana", "email": "ana@exemplo.com"}'

# Avalia três filmes do Christopher Nolan (IDs do TMDB)
curl -X PUT localhost:8000/usuarios/501/avaliacoes/155    -H "Content-Type: application/json" -d '{"nota": 5}'
curl -X PUT localhost:8000/usuarios/501/avaliacoes/27205  -H "Content-Type: application/json" -d '{"nota": 5}'
curl -X PUT localhost:8000/usuarios/501/avaliacoes/157336 -H "Content-Type: application/json" -d '{"nota": 5}'

# Recomendações
curl "localhost:8000/filmes/501/recomendacoes?limite=3"
```

Resposta (abreviada):

```json
{
  "usuario_id": 501,
  "estrategia": "hibrida",
  "gerado_em": "2026-12-19T19:30:12.481Z",
  "modelo_atualizado_em": "2026-12-19T19:25:03.117Z",
  "itens": [
    {
      "filme": {
        "id": 49026,
        "titulo": "The Dark Knight Rises",
        "ano": 2012,
        "generos": ["Ação", "Crime", "Drama", "Suspense"],
        "diretores": [{ "id": 525, "nome": "Christopher Nolan" }],
        "nota_media": 7.6,
        "popularidade": 112.31
      },
      "score": 0.6878,
      "motivo": "Dirigido por Christopher Nolan, de outros filmes que você avaliou bem.",
      "componentes": { "conteudo": 0.6115, "colaborativo": 0.0, "popularidade": 0.0762 }
    },
    { "filme": { "id": 272, "titulo": "Batman Begins", "...": "..." }, "score": 0.601, "...": "..." },
    { "filme": { "id": 1124, "titulo": "The Prestige", "...": "..." }, "score": 0.5805, "...": "..." }
  ]
}
```

Com só 3 avaliações o peso do colaborativo ainda é pequeno (ele cresce até 15 avaliações),
por isso as recomendações vêm principalmente do perfil de conteúdo: os outros filmes do diretor.

## Como a recomendação funciona

O score de cada filme que o usuário ainda não viu combina três sinais:

```
score = w_conteúdo · conteúdo + w_colaborativo · colaborativo + w_popularidade · popularidade
        (padrão: 0,7 / 0,2 / 0,1, escolhido pela avaliação offline)
```

### 1. Conteúdo: o perfil do usuário

Cada filme vira três vetores de características: **gêneros**, **diretores** e **atores
principais** (os 5 primeiros do elenco, com peso decrescente). As características são
ponderadas por **IDF**: um diretor que aparece em 5 filmes pesa muito mais que o gênero Drama,
presente em quase metade do catálogo.

O **perfil do usuário** é a soma dos vetores dos filmes do histórico, cada um multiplicado
pelo peso da interação:

| Interação | 1 estrela | 2 | 3 | 4 | 5 estrelas | Assistiu sem avaliar |
|---|---|---|---|---|---|---|
| Peso | −1,0 | −0,5 | +0,25 | +1,0 | +1,5 | +0,5 |

Notas baixas entram com peso **negativo** e afastam o perfil daquelas características. O score
de conteúdo é o cosseno entre o filme e o perfil, calculado por bloco e combinado com os pesos
0,5 (gêneros), 0,25 (diretores) e 0,25 (atores).

### 2. Colaborativo: filtragem item-item

Dois filmes são parecidos quando os mesmos usuários os avaliam de forma parecida. A
similaridade é o **cosseno ajustado**: as notas são centradas na média de cada usuário, para
que quem dá 4 para tudo e quem dá 2 para tudo fiquem comparáveis. Detalhes:

- **Encolhimento**: a similaridade de pares com poucos usuários em comum é reduzida
  (`n / (n + 5)`), para que uma única coincidência não faça dois filmes parecerem gêmeos.
- Só similaridades positivas e os **50 vizinhos** mais próximos de cada filme são guardados,
  numa matriz esparsa.
- O score colaborativo soma a similaridade do filme com os filmes do histórico, pesada pelas
  mesmas notas acima.

Escolhemos item-item, e não usuário-usuário, porque a similaridade entre filmes é mais
estável e pode ser **pré-calculada**: na requisição basta um produto de matriz esparsa por vetor.

### 3. Popularidade

Nota média do TMDB **ponderada pelo número de votos** (fórmula do IMDb):
`WR = v/(v+m)·R + m/(v+m)·C`, onde `m` é o percentil 80 de votos. Um filme com nota 10 e 2
votos fica perto da média; um com nota 8,5 e 10 mil votos vai para o topo.

### 4. Combinação

- O peso do colaborativo **cresce com o número de avaliações** do usuário, até o máximo com 15
  notas. Com poucas notas os vizinhos são pouco confiáveis, e o conteúdo fica com o peso restante.
- **Cold start**: usuário sem histórico recebe os filmes de maior popularidade.
- Filmes já assistidos ou avaliados nunca são recomendados.
- O filtro `genero` restringe os candidatos sem mudar o cálculo.

### 5. Explicações

Cada item traz um `motivo` derivado do sinal que mais pesou, por exemplo:

- *"Dirigido por Christopher Nolan, de outros filmes que você avaliou bem."*
- *"Com Michael Caine, do elenco de filmes que você curtiu."*
- *"Quem gostou de Inception também gostou deste filme."*
- *"Porque você gosta de Ficção científica e Suspense."*

Além disso, `componentes` mostra quanto cada sinal contribuiu para o score, e
`GET /usuarios/{id}/perfil` mostra os favoritos que o sistema inferiu.

### Como cada requisito é atendido

| Requisito | Onde |
|---|---|
| Filmes assistidos | Entram no perfil (+0,5) e são excluídos dos candidatos |
| Avaliações | Pesam o perfil de conteúdo (positivo ou negativo) e alimentam o colaborativo |
| Gênero | Bloco de gêneros do perfil, filtro `genero` e favoritos no `/perfil` |
| Diretores e atores favoritos | Blocos de diretores e atores do perfil, motivos e favoritos no `/perfil` |

## Avaliação offline

Para escolher os pesos com dados, e não por palpite, `python -m app.recommender.avaliacao_offline`
faz um **holdout por usuário**: esconde 20% do histórico de cada usuário com 10 ou mais
interações, treina o modelo com o resto e verifica quantos dos filmes escondidos que o usuário
avaliou bem (nota ≥ 4) aparecem no top 10. Os números são a média de 10 divisões aleatórias,
com ~440 usuários em cada:

| Estratégia | Acerto¹ | Precisão@10 | Revocação@10 | Cobertura² |
|---|---|---|---|---|
| Aleatório (referência) | 0,5% | 0,0005 | 0,0016 | 60% |
| Só popularidade | 2,4% | 0,0024 | 0,0092 | 0,2% |
| Só conteúdo | 2,6% | 0,0027 | 0,0098 | 39% |
| Só colaborativo | 0,6% | 0,0006 | 0,0022 | 44% |
| **Híbrido 0,7 / 0,2 / 0,1** | **3,4%** | **0,0035** | **0,0117** | **30%** |
| Híbrido 0,6 / 0,2 / 0,2 | 3,5% | 0,0035 | 0,0126 | 15% |
| Híbrido 0,5 / 0,4 / 0,1 | 3,3% | 0,0034 | 0,0108 | 33% |

¹ Usuários com pelo menos um acerto no top 10. ² Fração do catálogo que aparece em alguma recomendação (diversidade).

**Leitura dos resultados:**

- O híbrido acerta **7× mais que o aleatório** e supera cada sinal isolado.
- Entre os híbridos, 0,7/0,2/0,1 tem o melhor equilíbrio: aumentar a popularidade quase não
  melhora o acerto e **corta a diversidade pela metade** (todos passam a receber os mesmos filmes).
- O **colaborativo sozinho fica no nível do aleatório**: com 500 usuários e 4.803 filmes há
  ~2,6 avaliações por filme, pouco para estimar vizinhos. Como complemento ele ainda ajuda, e
  seu peso deve crescer conforme a base de usuários cresce.
- Os valores absolutos são baixos **por causa dos dados sintéticos**: o gerador sorteia os
  filmes assistidos quase uniformemente entre milhares de títulos dos gêneros favoritos, então
  não há como prever exatamente quais foram vistos. A avaliação serve para **comparar
  estratégias**, não como estimativa de desempenho em produção.

## Dados

- **Catálogo**: [TMDB 5000 Movie Dataset](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata)
  (Kaggle), com 4.803 filmes, 20 gêneros (traduzidos para português), diretores e os 8
  primeiros atores de cada filme, num total de 17.498 pessoas e 41.978 créditos.
- **Versão reduzida e completa**: o repositório traz uma versão reduzida do catálogo, e o seed
  usa os CSVs completos quando eles estão em `data/`. Detalhes em
  [Dados: versão reduzida ou completa](#dados-versão-reduzida-padrão-ou-completa-opcional).
- **Atribuição**: os dados de filmes vêm do [TMDB](https://www.themoviedb.org/). Este projeto
  usa dados do TMDB, mas não é endossado nem certificado pelo TMDB.
- **Usuários sintéticos**: o dataset não traz avaliações individuais, então o seed gera 500
  usuários. Cada um recebe um **gosto oculto** (1 a 3 gêneros favoritos, até 2 evitados e às
  vezes um diretor ou ator favorito). Os filmes que ele assiste e as notas que dá são sorteados
  a partir desse gosto e da qualidade do filme. Resultado: 16.898 visualizações e 12.679
  avaliações, com notas concentradas em 3 e 4, como em bases reais.
- O seed é **reprodutível** (semente fixa), **idempotente** (não faz nada se o banco já tiver
  dados; `python -m app.seed --reset` recria) e protegido por um *advisory lock* do Postgres
  contra execuções simultâneas.

## Arquitetura

```
app/
├── api/              # HTTP: routers (um por recurso) e injeção de dependências
├── services/         # regras de negócio, sem conhecimento de HTTP
├── repositories/     # consultas ao banco (SQLAlchemy 2.0)
├── models/           # tabelas (ORM)
├── schemas/          # contratos de entrada e saída (Pydantic), base do OpenAPI
├── recommender/      # motor de recomendação, sem dependência de banco ou HTTP
│   ├── modelo.py         # matrizes de características, IDF, popularidade
│   ├── colaborativo.py   # similaridade item-item
│   ├── hibrido.py        # perfil, scores, combinação, motivos e favoritos
│   ├── gerenciador.py    # mantém o modelo em memória e o reconstrói
│   └── avaliacao_offline.py
├── seed/             # leitura do TMDB e geração de usuários sintéticos
└── core/             # configuração, banco, cache e exceções de domínio
alembic/              # migrations
tests/
├── unit/             # recomendador, cache, seed e avaliação (sem banco)
└── integration/      # API + Postgres real
```

O fluxo é `router → service → repository/recommender`. O pacote `recommender` recebe dados
simples e devolve recomendações, por isso é testado com um catálogo de 8 filmes montado à mão
e pode ser avaliado offline sem subir a API.

**Escolhas técnicas:**

- **FastAPI com endpoints síncronos**: o trabalho é CPU (álgebra de matrizes) e consultas
  curtas; o FastAPI executa endpoints síncronos num threadpool, então `async` não traria ganho.
- **numpy + scipy.sparse**, sem scikit-learn: só precisamos de matrizes esparsas e
  normalização, e a imagem fica bem menor.
- **Recursos do PostgreSQL**: índice trigram (`pg_trgm`) para a busca por título, collation
  ICU pt-BR para ordenar acentos corretamente, `INSERT ... ON CONFLICT` para avaliações
  idempotentes, *advisory lock* no seed e constraints (nota entre 1 e 5, uma avaliação por
  usuário e filme).
- **Qualidade**: mypy em modo strict, ruff, 64 testes e CI com Postgres real.
