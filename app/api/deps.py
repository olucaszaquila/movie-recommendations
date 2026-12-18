from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.repositories.filme_repository import FilmeRepository
from app.services.filme_service import FilmeService

SessionDep = Annotated[Session, Depends(get_session)]


def get_filme_service(session: SessionDep) -> FilmeService:
    return FilmeService(FilmeRepository(session))


FilmeServiceDep = Annotated[FilmeService, Depends(get_filme_service)]

PaginaDep = Annotated[int, Query(ge=1, description="Número da página, começando em 1.")]
TamanhoPaginaDep = Annotated[int, Query(ge=1, le=100, description="Itens por página (máx. 100).")]
