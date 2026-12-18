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
API de recomendação de filmes baseada no histórico de visualização e nas avaliações
de cada usuário.
"""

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
        version="0.1.0",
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
