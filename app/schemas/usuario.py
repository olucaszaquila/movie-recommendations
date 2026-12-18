from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.models import Avaliacao, Visualizacao
from app.schemas.filme import FilmeResumo


class UsuarioCriar(BaseModel):
    nome: str = Field(min_length=1, max_length=120, examples=["Ana Souza"])
    email: EmailStr = Field(max_length=254, examples=["ana.souza@exemplo.com"])


class UsuarioResposta(BaseModel):
    id: int
    nome: str
    email: str
    criado_em: datetime
    total_avaliacoes: int
    total_visualizacoes: int


class AvaliacaoEntrada(BaseModel):
    nota: int = Field(ge=1, le=5, description="Nota de 1 a 5 estrelas.", examples=[5])


class AvaliacaoResposta(BaseModel):
    filme: FilmeResumo
    nota: int
    avaliado_em: datetime

    @classmethod
    def de_modelo(cls, avaliacao: Avaliacao) -> "AvaliacaoResposta":
        return cls(
            filme=FilmeResumo.de_modelo(avaliacao.filme),
            nota=avaliacao.nota,
            avaliado_em=avaliacao.atualizado_em,
        )


class VisualizacaoResposta(BaseModel):
    filme: FilmeResumo
    assistido_em: datetime

    @classmethod
    def de_modelo(cls, visualizacao: Visualizacao) -> "VisualizacaoResposta":
        return cls(
            filme=FilmeResumo.de_modelo(visualizacao.filme),
            assistido_em=visualizacao.assistido_em,
        )


class ItemFavorito(BaseModel):
    id: int
    nome: str
    peso: float = Field(description="Força da preferência, derivada das notas do usuário.")


class PerfilResposta(BaseModel):
    """Preferências do usuário inferidas do histórico. É a base da recomendação por conteúdo."""

    usuario_id: int
    total_avaliacoes: int
    total_visualizacoes: int
    generos_favoritos: list[ItemFavorito]
    diretores_favoritos: list[ItemFavorito]
    atores_favoritos: list[ItemFavorito]
