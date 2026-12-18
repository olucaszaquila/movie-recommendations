from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.models import Filme


class PessoaSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str


class GeneroSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str


class FilmeResumo(BaseModel):
    """Dados principais de um filme, usados em listagens."""

    id: int = Field(examples=[27205])
    titulo: str = Field(examples=["Inception"])
    ano: int | None = Field(examples=[2010])
    generos: list[str] = Field(examples=[["Ação", "Aventura", "Ficção científica", "Mistério"]])
    diretores: list[PessoaSchema]
    nota_media: float = Field(description="Nota média no TMDB (0 a 10).", examples=[8.1])
    popularidade: float = Field(description="Índice de popularidade do TMDB.", examples=[167.58])

    @classmethod
    def de_modelo(cls, filme: Filme) -> "FilmeResumo":
        return cls(
            id=filme.id,
            titulo=filme.titulo,
            ano=filme.data_lancamento.year if filme.data_lancamento else None,
            generos=[g.nome for g in filme.generos],
            diretores=[PessoaSchema.model_validate(p) for p in filme.diretores],
            nota_media=filme.nota_media,
            popularidade=filme.popularidade,
        )


class FilmeDetalhe(FilmeResumo):
    """Todos os dados de um filme, incluindo sinopse e elenco principal."""

    titulo_original: str
    sinopse: str | None
    data_lancamento: date | None
    duracao_minutos: int | None
    idioma_original: str = Field(examples=["en"])
    total_votos: int = Field(description="Quantidade de votos no TMDB.")
    elenco: list[PessoaSchema] = Field(description="Elenco principal, por ordem de crédito.")

    @classmethod
    def de_modelo(cls, filme: Filme) -> "FilmeDetalhe":
        return cls(
            **FilmeResumo.de_modelo(filme).model_dump(),
            titulo_original=filme.titulo_original,
            sinopse=filme.sinopse,
            data_lancamento=filme.data_lancamento,
            duracao_minutos=filme.duracao_minutos,
            idioma_original=filme.idioma_original,
            total_votos=filme.total_votos,
            elenco=[PessoaSchema.model_validate(p) for p in filme.elenco],
        )
