from collections.abc import Hashable

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    Avaliacao,
    Credito,
    Filme,
    Genero,
    PapelCredito,
    Pessoa,
    Visualizacao,
    filme_genero,
)
from app.recommender.dados import DadosRecomendacao, FilmeInfo
from app.recommender.historico import Interacao
from app.recommender.modelo import MAX_ATORES


class RecomendacaoRepository:
    """Extrai do banco, em poucas consultas e sem objetos ORM, os dados que o modelo usa."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def interacoes_por_usuario(self) -> dict[int, list[Interacao]]:
        """Histórico de todos os usuários (usado na avaliação offline)."""
        notas = {
            (u, f): n
            for u, f, n in self.session.execute(
                select(Avaliacao.usuario_id, Avaliacao.filme_id, Avaliacao.nota)
            )
            .tuples()
            .all()
        }
        pares = set(notas) | set(
            self.session.execute(select(Visualizacao.usuario_id, Visualizacao.filme_id))
            .tuples()
            .all()
        )
        resultado: dict[int, list[Interacao]] = {}
        for usuario_id, filme_id in sorted(pares):
            resultado.setdefault(usuario_id, []).append(
                Interacao(filme_id, notas.get((usuario_id, filme_id)))
            )
        return resultado

    def carregar_dados(self) -> DadosRecomendacao:
        filmes = [
            FilmeInfo(id=i, titulo=t, nota_media=n, total_votos=v)
            for i, t, n, v in self.session.execute(
                select(Filme.id, Filme.titulo, Filme.nota_media, Filme.total_votos).order_by(
                    Filme.id
                )
            )
            .tuples()
            .all()
        ]
        creditos_relevantes = or_(Credito.papel == PapelCredito.DIRETOR, Credito.ordem < MAX_ATORES)
        creditos = [
            (f, p, papel.value, o)
            for f, p, papel, o in self.session.execute(
                select(Credito.filme_id, Credito.pessoa_id, Credito.papel, Credito.ordem).where(
                    creditos_relevantes
                )
            )
            .tuples()
            .all()
        ]
        pessoas = dict(
            self.session.execute(
                select(Pessoa.id, Pessoa.nome).where(
                    Pessoa.id.in_(select(Credito.pessoa_id).where(creditos_relevantes))
                )
            )
            .tuples()
            .all()
        )
        return DadosRecomendacao(
            filmes=filmes,
            generos=dict(self.session.execute(select(Genero.id, Genero.nome)).tuples().all()),
            pessoas=pessoas,
            filme_generos=list(
                self.session.execute(select(filme_genero.c.filme_id, filme_genero.c.genero_id))
                .tuples()
                .all()
            ),
            creditos=creditos,
            avaliacoes=list(
                self.session.execute(
                    select(Avaliacao.usuario_id, Avaliacao.filme_id, Avaliacao.nota)
                )
                .tuples()
                .all()
            ),
        )

    def assinatura(self) -> Hashable:
        """Muda sempre que o catálogo ou as avaliações mudam: indica se o modelo está velho."""
        total_filmes = self.session.scalar(select(func.count()).select_from(Filme))
        total_avaliacoes, ultima_avaliacao = self.session.execute(
            select(func.count(Avaliacao.id), func.max(Avaliacao.atualizado_em))
        ).one()
        return (total_filmes, total_avaliacoes, ultima_avaliacao)
