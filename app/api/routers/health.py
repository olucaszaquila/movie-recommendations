from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import SessionDep

router = APIRouter(tags=["Infraestrutura"])


@router.get("/health", summary="Verifica se a API e o banco estão no ar")
def health(session: SessionDep) -> dict[str, str]:
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError as erro:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Banco de dados indisponível."
        ) from erro
    return {"status": "ok"}
