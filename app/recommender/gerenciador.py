"""Mantém o modelo atual em memória e o reconstrói quando os dados mudam."""

import logging
import threading
import time
from collections.abc import Callable, Hashable

from app.recommender.dados import DadosRecomendacao
from app.recommender.modelo import ModeloRecomendacao, construir_modelo

logger = logging.getLogger(__name__)


class GerenciadorModelo:
    """Guarda o modelo vigente e troca por um novo de forma atômica.

    A reconstrução roda fora do caminho da requisição (na inicialização e numa tarefa
    periódica). As requisições sempre leem a referência atual, então nunca esperam o modelo
    ser recalculado. `assinatura` é uma consulta barata (ex.: total e data da última
    avaliação) que diz se vale a pena reconstruir.
    """

    def __init__(
        self,
        carregar_dados: Callable[[], DadosRecomendacao],
        assinatura: Callable[[], Hashable],
    ) -> None:
        self._carregar_dados = carregar_dados
        self._assinatura = assinatura
        self._lock = threading.Lock()
        self._modelo: ModeloRecomendacao | None = None
        self._assinatura_modelo: Hashable = None

    def atual(self) -> ModeloRecomendacao:
        return self._modelo or self.atualizar()

    def atualizar(self, forcar: bool = False) -> ModeloRecomendacao:
        with self._lock:
            assinatura = self._assinatura()
            if not forcar and self._modelo is not None and assinatura == self._assinatura_modelo:
                return self._modelo

            inicio = time.perf_counter()
            modelo = construir_modelo(self._carregar_dados())
            self._modelo, self._assinatura_modelo = modelo, assinatura
            logger.info(
                "Modelo de recomendação %s construído em %.2fs (%d filmes).",
                modelo.versao,
                time.perf_counter() - inicio,
                modelo.total_filmes,
            )
            return modelo
