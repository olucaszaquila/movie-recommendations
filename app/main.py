import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Hashable

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.api.routers import filmes, generos, health, recomendacoes, usuarios
from app.core.cache import CachePorUsuario
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.exceptions import (
    ConflitoError,
    DominioError,
    ParametroInvalidoError,
    RecursoNaoEncontradoError,
)
from app.recommender.dados import DadosRecomendacao
from app.recommender.gerenciador import GerenciadorModelo
from app.repositories.recomendacao_repository import RecomendacaoRepository
from app.schemas.recomendacao import RecomendacoesResposta

logger = logging.getLogger(__name__)

DESCRICAO = """
API de recomendação de filmes baseada no histórico de visualização e nas avaliações de cada
usuário. O catálogo é o dataset **TMDB 5000** (4.803 filmes, com gêneros, diretores e elenco);
o banco vem com 500 usuários sintéticos para que as recomendações tenham histórico desde o início.

## Como usar

1. Escolha um usuário em `GET /usuarios` ou crie um em `POST /usuarios`.
2. Avalie filmes com `PUT /usuarios/{usuario_id}/avaliacoes/{filme_id}` (1 a 5 estrelas) ou
   marque como assistidos com `PUT /usuarios/{usuario_id}/visualizacoes/{filme_id}`.
3. Peça recomendações em `GET /filmes/{usuario_id}/recomendacoes`.

Os IDs de filmes são os do TMDB (ex.: `27205` = *Inception*); busque-os em `GET /filmes?busca=`.

## Como a recomendação funciona

```
score = 0,7 * conteúdo + 0,2 * colaborativo + 0,1 * popularidade
```

- **Conteúdo**: afinidade entre o filme e o perfil do usuário (gêneros, diretores e atores dos
  filmes que ele assistiu, pesados pela nota; notas baixas afastam).
- **Colaborativo**: similaridade item-item, calculada a partir das notas de todos os usuários.
  Seu peso cresce com o número de avaliações do usuário (até 15).
- **Popularidade**: nota média do TMDB ponderada pelo número de votos.

Usuários sem histórico recebem os filmes mais bem avaliados. Cada recomendação traz um `motivo`
legível e a contribuição de cada sinal. Veja também `GET /usuarios/{usuario_id}/perfil`.

## Convenções

- **Paginação**: `pagina` (a partir de 1) e `tamanho` (até 100); a resposta traz `total` e
  `total_paginas`.
- **Erros de negócio**: `{"detail": "mensagem"}` com status 404 (não encontrado),
  409 (conflito) ou 422 (valor inexistente, como um gênero).
- **Erros de validação**: status 422 no formato padrão do FastAPI (lista de campos inválidos).
"""

TAGS = [
    {"name": "Filmes", "description": "Catálogo de filmes e gêneros."},
    {
        "name": "Recomendações",
        "description": "Recomendações personalizadas, com motivo e composição do score.",
    },
    {
        "name": "Usuários",
        "description": "Usuários, avaliações, filmes assistidos e preferências inferidas.",
    },
    {"name": "Infraestrutura", "description": "Verificação de saúde da aplicação."},
]

STATUS_POR_ERRO: dict[type[DominioError], int] = {
    RecursoNaoEncontradoError: status.HTTP_404_NOT_FOUND,
    ConflitoError: status.HTTP_409_CONFLICT,
    ParametroInvalidoError: status.HTTP_422_UNPROCESSABLE_CONTENT,
}


def _carregar_dados() -> DadosRecomendacao:
    with get_session_factory()() as session:
        return RecomendacaoRepository(session).carregar_dados()


def _assinatura() -> Hashable:
    with get_session_factory()() as session:
        return RecomendacaoRepository(session).assinatura()


async def _atualizar_periodicamente(gerenciador: GerenciadorModelo, intervalo: float) -> None:
    """Reconstrói o modelo em segundo plano quando há avaliações novas."""
    while True:
        await asyncio.sleep(intervalo)
        try:
            await asyncio.to_thread(gerenciador.atualizar)
        except Exception:
            logger.exception("Falha ao atualizar o modelo; mantendo o modelo anterior.")


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    gerenciador = GerenciadorModelo(carregar_dados=_carregar_dados, assinatura=_assinatura)
    app.state.gerenciador = gerenciador
    app.state.cache = CachePorUsuario[RecomendacoesResposta](
        ttl_segundos=settings.cache_recomendacoes_ttl_s,
        max_usuarios=settings.cache_recomendacoes_max_usuarios,
    )

    await asyncio.to_thread(gerenciador.atualizar)
    tarefa = asyncio.create_task(
        _atualizar_periodicamente(gerenciador, settings.modelo_intervalo_atualizacao_s)
    )
    yield
    tarefa.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await tarefa


def create_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    app = FastAPI(
        title="Recomendação de Filmes",
        description=DESCRICAO,
        version="1.0.0",
        openapi_tags=TAGS,
        lifespan=lifespan,
    )

    @app.exception_handler(DominioError)
    def _erro_de_dominio(_: Request, erro: DominioError) -> JSONResponse:
        codigo = STATUS_POR_ERRO.get(type(erro), status.HTTP_400_BAD_REQUEST)
        return JSONResponse(status_code=codigo, content={"detail": erro.mensagem})

    app.include_router(filmes.router)
    app.include_router(recomendacoes.router)
    app.include_router(usuarios.router)
    app.include_router(generos.router)
    app.include_router(health.router)
    return app


app = create_app()
