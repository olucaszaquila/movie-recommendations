import math

from pydantic import BaseModel, Field


class Pagina[T](BaseModel):
    """Resultado paginado."""

    itens: list[T]
    total: int = Field(description="Total de itens que atendem aos filtros.")
    pagina: int = Field(description="Página atual (começa em 1).")
    tamanho: int = Field(description="Quantidade máxima de itens por página.")
    total_paginas: int

    @classmethod
    def criar(cls, itens: list[T], total: int, pagina: int, tamanho: int) -> "Pagina[T]":
        return cls(
            itens=itens,
            total=total,
            pagina=pagina,
            tamanho=tamanho,
            total_paginas=math.ceil(total / tamanho) if total else 0,
        )
