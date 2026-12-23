"""Operações auxiliares sobre matrizes esparsas (scipy.sparse)."""

import numpy as np
import scipy.sparse as sp


def normalizar_linhas(matriz: sp.csr_array) -> sp.csr_array:
    """Divide cada linha pela sua norma L2 (linhas zeradas continuam zeradas)."""
    normas = np.sqrt(np.asarray(matriz.multiply(matriz).sum(axis=1)).ravel())
    inversas = np.divide(1.0, normas, out=np.zeros_like(normas), where=normas > 0)
    return sp.csr_array(sp.diags_array(inversas) @ matriz)


def manter_maiores_por_linha(matriz: sp.csr_array, k: int) -> sp.csr_array:
    """Mantém apenas os k maiores valores de cada linha (os k vizinhos mais similares)."""
    matriz = sp.csr_array(matriz)
    linhas, colunas, valores = [], [], []
    for linha in range(len(matriz.indptr) - 1):
        inicio, fim = matriz.indptr[linha], matriz.indptr[linha + 1]
        if inicio == fim:
            continue
        dados = matriz.data[inicio:fim]
        indices = matriz.indices[inicio:fim]
        if len(dados) > k:
            selecionados = np.argpartition(dados, -k)[-k:]
            dados, indices = dados[selecionados], indices[selecionados]
        linhas.append(np.full(len(dados), linha))
        colunas.append(indices)
        valores.append(dados)

    if not valores:
        return sp.csr_array(matriz.shape, dtype=np.float64)
    return sp.csr_array(
        (np.concatenate(valores), (np.concatenate(linhas), np.concatenate(colunas))),
        shape=matriz.shape,
    )
