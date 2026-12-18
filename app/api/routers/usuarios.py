from typing import Annotated

from fastapi import APIRouter, Path, Response, status

from app.api.deps import PaginaDep, TamanhoPaginaDep, UsuarioServiceDep
from app.schemas.comum import Pagina
from app.schemas.erro import RESPOSTA_404, RESPOSTA_409
from app.schemas.usuario import (
    AvaliacaoEntrada,
    AvaliacaoResposta,
    PerfilResposta,
    UsuarioCriar,
    UsuarioResposta,
    VisualizacaoResposta,
)

router = APIRouter(prefix="/usuarios", tags=["Usuários"])

UsuarioId = Annotated[int, Path(description="ID do usuário.")]
FilmeId = Annotated[int, Path(description="ID do filme.")]


@router.get("", summary="Lista os usuários")
def listar_usuarios(
    servico: UsuarioServiceDep, pagina: PaginaDep = 1, tamanho: TamanhoPaginaDep = 20
) -> Pagina[UsuarioResposta]:
    return servico.listar(pagina, tamanho)


@router.post(
    "", status_code=status.HTTP_201_CREATED, summary="Cadastra um usuário", responses=RESPOSTA_409
)
def criar_usuario(servico: UsuarioServiceDep, dados: UsuarioCriar) -> UsuarioResposta:
    """Cria um usuário sem histórico. Até avaliar ou assistir filmes, ele recebe
    recomendações por popularidade."""
    return servico.criar(dados)


@router.get("/{usuario_id}", summary="Detalha um usuário", responses=RESPOSTA_404)
def obter_usuario(servico: UsuarioServiceDep, usuario_id: UsuarioId) -> UsuarioResposta:
    return servico.obter(usuario_id)


@router.get(
    "/{usuario_id}/perfil", summary="Preferências inferidas do usuário", responses=RESPOSTA_404
)
def obter_perfil(servico: UsuarioServiceDep, usuario_id: UsuarioId) -> PerfilResposta:
    """Gêneros, diretores e atores favoritos, calculados a partir das notas e do que o
    usuário assistiu. É o mesmo perfil usado na recomendação por conteúdo."""
    return servico.perfil(usuario_id)


# --- avaliações ---


@router.get(
    "/{usuario_id}/avaliacoes", summary="Lista as avaliações do usuário", responses=RESPOSTA_404
)
def listar_avaliacoes(
    servico: UsuarioServiceDep,
    usuario_id: UsuarioId,
    pagina: PaginaDep = 1,
    tamanho: TamanhoPaginaDep = 20,
) -> Pagina[AvaliacaoResposta]:
    return servico.listar_avaliacoes(usuario_id, pagina, tamanho)


@router.put(
    "/{usuario_id}/avaliacoes/{filme_id}",
    summary="Avalia um filme (1 a 5 estrelas)",
    responses=RESPOSTA_404,
)
def avaliar_filme(
    servico: UsuarioServiceDep, usuario_id: UsuarioId, filme_id: FilmeId, dados: AvaliacaoEntrada
) -> AvaliacaoResposta:
    """Cria ou atualiza a nota do usuário para o filme (idempotente). Avaliar também registra
    o filme como assistido. As recomendações do usuário passam a considerar a nova nota
    imediatamente."""
    return servico.avaliar(usuario_id, filme_id, dados.nota)


@router.delete(
    "/{usuario_id}/avaliacoes/{filme_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove uma avaliação",
    responses=RESPOSTA_404,
)
def remover_avaliacao(
    servico: UsuarioServiceDep, usuario_id: UsuarioId, filme_id: FilmeId
) -> Response:
    """Remove a nota. O filme continua registrado como assistido."""
    servico.remover_avaliacao(usuario_id, filme_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- visualizações ---


@router.get(
    "/{usuario_id}/visualizacoes",
    summary="Lista os filmes assistidos pelo usuário",
    responses=RESPOSTA_404,
)
def listar_visualizacoes(
    servico: UsuarioServiceDep,
    usuario_id: UsuarioId,
    pagina: PaginaDep = 1,
    tamanho: TamanhoPaginaDep = 20,
) -> Pagina[VisualizacaoResposta]:
    return servico.listar_visualizacoes(usuario_id, pagina, tamanho)


@router.put(
    "/{usuario_id}/visualizacoes/{filme_id}",
    summary="Registra que o usuário assistiu a um filme",
    responses=RESPOSTA_404,
)
def registrar_visualizacao(
    servico: UsuarioServiceDep, usuario_id: UsuarioId, filme_id: FilmeId
) -> VisualizacaoResposta:
    """Marca o filme como assistido (idempotente; repetir atualiza a data). Filmes assistidos
    entram no perfil do usuário como interesse moderado, mesmo sem nota."""
    return servico.registrar_visualizacao(usuario_id, filme_id)
