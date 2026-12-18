from typing import Any

from pydantic import BaseModel, Field


class Erro(BaseModel):
    detail: str = Field(examples=["Filme 123 não encontrado."])


RESPOSTA_404: dict[int | str, dict[str, Any]] = {
    404: {"model": Erro, "description": "Recurso não encontrado."}
}
RESPOSTA_409: dict[int | str, dict[str, Any]] = {
    409: {"model": Erro, "description": "Conflito com um registro existente."}
}
RESPOSTA_422_DOMINIO: dict[int | str, dict[str, Any]] = {
    422: {"description": "Parâmetro inválido (formato ou valor inexistente, como um gênero)."}
}
