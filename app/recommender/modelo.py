"""Construção do modelo de recomendação a partir do catálogo e das avaliações.

O modelo é um retrato imutável, calculado uma vez e reutilizado em todas as requisições:

- Para cada filme, três vetores de características (gêneros, diretores e atores principais),
  ponderados por IDF: características raras (um diretor específico) pesam mais que
  características comuns (o gênero Drama). Cada vetor é normalizado, para que o cosseno
  entre um filme e o perfil do usuário fique entre -1 e 1.
- A matriz de similaridade item-item da filtragem colaborativa (ver colaborativo.py).
- Um índice de popularidade de cada filme, usado como desempate e para usuários sem histórico.
"""

import enum
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np
import scipy.sparse as sp
from numpy.typing import NDArray

from app.recommender.colaborativo import similaridade_itens
from app.recommender.dados import PAPEL_DIRETOR, DadosRecomendacao, FilmeInfo
from app.recommender.matrizes import normalizar_linhas

# Quantos atores do elenco (por ordem de crédito) entram no perfil do filme.
MAX_ATORES = 5
# Quanto cada posição no elenco perde de peso: protagonista = 1,0; 5º ator = 0,6.
DECAIMENTO_ELENCO = 0.1
# Percentil de votos usado como "mínimo de confiança" na nota ponderada.
PERCENTIL_VOTOS = 80


class Bloco(enum.StrEnum):
    GENERO = "genero"
    DIRETOR = "diretor"
    ATOR = "ator"


@dataclass(frozen=True, eq=False)
class BlocoFeatures:
    matriz: sp.csr_array  # filmes x características, com IDF e linhas normalizadas
    presenca: sp.csr_array  # filmes x características, 1 onde a característica aparece
    ids: NDArray[np.int64]  # id da entidade (gênero ou pessoa) de cada coluna
    nomes: dict[int, str]  # id da entidade -> nome


@dataclass(frozen=True, eq=False)
class ModeloRecomendacao:
    versao: str
    construido_em: datetime
    filme_ids: NDArray[np.int64]
    indice: dict[int, int]  # filme_id -> posição nas matrizes
    titulos: list[str]
    blocos: dict[Bloco, BlocoFeatures]
    similaridade: sp.csr_array  # filmes x filmes (colaborativo)
    popularidade: NDArray[np.float64]  # 0 a 1

    @property
    def total_filmes(self) -> int:
        return len(self.filme_ids)

    def genero_por_nome(self, nome: str) -> int | None:
        alvo = nome.strip().lower()
        for genero_id, nome_genero in self.blocos[Bloco.GENERO].nomes.items():
            if nome_genero.lower() == alvo:
                return genero_id
        return None

    def mascara_genero(self, genero_id: int) -> NDArray[np.bool_]:
        bloco = self.blocos[Bloco.GENERO]
        colunas = np.flatnonzero(bloco.ids == genero_id)
        if len(colunas) == 0:
            return np.zeros(self.total_filmes, dtype=bool)
        return np.asarray(bloco.presenca[:, [int(colunas[0])]].toarray()).ravel() > 0


def construir_modelo(
    dados: DadosRecomendacao, vizinhos: int = 50, encolhimento: float = 5.0
) -> ModeloRecomendacao:
    filme_ids = np.asarray([f.id for f in dados.filmes], dtype=np.int64)
    indice = {filme_id: i for i, filme_id in enumerate(filme_ids.tolist())}

    entradas: dict[Bloco, tuple[list[int], list[int], list[float]]] = {
        bloco: ([], [], []) for bloco in Bloco
    }

    def adicionar(bloco: Bloco, filme_id: int, entidade_id: int, valor: float) -> None:
        linha = indice.get(filme_id)
        if linha is not None:
            linhas, entidades, valores = entradas[bloco]
            linhas.append(linha)
            entidades.append(entidade_id)
            valores.append(valor)

    for filme_id, genero_id in dados.filme_generos:
        adicionar(Bloco.GENERO, filme_id, genero_id, 1.0)
    for filme_id, pessoa_id, papel, ordem in dados.creditos:
        if papel == PAPEL_DIRETOR:
            adicionar(Bloco.DIRETOR, filme_id, pessoa_id, 1.0)
        elif ordem < MAX_ATORES:
            adicionar(Bloco.ATOR, filme_id, pessoa_id, 1.0 - DECAIMENTO_ELENCO * ordem)

    nomes = {Bloco.GENERO: dados.generos, Bloco.DIRETOR: dados.pessoas, Bloco.ATOR: dados.pessoas}
    blocos = {
        bloco: _montar_bloco(len(filme_ids), *entradas[bloco], nomes[bloco]) for bloco in Bloco
    }

    return ModeloRecomendacao(
        versao=uuid.uuid4().hex[:12],
        construido_em=datetime.now(UTC),
        filme_ids=filme_ids,
        indice=indice,
        titulos=[f.titulo for f in dados.filmes],
        blocos=blocos,
        similaridade=similaridade_itens(dados.avaliacoes, indice, vizinhos, encolhimento),
        popularidade=_popularidade(dados.filmes),
    )


def _montar_bloco(
    total_filmes: int,
    linhas: list[int],
    entidades: list[int],
    valores: list[float],
    todos_nomes: dict[int, str],
) -> BlocoFeatures:
    ids = np.asarray(sorted(set(entidades)), dtype=np.int64)
    coluna = {int(e): c for c, e in enumerate(ids)}
    forma = (total_filmes, len(ids))
    colunas = [coluna[e] for e in entidades]

    bruta = sp.csr_array((valores, (linhas, colunas)), shape=forma, dtype=np.float64)
    presenca = sp.csr_array((np.ones(len(valores)), (linhas, colunas)), shape=forma)

    # IDF suavizado: log((1 + N) / (1 + df)) + 1, com df = em quantos filmes a característica está.
    df = np.asarray(presenca.sum(axis=0)).ravel()
    idf = np.log((1 + total_filmes) / (1 + df)) + 1.0
    matriz = normalizar_linhas(sp.csr_array(bruta @ sp.diags_array(idf)))

    nomes = {int(e): todos_nomes.get(int(e), str(e)) for e in ids}
    return BlocoFeatures(matriz=matriz, presenca=presenca, ids=ids, nomes=nomes)


def _popularidade(filmes: list[FilmeInfo]) -> NDArray[np.float64]:
    """Nota ponderada pelo número de votos (fórmula do IMDb), reescalada para 0 a 1.

    WR = v/(v+m) * R + m/(v+m) * C, onde R é a nota do filme, v seus votos, C a nota média
    do catálogo e m um mínimo de votos (percentil 80). Um filme com nota 10 e 2 votos fica
    perto da média; um filme com nota 8 e 10 mil votos fica no topo.
    """
    if not filmes:
        return np.zeros(0)
    votos = np.asarray([f.total_votos for f in filmes], dtype=np.float64)
    notas = np.asarray([f.nota_media for f in filmes], dtype=np.float64)
    com_votos = votos > 0
    media = float(notas[com_votos].mean()) if com_votos.any() else 0.0
    minimo = max(float(np.percentile(votos, PERCENTIL_VOTOS)), 1.0)

    ponderada = (votos / (votos + minimo)) * notas + (minimo / (votos + minimo)) * media
    amplitude = ponderada.max() - ponderada.min()
    if amplitude == 0:
        return np.zeros_like(ponderada)
    resultado: NDArray[np.float64] = (ponderada - ponderada.min()) / amplitude
    return resultado
