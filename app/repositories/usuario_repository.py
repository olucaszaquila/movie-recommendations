from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.models import Avaliacao, Filme, Usuario, Visualizacao
from app.recommender.historico import Interacao
from app.repositories.filme_repository import CARREGAR_RELACOES

CARREGAR_FILME = selectinload(Avaliacao.filme).options(*CARREGAR_RELACOES)
CARREGAR_FILME_VISUALIZACAO = selectinload(Visualizacao.filme).options(*CARREGAR_RELACOES)


class UsuarioRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    # --- usuários ---

    def obter(self, usuario_id: int) -> Usuario | None:
        return self.session.get(Usuario, usuario_id)

    def listar(self, offset: int, limite: int) -> tuple[Sequence[Usuario], int]:
        total = self.session.scalar(select(func.count()).select_from(Usuario)) or 0
        usuarios = self.session.scalars(
            select(Usuario).order_by(Usuario.id).offset(offset).limit(limite)
        ).all()
        return usuarios, total

    def existe_email(self, email: str) -> bool:
        consulta = select(Usuario.id).where(func.lower(Usuario.email) == email.lower())
        return self.session.scalar(consulta) is not None

    def criar(self, nome: str, email: str) -> Usuario:
        usuario = Usuario(nome=nome, email=email)
        self.session.add(usuario)
        self.session.flush()
        self.session.refresh(usuario)
        return usuario

    def contar_interacoes(self, usuario_id: int) -> tuple[int, int]:
        """(total de avaliações, total de visualizações)."""
        avaliacoes = self.session.scalar(
            select(func.count()).where(Avaliacao.usuario_id == usuario_id)
        )
        visualizacoes = self.session.scalar(
            select(func.count()).where(Visualizacao.usuario_id == usuario_id)
        )
        return avaliacoes or 0, visualizacoes or 0

    def historico(self, usuario_id: int) -> list[Interacao]:
        """Todos os filmes com que o usuário interagiu, com a nota quando houver."""
        notas = dict(
            self.session.execute(
                select(Avaliacao.filme_id, Avaliacao.nota).where(Avaliacao.usuario_id == usuario_id)
            )
            .tuples()
            .all()
        )
        assistidos = self.session.scalars(
            select(Visualizacao.filme_id).where(Visualizacao.usuario_id == usuario_id)
        ).all()
        filme_ids = sorted(set(assistidos) | notas.keys())
        return [Interacao(filme_id, notas.get(filme_id)) for filme_id in filme_ids]

    # --- avaliações ---

    def salvar_avaliacao(self, usuario_id: int, filme_id: int, nota: int) -> Avaliacao:
        """Cria ou atualiza a avaliação (upsert) e garante que o filme conste como assistido."""
        insercao = insert(Avaliacao).values(usuario_id=usuario_id, filme_id=filme_id, nota=nota)
        upsert = insercao.on_conflict_do_update(
            index_elements=[Avaliacao.usuario_id, Avaliacao.filme_id],
            set_={"nota": insercao.excluded.nota, "atualizado_em": func.now()},
        ).returning(Avaliacao.id)
        avaliacao_id = self.session.scalar(upsert)
        self.registrar_visualizacao(usuario_id, filme_id, atualizar_data=False)

        avaliacao = self.session.scalar(
            select(Avaliacao)
            .where(Avaliacao.id == avaliacao_id)
            .options(CARREGAR_FILME)
            .execution_options(populate_existing=True)
        )
        assert avaliacao is not None
        return avaliacao

    def remover_avaliacao(self, usuario_id: int, filme_id: int) -> bool:
        resultado = self.session.execute(
            delete(Avaliacao)
            .where(Avaliacao.usuario_id == usuario_id, Avaliacao.filme_id == filme_id)
            .returning(Avaliacao.id)
        )
        return resultado.first() is not None

    def listar_avaliacoes(
        self, usuario_id: int, offset: int, limite: int
    ) -> tuple[Sequence[Avaliacao], int]:
        filtro = Avaliacao.usuario_id == usuario_id
        total = self.session.scalar(select(func.count()).where(filtro)) or 0
        avaliacoes = self.session.scalars(
            select(Avaliacao)
            .where(filtro)
            .options(CARREGAR_FILME)
            .order_by(Avaliacao.atualizado_em.desc(), Avaliacao.id.desc())
            .offset(offset)
            .limit(limite)
        ).all()
        return avaliacoes, total

    # --- visualizações ---

    def registrar_visualizacao(
        self, usuario_id: int, filme_id: int, atualizar_data: bool = True
    ) -> Visualizacao:
        """Cria a visualização ou, se já existir, atualiza a data (quando atualizar_data=True)."""
        stmt = insert(Visualizacao).values(usuario_id=usuario_id, filme_id=filme_id)
        if atualizar_data:
            stmt = stmt.on_conflict_do_update(
                index_elements=[Visualizacao.usuario_id, Visualizacao.filme_id],
                set_={"assistido_em": func.now()},
            )
        else:
            stmt = stmt.on_conflict_do_nothing(
                index_elements=[Visualizacao.usuario_id, Visualizacao.filme_id]
            )
        self.session.execute(stmt)

        visualizacao = self.session.scalar(
            select(Visualizacao)
            .where(Visualizacao.usuario_id == usuario_id, Visualizacao.filme_id == filme_id)
            .options(CARREGAR_FILME_VISUALIZACAO)
            .execution_options(populate_existing=True)
        )
        assert visualizacao is not None
        return visualizacao

    def listar_visualizacoes(
        self, usuario_id: int, offset: int, limite: int
    ) -> tuple[Sequence[Visualizacao], int]:
        filtro = Visualizacao.usuario_id == usuario_id
        total = self.session.scalar(select(func.count()).where(filtro)) or 0
        visualizacoes = self.session.scalars(
            select(Visualizacao)
            .where(filtro)
            .options(CARREGAR_FILME_VISUALIZACAO)
            .order_by(Visualizacao.assistido_em.desc(), Visualizacao.id.desc())
            .offset(offset)
            .limit(limite)
        ).all()
        return visualizacoes, total

    def filme_existe(self, filme_id: int) -> bool:
        return self.session.scalar(select(Filme.id).where(Filme.id == filme_id)) is not None
