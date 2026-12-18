from app.core.exceptions import RecursoNaoEncontradoError
from app.repositories.filme_repository import FilmeRepository, FiltroFilmes, OrdenacaoFilmes
from app.schemas.comum import Pagina
from app.schemas.filme import FilmeDetalhe, FilmeResumo, GeneroSchema


class FilmeService:
    def __init__(self, repositorio: FilmeRepository) -> None:
        self.repositorio = repositorio

    def listar(
        self, filtro: FiltroFilmes, ordenacao: OrdenacaoFilmes, pagina: int, tamanho: int
    ) -> Pagina[FilmeResumo]:
        filmes, total = self.repositorio.listar(
            filtro, ordenacao, offset=(pagina - 1) * tamanho, limite=tamanho
        )
        return Pagina.criar(
            [FilmeResumo.de_modelo(f) for f in filmes], total=total, pagina=pagina, tamanho=tamanho
        )

    def obter(self, filme_id: int) -> FilmeDetalhe:
        filme = self.repositorio.obter(filme_id)
        if filme is None:
            raise RecursoNaoEncontradoError(f"Filme {filme_id} não encontrado.")
        return FilmeDetalhe.de_modelo(filme)

    def listar_generos(self) -> list[GeneroSchema]:
        return [GeneroSchema.model_validate(g) for g in self.repositorio.listar_generos()]
