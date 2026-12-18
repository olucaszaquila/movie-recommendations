from fastapi import APIRouter

from app.api.deps import FilmeServiceDep
from app.schemas.filme import GeneroSchema

router = APIRouter(prefix="/generos", tags=["Filmes"])


@router.get("", summary="Lista os gêneros")
def listar_generos(servico: FilmeServiceDep) -> list[GeneroSchema]:
    """Retorna todos os gêneros do catálogo. O nome pode ser usado no filtro `genero` de
    GET /filmes."""
    return servico.listar_generos()
