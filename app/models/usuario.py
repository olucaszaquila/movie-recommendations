from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.filme import Filme


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Avaliacao(Base):
    """Nota explícita (1 a 5 estrelas) de um usuário para um filme. Uma por par usuário/filme."""

    __tablename__ = "avaliacoes"
    __table_args__ = (
        UniqueConstraint("usuario_id", "filme_id"),
        CheckConstraint("nota BETWEEN 1 AND 5", name="nota_entre_1_e_5"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"))
    filme_id: Mapped[int] = mapped_column(ForeignKey("filmes.id", ondelete="CASCADE"), index=True)
    nota: Mapped[int] = mapped_column(SmallInteger)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    filme: Mapped[Filme] = relationship()


class Visualizacao(Base):
    """Registro de que o usuário assistiu a um filme (sinal implícito, independente de nota)."""

    __tablename__ = "visualizacoes"
    __table_args__ = (UniqueConstraint("usuario_id", "filme_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"))
    filme_id: Mapped[int] = mapped_column(ForeignKey("filmes.id", ondelete="CASCADE"), index=True)
    assistido_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    filme: Mapped[Filme] = relationship()
