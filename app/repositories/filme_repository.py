import enum
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql.elements import ColumnElement

from app.models import Credito, Filme, Genero


class OrdenacaoFilmes(enum.StrEnum):
    POPULARIDADE = "popularidade"
    NOTA = "nota"
    TITULO = "titulo"
    LANCAMENTO = "lancamento"


@dataclass(frozen=True, slots=True)
class FiltroFilmes:
    genero: str | None = None
    busca: str | None = None
    ano: int | None = None


# Carrega gêneros e créditos (com a pessoa) em consultas extras por lote, evitando N+1.
CARREGAR_RELACOES = (
    selectinload(Filme.generos),
    selectinload(Filme.creditos).selectinload(Credito.pessoa),
)

ORDENACOES: dict[OrdenacaoFilmes, tuple[ColumnElement[Any], ...]] = {
    OrdenacaoFilmes.POPULARIDADE: (Filme.popularidade.desc(),),
    OrdenacaoFilmes.NOTA: (Filme.nota_media.desc(), Filme.total_votos.desc()),
    OrdenacaoFilmes.TITULO: (Filme.titulo.asc(),),
    OrdenacaoFilmes.LANCAMENTO: (Filme.data_lancamento.desc().nulls_last(),),
}


class FilmeRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def listar(
        self, filtro: FiltroFilmes, ordenacao: OrdenacaoFilmes, offset: int, limite: int
    ) -> tuple[Sequence[Filme], int]:
        consulta = _aplicar_filtro(select(Filme), filtro)
        total = self.session.scalar(select(func.count()).select_from(consulta.subquery())) or 0

        filmes = self.session.scalars(
            consulta.options(*CARREGAR_RELACOES)
            .order_by(*ORDENACOES[ordenacao], Filme.id)
            .offset(offset)
            .limit(limite)
        ).all()
        return filmes, total

    def obter(self, filme_id: int) -> Filme | None:
        return self.session.get(Filme, filme_id, options=CARREGAR_RELACOES)

    def obter_varios(self, filme_ids: list[int]) -> dict[int, Filme]:
        if not filme_ids:
            return {}
        filmes = self.session.scalars(
            select(Filme).where(Filme.id.in_(filme_ids)).options(*CARREGAR_RELACOES)
        ).all()
        return {f.id: f for f in filmes}

    def listar_generos(self) -> Sequence[Genero]:
        return self.session.scalars(select(Genero).order_by(Genero.nome)).all()


def _aplicar_filtro(consulta: Select[Filme], filtro: FiltroFilmes) -> Select[Filme]:
    if filtro.genero:
        consulta = consulta.where(
            Filme.generos.any(func.lower(Genero.nome) == filtro.genero.strip().lower())
        )
    if filtro.busca:
        # ILIKE direto na coluna para aproveitar o índice trigram (ix_filmes_titulo_trgm).
        consulta = consulta.where(
            Filme.titulo.ilike(f"%{_escapar_like(filtro.busca)}%", escape="\\")
        )
    if filtro.ano:
        # Intervalo de datas (em vez de EXTRACT(YEAR)) para usar o índice de data_lancamento.
        consulta = consulta.where(
            Filme.data_lancamento.between(date(filtro.ano, 1, 1), date(filtro.ano, 12, 31))
        )
    return consulta


def _escapar_like(texto: str) -> str:
    return texto.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
