from app.recommender.avaliacao_offline import MINIMO_INTERACOES, avaliar, dividir
from app.recommender.dados import DadosRecomendacao
from app.recommender.hibrido import PesosHibrido
from app.recommender.historico import Interacao


def test_dividir_esconde_a_fracao_pedida_e_preserva_usuarios_com_pouco_historico() -> None:
    interacoes = {
        1: [Interacao(f, 4) for f in range(20)],
        2: [Interacao(f, 4) for f in range(MINIMO_INTERACOES - 1)],
    }

    treino, teste = dividir(interacoes, fracao_teste=0.2, semente=1)

    assert len(teste[1]) == 4
    assert len(treino[1]) == 16
    assert set(treino[1]).isdisjoint(teste[1])
    assert 2 not in teste
    assert len(treino[2]) == MINIMO_INTERACOES - 1


def test_dividir_e_reprodutivel() -> None:
    interacoes = {1: [Interacao(f, 3) for f in range(30)]}

    assert dividir(interacoes, 0.2, semente=7) == dividir(interacoes, 0.2, semente=7)


def test_avaliar_calcula_metricas_entre_zero_e_um(dados: DadosRecomendacao) -> None:
    interacoes = {
        u: [Interacao(f, 5 if (f + u) % 2 else 2) for f in range(1, 9)] + [Interacao(9, None)] * 2
        for u in range(1, 6)
    }

    resultado = avaliar(dados, interacoes, {"padrão": PesosHibrido(), "aleatório": None}, k=3)

    for metricas in resultado.values():
        assert 0.0 <= metricas.precisao <= 1.0
        assert 0.0 <= metricas.revocacao <= 1.0
        assert 0.0 <= metricas.cobertura <= 1.0
