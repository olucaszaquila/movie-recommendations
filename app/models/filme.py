import enum
from datetime import date

from sqlalchemy import (
    Column,
    Date,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Table,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

filme_genero = Table(
    "filme_genero",
    Base.metadata,
    Column("filme_id", ForeignKey("filmes.id", ondelete="CASCADE"), primary_key=True),
    Column("genero_id", ForeignKey("generos.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class PapelCredito(enum.StrEnum):
    ATOR = "ator"
    DIRETOR = "diretor"


class Genero(Base):
    __tablename__ = "generos"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    nome: Mapped[str] = mapped_column(String(50), unique=True)


class Pessoa(Base):
    """Ator, atriz ou diretor(a). O id é o mesmo do TMDB."""

    __tablename__ = "pessoas"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    nome: Mapped[str] = mapped_column(String(200))


class Credito(Base):
    """Participação de uma pessoa em um filme, como ator ou diretor."""

    __tablename__ = "creditos"

    filme_id: Mapped[int] = mapped_column(
        ForeignKey("filmes.id", ondelete="CASCADE"), primary_key=True
    )
    pessoa_id: Mapped[int] = mapped_column(
        ForeignKey("pessoas.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    papel: Mapped[PapelCredito] = mapped_column(
        Enum(PapelCredito, name="papel_credito", values_callable=lambda e: [m.value for m in e]),
        primary_key=True,
    )
    # Posição no elenco (0 = protagonista). Para diretores é sempre 0.
    ordem: Mapped[int] = mapped_column(SmallInteger, default=0)

    pessoa: Mapped[Pessoa] = relationship()


class Filme(Base):
    __tablename__ = "filmes"
    __table_args__ = (
        # Busca por trecho do título (ILIKE '%...%') usa índice trigram.
        Index(
            "ix_filmes_titulo_trgm",
            "titulo",
            postgresql_using="gin",
            postgresql_ops={"titulo": "gin_trgm_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    titulo: Mapped[str] = mapped_column(String(300))
    titulo_original: Mapped[str] = mapped_column(String(300))
    sinopse: Mapped[str | None] = mapped_column(Text)
    data_lancamento: Mapped[date | None] = mapped_column(Date, index=True)
    duracao_minutos: Mapped[int | None] = mapped_column(Integer)
    idioma_original: Mapped[str] = mapped_column(String(10))
    popularidade: Mapped[float] = mapped_column(Float, index=True)
    nota_media: Mapped[float] = mapped_column(Float)
    total_votos: Mapped[int] = mapped_column(Integer)

    generos: Mapped[list[Genero]] = relationship(secondary=filme_genero, order_by=Genero.nome)
    creditos: Mapped[list[Credito]] = relationship(
        order_by=Credito.ordem, cascade="all, delete-orphan"
    )

    @property
    def diretores(self) -> list[Pessoa]:
        return [c.pessoa for c in self.creditos if c.papel is PapelCredito.DIRETOR]

    @property
    def elenco(self) -> list[Pessoa]:
        return [c.pessoa for c in self.creditos if c.papel is PapelCredito.ATOR]
