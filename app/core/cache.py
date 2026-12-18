"""Cache em memória com expiração, agrupado por usuário.

Agrupar por usuário permite invalidar de uma vez todas as entradas de alguém (por exemplo,
quando ele avalia um filme), sem varrer o cache inteiro. Em produção, com várias instâncias
da API, isto seria trocado por um cache compartilhado (Redis) com a mesma interface.
"""

import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Hashable


class CachePorUsuario[V]:
    def __init__(
        self,
        ttl_segundos: float,
        max_usuarios: int,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ttl = ttl_segundos
        self._max_usuarios = max_usuarios
        self._relogio = relogio
        self._lock = threading.Lock()
        # usuario_id -> {chave: (expira_em, valor)}; a ordem do OrderedDict é a de uso (LRU).
        self._dados: OrderedDict[int, dict[Hashable, tuple[float, V]]] = OrderedDict()

    def obter(self, usuario_id: int, chave: Hashable) -> V | None:
        with self._lock:
            entradas = self._dados.get(usuario_id)
            if entradas is None or chave not in entradas:
                return None
            expira_em, valor = entradas[chave]
            if expira_em <= self._relogio():
                del entradas[chave]
                return None
            self._dados.move_to_end(usuario_id)
            return valor

    def guardar(self, usuario_id: int, chave: Hashable, valor: V) -> None:
        with self._lock:
            entradas = self._dados.setdefault(usuario_id, {})
            entradas[chave] = (self._relogio() + self._ttl, valor)
            self._dados.move_to_end(usuario_id)
            while len(self._dados) > self._max_usuarios:
                self._dados.popitem(last=False)

    def invalidar(self, usuario_id: int) -> None:
        with self._lock:
            self._dados.pop(usuario_id, None)

    def limpar(self) -> None:
        with self._lock:
            self._dados.clear()
