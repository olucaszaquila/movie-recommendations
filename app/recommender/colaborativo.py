"""Filtragem colaborativa item-item.

Dois filmes são parecidos quando os mesmos usuários os avaliam de forma parecida. A
similaridade é o cosseno ajustado: as notas são centradas na média de cada usuário (quem dá
4 para tudo e quem dá 2 para tudo passam a ser comparáveis) antes de comparar os filmes.

Escolhemos item-item (e não usuário-usuário) porque a similaridade entre filmes é mais estável
e pode ser pré-calculada: na hora da requisição basta somar os vizinhos dos filmes que o
usuário já avaliou.
"""

import numpy as np
import scipy.sparse as sp

from app.recommender.matrizes import manter_maiores_por_linha, normalizar_linhas


def similaridade_itens(
    avaliacoes: list[tuple[int, int, int]],
    indice_filmes: dict[int, int],
    vizinhos: int = 50,
    encolhimento: float = 5.0,
) -> sp.csr_array:
    """Matriz filmes x filmes com a similaridade entre cada filme e seus vizinhos mais próximos.

    `encolhimento` reduz a similaridade de pares com poucos usuários em comum: com
    n usuários em comum, a similaridade é multiplicada por n / (n + encolhimento). Assim,
    dois filmes avaliados pela mesma pessoa uma única vez não viram "muito parecidos".
    Só similaridades positivas são mantidas, e no máximo `vizinhos` por filme.
    """
    total_filmes = len(indice_filmes)
    usuarios: dict[int, int] = {}
    linhas_usuario: list[int] = []
    colunas_filme: list[int] = []
    notas: list[float] = []
    for usuario_id, filme_id, nota in avaliacoes:
        coluna = indice_filmes.get(filme_id)
        if coluna is None:
            continue
        linhas_usuario.append(usuarios.setdefault(usuario_id, len(usuarios)))
        colunas_filme.append(coluna)
        notas.append(float(nota))

    if not notas:
        return sp.csr_array((total_filmes, total_filmes), dtype=np.float64)

    u = np.asarray(linhas_usuario)
    f = np.asarray(colunas_filme)
    r = np.asarray(notas)
    total_usuarios = len(usuarios)

    medias = np.bincount(u, weights=r, minlength=total_usuarios) / np.bincount(
        u, minlength=total_usuarios
    )
    centradas = r - medias[u]

    forma = (total_filmes, total_usuarios)
    filmes_usuarios = normalizar_linhas(sp.csr_array((centradas, (f, u)), shape=forma))
    similaridade = sp.csr_array(filmes_usuarios @ filmes_usuarios.T)

    presenca = sp.csr_array((np.ones_like(r), (f, u)), shape=forma)
    em_comum = sp.csr_array(presenca @ presenca.T)
    em_comum.data = em_comum.data / (em_comum.data + encolhimento)
    similaridade = sp.csr_array(similaridade.multiply(em_comum))

    similaridade = sp.csr_array(similaridade - sp.diags_array(similaridade.diagonal()))
    similaridade.data[similaridade.data < 0] = 0
    similaridade.eliminate_zeros()
    return manter_maiores_por_linha(similaridade, vizinhos)
