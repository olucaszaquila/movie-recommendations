from typing import Annotated

from fastapi import APIRouter, Path, Query

from app.api.deps import RecomendacaoServiceDep
from app.schemas.erro import RESPOSTA_404, RESPOSTA_422_DOMINIO
from app.schemas.recomendacao import RecomendacoesResposta

router = APIRouter(prefix="/filmes", tags=["Recomendações"])


@router.get(
    "/{usuario_id}/recomendacoes",
    summary="Recomendações personalizadas para um usuário",
    responses={**RESPOSTA_404, **RESPOSTA_422_DOMINIO},
)
def recomendar_filmes(
    servico: RecomendacaoServiceDep,
    usuario_id: Annotated[int, Path(description="ID do usuário.")],
    limite: Annotated[int, Query(ge=1, le=50, description="Quantidade de filmes.")] = 10,
    genero: Annotated[
        str | None, Query(description="Restringe a um gênero (veja GET /generos).")
    ] = None,
) -> RecomendacoesResposta:
    """Retorna os filmes mais indicados para o usuário, que ele ainda não assistiu.

    O score combina três sinais:

    - **conteúdo**: afinidade com os gêneros, diretores e atores dos filmes que o usuário
      assistiu e avaliou bem (e distância dos que avaliou mal);
    - **colaborativo**: filmes que outros usuários avaliaram de forma parecida com os que
      este usuário gostou;
    - **popularidade**: nota média ponderada pelo número de votos.

    Cada item traz o `motivo` da recomendação e a contribuição de cada sinal. Usuários sem
    histórico recebem os filmes mais bem avaliados (estratégia `popularidade`).
    """
    return servico.recomendar(usuario_id, limite, genero)
