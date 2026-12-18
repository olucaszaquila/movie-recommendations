"""Recomendação híbrida: conteúdo + colaborativo + popularidade.

score(filme) = w_conteudo * conteudo + w_colaborativo * colaborativo + w_popularidade * popularidade

- conteudo: cosseno entre o filme e o perfil do usuário, bloco a bloco (gêneros, diretores,
  atores). O perfil é a soma dos filmes do histórico, cada um pesado pela nota que recebeu
  (nota baixa pesa negativo, empurrando o perfil para longe daquelas características).
- colaborativo: soma das similaridades item-item entre o filme e os filmes do histórico,
  também pesada pelas notas; reescalado para -1 a 1.
- popularidade: nota ponderada pelos votos do TMDB (0 a 1).

O peso do colaborativo cresce com o número de avaliações do usuário: com poucas notas, os
vizinhos são pouco confiáveis e o conteúdo domina. Sem histórico (cold start), a recomendação
é só por popularidade.
"""

import enum
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from app.recommender.historico import Interacao
from app.recommender.modelo import Bloco, ModeloRecomendacao

# Peso de cada interação no perfil do usuário. A nota 3 é levemente positiva (o usuário
# escolheu assistir), e assistir sem avaliar conta como interesse moderado.
PESO_NOTA: dict[int, float] = {1: -1.0, 2: -0.5, 3: 0.25, 4: 1.0, 5: 1.5}
PESO_SO_ASSISTIU = 0.5

# Peso de cada bloco de características dentro do score de conteúdo.
PESOS_BLOCOS: dict[Bloco, float] = {Bloco.GENERO: 0.5, Bloco.DIRETOR: 0.25, Bloco.ATOR: 0.25}

# Fator aplicado a diretores e atores ao escolher o motivo exibido (ver _motivo_conteudo).
PREFERENCIA_MOTIVO_PESSOA = 2.0


class Estrategia(enum.StrEnum):
    HIBRIDA = "hibrida"
    POPULARIDADE = "popularidade"


@dataclass(frozen=True, slots=True)
class PesosHibrido:
    # Padrão escolhido pela avaliação offline (python -m app.recommender.avaliacao_offline):
    # melhor taxa de acerto sem sacrificar a diversidade (cobertura do catálogo).
    conteudo: float = 0.7
    colaborativo: float = 0.2
    popularidade: float = 0.1
    # Com quantas avaliações o colaborativo atinge o peso máximo (0 = sempre peso máximo).
    avaliacoes_para_colaborativo_pleno: int = 15

    def efetivos(self, total_avaliacoes: int) -> tuple[float, float, float]:
        """(conteúdo, colaborativo, popularidade) para um usuário com essa quantidade de notas.

        O que o colaborativo ainda não ganhou de peso fica com o conteúdo.
        """
        if self.avaliacoes_para_colaborativo_pleno <= 0:
            rampa = 1.0
        else:
            rampa = min(1.0, total_avaliacoes / self.avaliacoes_para_colaborativo_pleno)
        colaborativo = self.colaborativo * rampa
        conteudo = self.conteudo + (self.colaborativo - colaborativo)
        return conteudo, colaborativo, self.popularidade


@dataclass(frozen=True, slots=True)
class Componentes:
    conteudo: float
    colaborativo: float
    popularidade: float


@dataclass(frozen=True, slots=True)
class Recomendacao:
    filme_id: int
    score: float
    motivo: str
    componentes: Componentes


@dataclass(frozen=True, slots=True)
class ResultadoRecomendacao:
    estrategia: Estrategia
    itens: list[Recomendacao]


@dataclass(frozen=True, slots=True)
class Favorito:
    id: int
    nome: str
    peso: float


@dataclass(eq=False)
class _Sinais:
    """Sinais intermediários de um usuário, reaproveitados para pontuar e para explicar."""

    pesos_historico: dict[int, float]  # posição do filme -> peso da interação
    perfis: dict[Bloco, NDArray[np.float64]]  # perfil normalizado por bloco
    conteudo_por_bloco: dict[Bloco, NDArray[np.float64]]
    conteudo: NDArray[np.float64]
    colaborativo: NDArray[np.float64]


def peso_interacao(interacao: Interacao) -> float:
    return PESO_SO_ASSISTIU if interacao.nota is None else PESO_NOTA[interacao.nota]


def recomendar(
    modelo: ModeloRecomendacao,
    historico: list[Interacao],
    limite: int,
    pesos: PesosHibrido | None = None,
    genero_id: int | None = None,
) -> ResultadoRecomendacao:
    pesos = pesos or PesosHibrido()
    posicoes, pesos_hist = _historico_no_modelo(modelo, historico)

    candidatos = np.ones(modelo.total_filmes, dtype=bool)
    candidatos[posicoes] = False  # nunca recomenda o que o usuário já viu
    if genero_id is not None:
        candidatos &= modelo.mascara_genero(genero_id)

    zeros = np.zeros(modelo.total_filmes)
    if len(posicoes) == 0:
        estrategia = Estrategia.POPULARIDADE
        sinais = None
        conteudo, colaborativo, popularidade = zeros, zeros, modelo.popularidade
    else:
        estrategia = Estrategia.HIBRIDA
        sinais = _calcular_sinais(modelo, posicoes, pesos_hist)
        total_avaliacoes = sum(1 for i in historico if i.nota is not None)
        w_cont, w_colab, w_pop = pesos.efetivos(total_avaliacoes)
        conteudo = w_cont * sinais.conteudo
        colaborativo = w_colab * sinais.colaborativo
        popularidade = w_pop * modelo.popularidade

    score = conteudo + colaborativo + popularidade
    itens = []
    for posicao in _melhores(score, candidatos, limite):
        componentes = Componentes(
            conteudo=round(float(conteudo[posicao]), 4),
            colaborativo=round(float(colaborativo[posicao]), 4),
            popularidade=round(float(popularidade[posicao]), 4),
        )
        itens.append(
            Recomendacao(
                filme_id=int(modelo.filme_ids[posicao]),
                score=round(float(score[posicao]), 4),
                motivo=_explicar(modelo, posicao, sinais, componentes),
                componentes=componentes,
            )
        )
    return ResultadoRecomendacao(estrategia=estrategia, itens=itens)


def favoritos(
    modelo: ModeloRecomendacao, historico: list[Interacao], quantidade: int = 5
) -> dict[Bloco, list[Favorito]]:
    """Gêneros, diretores e atores de que o usuário mais gosta, segundo suas notas.

    Pessoas só entram se aparecerem em pelo menos 2 filmes bem avaliados, para que um único
    filme nota 5 não transforme todo o seu elenco em "favorito".
    """
    posicoes, pesos_hist = _historico_no_modelo(modelo, historico)
    resultado: dict[Bloco, list[Favorito]] = {bloco: [] for bloco in Bloco}
    if len(posicoes) == 0:
        return resultado

    gostou = (pesos_hist > 0).astype(np.float64)
    for bloco, features in modelo.blocos.items():
        if features.presenca.shape[1] == 0:
            continue
        presenca = features.presenca[posicoes]
        soma = np.asarray(presenca.T @ pesos_hist).ravel()
        filmes_que_gostou = np.asarray(presenca.T @ gostou).ravel()
        minimo = 1 if bloco is Bloco.GENERO else 2
        elegiveis = np.flatnonzero((soma > 0) & (filmes_que_gostou >= minimo))
        melhores = elegiveis[np.argsort(-soma[elegiveis], kind="stable")[:quantidade]]
        resultado[bloco] = [
            Favorito(
                id=int(features.ids[c]),
                nome=features.nomes[int(features.ids[c])],
                peso=round(float(soma[c]), 2),
            )
            for c in melhores
        ]
    return resultado


def _historico_no_modelo(
    modelo: ModeloRecomendacao, historico: list[Interacao]
) -> tuple[NDArray[np.int64], NDArray[np.float64]]:
    """Posições (nas matrizes) e pesos dos filmes do histórico que existem no modelo."""
    pares = [
        (modelo.indice[i.filme_id], peso_interacao(i))
        for i in historico
        if i.filme_id in modelo.indice
    ]
    posicoes = np.asarray([p for p, _ in pares], dtype=np.int64)
    pesos = np.asarray([w for _, w in pares], dtype=np.float64)
    return posicoes, pesos


def _calcular_sinais(
    modelo: ModeloRecomendacao, posicoes: NDArray[np.int64], pesos: NDArray[np.float64]
) -> _Sinais:
    total = modelo.total_filmes
    perfis: dict[Bloco, NDArray[np.float64]] = {}
    conteudo_por_bloco: dict[Bloco, NDArray[np.float64]] = {}
    conteudo = np.zeros(total)

    for bloco, peso_bloco in PESOS_BLOCOS.items():
        features = modelo.blocos[bloco]
        if features.matriz.shape[1] == 0:
            perfis[bloco] = np.zeros(0)
            conteudo_por_bloco[bloco] = np.zeros(total)
            continue
        perfil = np.asarray(features.matriz[posicoes].T @ pesos).ravel()
        norma = np.linalg.norm(perfil)
        if norma > 0:
            perfil = perfil / norma
        similaridade = np.asarray(features.matriz @ perfil).ravel()
        perfis[bloco] = perfil
        conteudo_por_bloco[bloco] = similaridade
        conteudo += peso_bloco * similaridade

    vetor_historico = np.zeros(total)
    vetor_historico[posicoes] = pesos
    colaborativo = np.asarray(modelo.similaridade @ vetor_historico).ravel()
    maximo = np.abs(colaborativo).max() if total else 0.0
    if maximo > 0:
        colaborativo = colaborativo / maximo

    return _Sinais(
        pesos_historico=dict(zip(posicoes.tolist(), pesos.tolist(), strict=True)),
        perfis=perfis,
        conteudo_por_bloco=conteudo_por_bloco,
        conteudo=conteudo,
        colaborativo=colaborativo,
    )


def _melhores(score: NDArray[np.float64], candidatos: NDArray[np.bool_], limite: int) -> list[int]:
    posicoes = np.flatnonzero(candidatos)
    if len(posicoes) == 0 or limite <= 0:
        return []
    # Ordena por score decrescente; empates resolvidos pela posição (estável e determinístico).
    ordem = np.argsort(-score[posicoes], kind="stable")[:limite]
    return [int(p) for p in posicoes[ordem]]


def _explicar(
    modelo: ModeloRecomendacao, posicao: int, sinais: _Sinais | None, componentes: Componentes
) -> str:
    if sinais is None:
        return "Entre os filmes mais bem avaliados do catálogo."

    if componentes.colaborativo > 0 and componentes.colaborativo >= componentes.conteudo:
        vizinho = _vizinho_que_explica(modelo, posicao, sinais)
        if vizinho is not None:
            return f"Quem gostou de {modelo.titulos[vizinho]} também gostou deste filme."

    if componentes.conteudo > 0:
        motivo = _motivo_conteudo(modelo, posicao, sinais)
        if motivo:
            return motivo

    return "Popular e bem avaliado, com boa chance de agradar."


def _vizinho_que_explica(modelo: ModeloRecomendacao, posicao: int, sinais: _Sinais) -> int | None:
    """O filme do histórico que mais contribuiu para o score colaborativo deste filme."""
    linha = modelo.similaridade[[posicao]]
    melhor, melhor_valor = None, 0.0
    for vizinho, similaridade in zip(linha.indices, linha.data, strict=True):
        valor = similaridade * sinais.pesos_historico.get(int(vizinho), 0.0)
        if valor > melhor_valor:
            melhor, melhor_valor = int(vizinho), valor
    return melhor


def _motivo_conteudo(modelo: ModeloRecomendacao, posicao: int, sinais: _Sinais) -> str | None:
    """Explica pelo bloco (gênero, diretor ou ator) que mais contribuiu para o score.

    Diretores e atores têm preferência quando contribuem com pelo menos metade do que o
    gênero contribui: "Dirigido por Christopher Nolan" convence mais que "você gosta de Ação".
    """
    contribuicoes = {
        bloco: PESOS_BLOCOS[bloco] * float(sinais.conteudo_por_bloco[bloco][posicao])
        for bloco in PESOS_BLOCOS
    }
    relevancia = {
        bloco: valor * (1.0 if bloco is Bloco.GENERO else PREFERENCIA_MOTIVO_PESSOA)
        for bloco, valor in contribuicoes.items()
    }
    for bloco in sorted(relevancia, key=lambda b: relevancia[b], reverse=True):
        if contribuicoes[bloco] <= 0:
            break
        nomes = _caracteristicas_em_comum(modelo, bloco, posicao, sinais)
        if not nomes:
            continue
        if bloco is Bloco.DIRETOR:
            return f"Dirigido por {nomes[0]}, de outros filmes que você avaliou bem."
        if bloco is Bloco.ATOR:
            return f"Com {nomes[0]}, do elenco de filmes que você curtiu."
        return f"Porque você gosta de {' e '.join(nomes[:2])}."
    return None


def _caracteristicas_em_comum(
    modelo: ModeloRecomendacao, bloco: Bloco, posicao: int, sinais: _Sinais
) -> list[str]:
    """Nomes das características do filme que mais pesam a favor no perfil, em ordem."""
    features = modelo.blocos[bloco]
    linha = features.matriz[[posicao]]
    perfil = sinais.perfis[bloco]
    contribuicao = linha.data * perfil[linha.indices]
    ordem = np.argsort(-contribuicao, kind="stable")
    return [
        features.nomes[int(features.ids[linha.indices[i]])] for i in ordem if contribuicao[i] > 0
    ]
