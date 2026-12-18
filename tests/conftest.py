import pytest

from app.recommender.dados import DadosRecomendacao
from app.recommender.modelo import ModeloRecomendacao, construir_modelo
from tests.catalogo import criar_dados


@pytest.fixture(scope="session")
def dados() -> DadosRecomendacao:
    return criar_dados()


@pytest.fixture(scope="session")
def modelo(dados: DadosRecomendacao) -> ModeloRecomendacao:
    return construir_modelo(dados)
