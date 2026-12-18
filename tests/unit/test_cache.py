from app.core.cache import CachePorUsuario


class RelogioFalso:
    def __init__(self) -> None:
        self.agora = 0.0

    def __call__(self) -> float:
        return self.agora


def test_guarda_e_expira_depois_do_ttl() -> None:
    relogio = RelogioFalso()
    cache = CachePorUsuario[str](ttl_segundos=10, max_usuarios=10, relogio=relogio)

    cache.guardar(1, "chave", "valor")
    relogio.agora = 9.9
    assert cache.obter(1, "chave") == "valor"

    relogio.agora = 10.0
    assert cache.obter(1, "chave") is None


def test_invalidar_remove_todas_as_entradas_do_usuario() -> None:
    cache = CachePorUsuario[str](ttl_segundos=60, max_usuarios=10)
    cache.guardar(1, "a", "x")
    cache.guardar(1, "b", "y")
    cache.guardar(2, "a", "z")

    cache.invalidar(1)

    assert cache.obter(1, "a") is None
    assert cache.obter(1, "b") is None
    assert cache.obter(2, "a") == "z"


def test_descarta_o_usuario_usado_ha_mais_tempo_quando_lota() -> None:
    cache = CachePorUsuario[str](ttl_segundos=60, max_usuarios=2)
    cache.guardar(1, "k", "um")
    cache.guardar(2, "k", "dois")
    cache.obter(1, "k")  # usuário 1 passa a ser o mais recente

    cache.guardar(3, "k", "tres")

    assert cache.obter(2, "k") is None
    assert cache.obter(1, "k") == "um"
    assert cache.obter(3, "k") == "tres"
