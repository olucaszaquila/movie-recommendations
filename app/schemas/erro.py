from typing import Any

from pydantic import BaseModel, Field


class Erro(BaseModel):
    detail: str = Field(examples=["Filme 123 não encontrado."])


RESPOSTA_404: dict[int | str, dict[str, Any]] = {
    404: {"model": Erro, "description": "Recurso não encontrado."}
}
