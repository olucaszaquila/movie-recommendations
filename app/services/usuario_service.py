from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.cache import CachePorUsuario
from app.core.exceptions import ConflitoError, RecursoNaoEncontradoError
from app.models import Usuario
from app.recommender.gerenciador import GerenciadorModelo
from app.recommender.hibrido import Favorito, favoritos
from app.recommender.modelo import Bloco
from app.repositories.usuario_repository import UsuarioRepository
from app.schemas.comum import Pagina
from app.schemas.recomendacao import RecomendacoesResposta
from app.schemas.usuario import (
    AvaliacaoResposta,
    ItemFavorito,
    PerfilResposta,
    UsuarioCriar,
    UsuarioResposta,
    VisualizacaoResposta,
)


class UsuarioService:
    def __init__(
        self,
        session: Session,
        usuarios: UsuarioRepository,
        gerenciador: GerenciadorModelo,
        cache: CachePorUsuario[RecomendacoesResposta],
    ) -> None:
        self.session = session
        self.usuarios = usuarios
        self.gerenciador = gerenciador
        self.cache = cache

    # --- usuários ---

    def listar(self, pagina: int, tamanho: int) -> Pagina[UsuarioResposta]:
        usuarios, total = self.usuarios.listar((pagina - 1) * tamanho, tamanho)
        return Pagina.criar(
            [self._resposta(u) for u in usuarios], total=total, pagina=pagina, tamanho=tamanho
        )

    def criar(self, dados: UsuarioCriar) -> UsuarioResposta:
        if self.usuarios.existe_email(dados.email):
            raise ConflitoError(f"Já existe um usuário com o e-mail {dados.email}.")
        try:
            usuario = self.usuarios.criar(nome=dados.nome, email=dados.email)
            self.session.commit()
        except IntegrityError as erro:  # corrida entre a verificação e a inserção
            self.session.rollback()
            raise ConflitoError(f"Já existe um usuário com o e-mail {dados.email}.") from erro
        return self._resposta(usuario)

    def obter(self, usuario_id: int) -> UsuarioResposta:
        return self._resposta(self._usuario(usuario_id))

    def perfil(self, usuario_id: int) -> PerfilResposta:
        self._usuario(usuario_id)
        historico = self.usuarios.historico(usuario_id)
        preferidos = favoritos(self.gerenciador.atual(), historico)
        total_avaliacoes, total_visualizacoes = self.usuarios.contar_interacoes(usuario_id)
        return PerfilResposta(
            usuario_id=usuario_id,
            total_avaliacoes=total_avaliacoes,
            total_visualizacoes=total_visualizacoes,
            generos_favoritos=_itens(preferidos[Bloco.GENERO]),
            diretores_favoritos=_itens(preferidos[Bloco.DIRETOR]),
            atores_favoritos=_itens(preferidos[Bloco.ATOR]),
        )

    # --- avaliações ---

    def avaliar(self, usuario_id: int, filme_id: int, nota: int) -> AvaliacaoResposta:
        self._validar_usuario_e_filme(usuario_id, filme_id)
        avaliacao = self.usuarios.salvar_avaliacao(usuario_id, filme_id, nota)
        self.session.commit()
        self.cache.invalidar(usuario_id)
        return AvaliacaoResposta.de_modelo(avaliacao)

    def remover_avaliacao(self, usuario_id: int, filme_id: int) -> None:
        self._usuario(usuario_id)
        if not self.usuarios.remover_avaliacao(usuario_id, filme_id):
            raise RecursoNaoEncontradoError(
                f"O usuário {usuario_id} não avaliou o filme {filme_id}."
            )
        self.session.commit()
        self.cache.invalidar(usuario_id)

    def listar_avaliacoes(
        self, usuario_id: int, pagina: int, tamanho: int
    ) -> Pagina[AvaliacaoResposta]:
        self._usuario(usuario_id)
        avaliacoes, total = self.usuarios.listar_avaliacoes(
            usuario_id, (pagina - 1) * tamanho, tamanho
        )
        return Pagina.criar(
            [AvaliacaoResposta.de_modelo(a) for a in avaliacoes],
            total=total,
            pagina=pagina,
            tamanho=tamanho,
        )

    # --- visualizações ---

    def registrar_visualizacao(self, usuario_id: int, filme_id: int) -> VisualizacaoResposta:
        self._validar_usuario_e_filme(usuario_id, filme_id)
        visualizacao = self.usuarios.registrar_visualizacao(usuario_id, filme_id)
        self.session.commit()
        self.cache.invalidar(usuario_id)
        return VisualizacaoResposta.de_modelo(visualizacao)

    def listar_visualizacoes(
        self, usuario_id: int, pagina: int, tamanho: int
    ) -> Pagina[VisualizacaoResposta]:
        self._usuario(usuario_id)
        visualizacoes, total = self.usuarios.listar_visualizacoes(
            usuario_id, (pagina - 1) * tamanho, tamanho
        )
        return Pagina.criar(
            [VisualizacaoResposta.de_modelo(v) for v in visualizacoes],
            total=total,
            pagina=pagina,
            tamanho=tamanho,
        )

    # --- auxiliares ---

    def _usuario(self, usuario_id: int) -> Usuario:
        usuario = self.usuarios.obter(usuario_id)
        if usuario is None:
            raise RecursoNaoEncontradoError(f"Usuário {usuario_id} não encontrado.")
        return usuario

    def _validar_usuario_e_filme(self, usuario_id: int, filme_id: int) -> None:
        self._usuario(usuario_id)
        if not self.usuarios.filme_existe(filme_id):
            raise RecursoNaoEncontradoError(f"Filme {filme_id} não encontrado.")

    def _resposta(self, usuario: Usuario) -> UsuarioResposta:
        total_avaliacoes, total_visualizacoes = self.usuarios.contar_interacoes(usuario.id)
        return UsuarioResposta(
            id=usuario.id,
            nome=usuario.nome,
            email=usuario.email,
            criado_em=usuario.criado_em,
            total_avaliacoes=total_avaliacoes,
            total_visualizacoes=total_visualizacoes,
        )


def _itens(favoritos_bloco: list[Favorito]) -> list[ItemFavorito]:
    return [ItemFavorito(id=f.id, nome=f.nome, peso=f.peso) for f in favoritos_bloco]
