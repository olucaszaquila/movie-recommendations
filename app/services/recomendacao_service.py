from datetime import UTC, datetime

from app.core.cache import CachePorUsuario
from app.core.exceptions import ParametroInvalidoError, RecursoNaoEncontradoError
from app.recommender.gerenciador import GerenciadorModelo
from app.recommender.hibrido import recomendar
from app.repositories.filme_repository import FilmeRepository
from app.repositories.usuario_repository import UsuarioRepository
from app.schemas.filme import FilmeResumo
from app.schemas.recomendacao import ComponentesScore, RecomendacaoItem, RecomendacoesResposta


class RecomendacaoService:
    def __init__(
        self,
        usuarios: UsuarioRepository,
        filmes: FilmeRepository,
        gerenciador: GerenciadorModelo,
        cache: CachePorUsuario[RecomendacoesResposta],
    ) -> None:
        self.usuarios = usuarios
        self.filmes = filmes
        self.gerenciador = gerenciador
        self.cache = cache

    def recomendar(
        self, usuario_id: int, limite: int, genero: str | None = None
    ) -> RecomendacoesResposta:
        if self.usuarios.obter(usuario_id) is None:
            raise RecursoNaoEncontradoError(f"Usuário {usuario_id} não encontrado.")

        modelo = self.gerenciador.atual()
        genero_id = None
        if genero:
            genero_id = modelo.genero_por_nome(genero)
            if genero_id is None:
                raise ParametroInvalidoError(
                    f"Gênero '{genero}' não existe. Veja os disponíveis em GET /generos."
                )

        # A versão do modelo faz parte da chave: quando ele é reconstruído, o cache antigo
        # deixa de ser usado sozinho. Novas avaliações do usuário invalidam o cache dele.
        chave = (modelo.versao, limite, genero_id)
        em_cache = self.cache.obter(usuario_id, chave)
        if em_cache is not None:
            return em_cache

        resultado = recomendar(
            modelo, self.usuarios.historico(usuario_id), limite, genero_id=genero_id
        )
        filmes = self.filmes.obter_varios([r.filme_id for r in resultado.itens])
        resposta = RecomendacoesResposta(
            usuario_id=usuario_id,
            estrategia=resultado.estrategia,
            gerado_em=datetime.now(UTC),
            modelo_atualizado_em=modelo.construido_em,
            itens=[
                RecomendacaoItem(
                    filme=FilmeResumo.de_modelo(filmes[r.filme_id]),
                    score=r.score,
                    motivo=r.motivo,
                    componentes=ComponentesScore(
                        conteudo=r.componentes.conteudo,
                        colaborativo=r.componentes.colaborativo,
                        popularidade=r.componentes.popularidade,
                    ),
                )
                for r in resultado.itens
                if r.filme_id in filmes  # filme removido depois que o modelo foi construído
            ],
        )
        self.cache.guardar(usuario_id, chave, resposta)
        return resposta
