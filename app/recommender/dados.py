from dataclasses import dataclass, field

PAPEL_ATOR = "ator"
PAPEL_DIRETOR = "diretor"


@dataclass(frozen=True, slots=True)
class FilmeInfo:
    id: int
    titulo: str
    nota_media: float  # nota média no TMDB (0 a 10)
    total_votos: int


@dataclass(frozen=True)
class DadosRecomendacao:
    """Tudo o que o modelo precisa para ser construído, já extraído do banco."""

    filmes: list[FilmeInfo]
    generos: dict[int, str]  # id -> nome
    pessoas: dict[int, str]  # id -> nome
    filme_generos: list[tuple[int, int]] = field(default_factory=list)  # (filme_id, genero_id)
    # (filme_id, pessoa_id, papel, ordem no elenco)
    creditos: list[tuple[int, int, str, int]] = field(default_factory=list)
    avaliacoes: list[tuple[int, int, int]] = field(default_factory=list)  # (usuario, filme, nota)
