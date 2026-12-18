import numpy as np
import pytest

from app.recommender.dados import DadosRecomendacao
from app.recommender.hibrido import (
    Estrategia,
    PesosHibrido,
    Recomendacao,
    favoritos,
    recomendar,
)
from app.recommender.historico import Interacao
from app.recommender.modelo import Bloco, ModeloRecomendacao, construir_modelo
from tests.catalogo import CAINE, NOLAN, TERROR

SO_CONTEUDO = PesosHibrido(conteudo=1.0, colaborativo=0.0, popularidade=0.0)
SO_COLABORATIVO = PesosHibrido(
    conteudo=0.0, colaborativo=1.0, popularidade=0.0, avaliacoes_para_colaborativo_pleno=0
)


def ids(resultado_itens: list[Recomendacao]) -> list[int]:
    return [item.filme_id for item in resultado_itens]


def test_usuario_sem_historico_recebe_os_mais_bem_avaliados(modelo: ModeloRecomendacao) -> None:
    resultado = recomendar(modelo, historico=[], limite=3)

    assert resultado.estrategia is Estrategia.POPULARIDADE
    assert ids(resultado.itens)[0] == 8  # "Clássico": nota 8,7 com 20 mil votos
    assert "mais bem avaliados" in resultado.itens[0].motivo


def test_filme_fora_do_catalogo_no_historico_e_ignorado(modelo: ModeloRecomendacao) -> None:
    resultado = recomendar(modelo, [Interacao(filme_id=999, nota=5)], limite=3)

    assert resultado.estrategia is Estrategia.POPULARIDADE


def test_nunca_recomenda_filmes_ja_vistos(modelo: ModeloRecomendacao) -> None:
    historico = [Interacao(1, 5), Interacao(4, None)]

    resultado = recomendar(modelo, historico, limite=10)

    assert {1, 4}.isdisjoint(ids(resultado.itens))
    assert len(resultado.itens) == modelo.total_filmes - 2


def test_fa_de_um_diretor_recebe_os_outros_filmes_dele(modelo: ModeloRecomendacao) -> None:
    historico = [Interacao(1, 5), Interacao(2, 5)]

    resultado = recomendar(modelo, historico, limite=3, pesos=SO_CONTEUDO)

    assert ids(resultado.itens)[0] == 3  # "Nolan C", o filme do Nolan que falta
    assert "Christopher Nolan" in resultado.itens[0].motivo


def test_nota_baixa_afasta_filmes_parecidos(modelo: ModeloRecomendacao) -> None:
    historico = [Interacao(4, 1)]  # detestou "Romance A"

    ordem = ids(recomendar(modelo, historico, limite=10, pesos=SO_CONTEUDO).itens)

    assert ordem[-1] == 5  # "Romance B" (mesmo gênero e diretora) vai para o fim da lista


def test_colaborativo_sugere_o_que_usuarios_parecidos_gostaram(
    modelo: ModeloRecomendacao,
) -> None:
    # Quem gostou de "Nolan A" (usuários 1 e 2) também gostou de "Terror A", embora os
    # filmes não tenham nada em comum no conteúdo.
    resultado = recomendar(modelo, [Interacao(1, 5)], limite=2, pesos=SO_COLABORATIVO)

    assert 6 in ids(resultado.itens)
    terror = next(i for i in resultado.itens if i.filme_id == 6)
    assert terror.motivo == "Quem gostou de Nolan A também gostou deste filme."


def test_filtro_por_genero(modelo: ModeloRecomendacao) -> None:
    resultado = recomendar(modelo, [Interacao(1, 5)], limite=10, genero_id=TERROR)

    assert ids(resultado.itens) == [6]


def test_componentes_somam_o_score(modelo: ModeloRecomendacao) -> None:
    resultado = recomendar(modelo, [Interacao(1, 5), Interacao(4, 2)], limite=5)

    for item in resultado.itens:
        c = item.componentes
        assert item.score == pytest.approx(c.conteudo + c.colaborativo + c.popularidade, abs=1e-3)


def test_resultado_ordenado_por_score(modelo: ModeloRecomendacao) -> None:
    scores = [i.score for i in recomendar(modelo, [Interacao(1, 4)], limite=10).itens]

    assert scores == sorted(scores, reverse=True)


def test_favoritos_exigem_mais_de_um_filme_para_pessoas(modelo: ModeloRecomendacao) -> None:
    historico = [Interacao(1, 5), Interacao(2, 5), Interacao(4, 1)]

    preferidos = favoritos(modelo, historico)

    assert [f.id for f in preferidos[Bloco.DIRETOR]] == [NOLAN]
    # Michael Caine está em dois filmes bem avaliados; Christian Bale, em só um.
    assert [f.id for f in preferidos[Bloco.ATOR]] == [CAINE]
    assert preferidos[Bloco.GENERO][0].nome == "Ação"
    assert "Romance" not in {f.nome for f in preferidos[Bloco.GENERO]}


def test_peso_do_colaborativo_cresce_com_o_numero_de_avaliacoes() -> None:
    pesos = PesosHibrido(conteudo=0.5, colaborativo=0.4, popularidade=0.1)

    assert pesos.efetivos(0) == pytest.approx((0.9, 0.0, 0.1))
    assert pesos.efetivos(15) == pytest.approx((0.5, 0.4, 0.1))
    assert pesos.efetivos(100) == pytest.approx((0.5, 0.4, 0.1))
    assert sum(pesos.efetivos(7)) == pytest.approx(1.0)


def test_popularidade_desconfia_de_notas_com_poucos_votos(dados: DadosRecomendacao) -> None:
    from dataclasses import replace

    filmes = list(dados.filmes)
    filmes[0] = replace(filmes[0], nota_media=10.0, total_votos=2)  # nota 10, mas só 2 votos
    modelo = construir_modelo(replace(dados, filmes=filmes))

    popularidade = dict(zip(modelo.filme_ids.tolist(), modelo.popularidade, strict=True))
    assert popularidade[8] > popularidade[1]  # 8,7 com 20 mil votos vence 10 com 2 votos


def test_matriz_de_similaridade_e_simetrica_sem_diagonal_e_sem_negativos(
    modelo: ModeloRecomendacao,
) -> None:
    similaridade = modelo.similaridade.toarray()

    assert np.allclose(similaridade, similaridade.T)
    assert np.all(np.diag(similaridade) == 0)
    assert np.all(similaridade >= 0)


def test_genero_por_nome_ignora_maiusculas(modelo: ModeloRecomendacao) -> None:
    assert modelo.genero_por_nome("  terror ") == TERROR
    assert modelo.genero_por_nome("inexistente") is None


def test_modelo_com_catalogo_vazio_nao_quebra() -> None:
    modelo = construir_modelo(DadosRecomendacao(filmes=[], generos={}, pessoas={}))

    assert recomendar(modelo, [], limite=5).itens == []
