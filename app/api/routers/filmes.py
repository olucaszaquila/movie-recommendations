from typing import Annotated

from fastapi import APIRouter, Path, Query

from app.api.deps import FilmeServiceDep, PaginaDep, TamanhoPaginaDep
from app.repositories.filme_repository import FiltroFilmes, OrdenacaoFilmes
from app.schemas.comum import Pagina
from app.schemas.erro import RESPOSTA_404
from app.schemas.filme import FilmeDetalhe, FilmeResumo

router = APIRouter(prefix="/filmes", tags=["Filmes"])


@router.get("", summary="Lista os filmes disponíveis")
def listar_filmes(
    servico: FilmeServiceDep,
    genero: Annotated[
        str | None, Query(description="Nome do gênero (veja GET /generos).", examples=["Drama"])
    ] = None,
    busca: Annotated[
        str | None, Query(min_length=2, max_length=100, description="Trecho do título.")
    ] = None,
    ano: Annotated[int | None, Query(ge=1800, le=2100, description="Ano de lançamento.")] = None,
    ordenar_por: Annotated[
        OrdenacaoFilmes, Query(description="Critério de ordenação.")
    ] = OrdenacaoFilmes.POPULARIDADE,
    pagina: PaginaDep = 1,
    tamanho: TamanhoPaginaDep = 20,
) -> Pagina[FilmeResumo]:
    """Retorna o catálogo de filmes de forma paginada, com filtros opcionais por gênero,
    trecho do título e ano de lançamento."""
    filtro = FiltroFilmes(genero=genero, busca=busca, ano=ano)
    return servico.listar(filtro, ordenar_por, pagina, tamanho)


@router.get("/{filme_id}", summary="Detalha um filme", responses=RESPOSTA_404)
def obter_filme(
    servico: FilmeServiceDep,
    filme_id: Annotated[int, Path(description="ID do filme (o mesmo do TMDB).")],
) -> FilmeDetalhe:
    """Retorna todos os dados de um filme, incluindo sinopse, diretores e elenco principal."""
    return servico.obter(filme_id)
