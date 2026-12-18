from datetime import datetime

from pydantic import BaseModel, Field

from app.recommender.hibrido import Estrategia
from app.schemas.filme import FilmeResumo


class ComponentesScore(BaseModel):
    """Quanto cada abordagem contribuiu para o score final (já multiplicado pelo peso)."""

    conteudo: float = Field(description="Afinidade com gêneros, diretores e atores do perfil.")
    colaborativo: float = Field(description="Similaridade com filmes que o usuário avaliou bem.")
    popularidade: float = Field(description="Nota ponderada pelo número de votos no TMDB.")


class RecomendacaoItem(BaseModel):
    filme: FilmeResumo
    score: float = Field(description="Score final; quanto maior, mais recomendado.")
    motivo: str = Field(
        examples=["Dirigido por Christopher Nolan, de outros filmes que você avaliou bem."]
    )
    componentes: ComponentesScore


class RecomendacoesResposta(BaseModel):
    usuario_id: int
    estrategia: Estrategia = Field(
        description="`hibrida` quando há histórico; `popularidade` para usuários sem histórico."
    )
    gerado_em: datetime
    modelo_atualizado_em: datetime = Field(
        description="Quando a matriz de similaridade colaborativa foi recalculada pela última vez."
    )
    itens: list[RecomendacaoItem]
