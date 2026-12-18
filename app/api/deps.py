from typing import Annotated

from fastapi import Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.cache import CachePorUsuario
from app.core.database import get_session
from app.recommender.gerenciador import GerenciadorModelo
from app.repositories.filme_repository import FilmeRepository
from app.repositories.usuario_repository import UsuarioRepository
from app.schemas.recomendacao import RecomendacoesResposta
from app.services.filme_service import FilmeService
from app.services.recomendacao_service import RecomendacaoService
from app.services.usuario_service import UsuarioService

SessionDep = Annotated[Session, Depends(get_session)]


def get_gerenciador(request: Request) -> GerenciadorModelo:
    gerenciador: GerenciadorModelo = request.app.state.gerenciador
    return gerenciador


def get_cache(request: Request) -> CachePorUsuario[RecomendacoesResposta]:
    cache: CachePorUsuario[RecomendacoesResposta] = request.app.state.cache
    return cache


GerenciadorDep = Annotated[GerenciadorModelo, Depends(get_gerenciador)]
CacheDep = Annotated[CachePorUsuario[RecomendacoesResposta], Depends(get_cache)]


def get_filme_service(session: SessionDep) -> FilmeService:
    return FilmeService(FilmeRepository(session))


def get_usuario_service(
    session: SessionDep, gerenciador: GerenciadorDep, cache: CacheDep
) -> UsuarioService:
    return UsuarioService(session, UsuarioRepository(session), gerenciador, cache)


def get_recomendacao_service(
    session: SessionDep, gerenciador: GerenciadorDep, cache: CacheDep
) -> RecomendacaoService:
    return RecomendacaoService(
        UsuarioRepository(session), FilmeRepository(session), gerenciador, cache
    )


FilmeServiceDep = Annotated[FilmeService, Depends(get_filme_service)]
UsuarioServiceDep = Annotated[UsuarioService, Depends(get_usuario_service)]
RecomendacaoServiceDep = Annotated[RecomendacaoService, Depends(get_recomendacao_service)]

PaginaDep = Annotated[int, Query(ge=1, description="Número da página, começando em 1.")]
TamanhoPaginaDep = Annotated[int, Query(ge=1, le=100, description="Itens por página (máx. 100).")]
