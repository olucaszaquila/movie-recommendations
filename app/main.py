from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.api.routers import filmes, generos, health
from app.core.exceptions import RecursoNaoEncontradoError

DESCRICAO = """
API de recomendação de filmes baseada no histórico de visualização e nas avaliações
de cada usuário.
"""


def create_app() -> FastAPI:
    app = FastAPI(
        title="Recomendação de Filmes",
        description=DESCRICAO,
        version="0.1.0",
    )

    @app.exception_handler(RecursoNaoEncontradoError)
    def _nao_encontrado(_: Request, erro: RecursoNaoEncontradoError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"detail": erro.mensagem}
        )

    app.include_router(filmes.router)
    app.include_router(generos.router)
    app.include_router(health.router)
    return app


app = create_app()
