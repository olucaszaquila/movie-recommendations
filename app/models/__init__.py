"""Models do SQLAlchemy. Importar este pacote registra todas as tabelas em Base.metadata."""

from app.models.base import Base
from app.models.filme import Credito, Filme, Genero, PapelCredito, Pessoa, filme_genero
from app.models.usuario import Avaliacao, Usuario, Visualizacao

__all__ = [
    "Avaliacao",
    "Base",
    "Credito",
    "Filme",
    "Genero",
    "PapelCredito",
    "Pessoa",
    "Usuario",
    "Visualizacao",
    "filme_genero",
]
