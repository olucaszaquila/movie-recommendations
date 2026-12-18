"""Catálogo pequeno e controlado, usado nos testes do recomendador."""

from app.recommender.dados import PAPEL_ATOR, PAPEL_DIRETOR, DadosRecomendacao, FilmeInfo

ACAO, FICCAO, SUSPENSE, DRAMA, ROMANCE, TERROR = 28, 878, 53, 18, 10749, 27
NOLAN, DIRETORA_ROMANCE = 100, 101
CAINE, BALE = 200, 201

# filme_id: (título, gêneros, diretor, atores por ordem de crédito)
FILMES: dict[int, tuple[str, list[int], int, list[int]]] = {
    1: ("Nolan A", [ACAO, FICCAO], NOLAN, [CAINE, BALE]),
    2: ("Nolan B", [ACAO, SUSPENSE], NOLAN, [CAINE, 202]),
    3: ("Nolan C", [FICCAO, DRAMA], NOLAN, [203]),
    4: ("Romance A", [ROMANCE], DIRETORA_ROMANCE, [204]),
    5: ("Romance B", [ROMANCE, DRAMA], DIRETORA_ROMANCE, [205]),
    6: ("Terror A", [TERROR], 102, [206]),
    7: ("Ação genérica", [ACAO], 103, [207]),
    8: ("Clássico", [DRAMA], 104, [208]),
}

# (nota TMDB, votos); os demais filmes têm nota 6,0 com 100 votos.
VOTOS = {7: (6.5, 5_000), 8: (8.7, 20_000)}

GENEROS = {
    ACAO: "Ação",
    FICCAO: "Ficção científica",
    SUSPENSE: "Suspense",
    DRAMA: "Drama",
    ROMANCE: "Romance",
    TERROR: "Terror",
}

PESSOAS = {
    NOLAN: "Christopher Nolan",
    DIRETORA_ROMANCE: "Diretora Romance",
    CAINE: "Michael Caine",
    BALE: "Christian Bale",
    **{p: f"Pessoa {p}" for p in (102, 103, 104, *range(202, 209))},
}

# Usuários 1 e 2 gostam de "Nolan A" e de "Terror A"; 3 e 4 gostam de romance e não desses.
# As notas variam por usuário: o cosseno ajustado centra as notas na média de cada um, então
# um usuário que dá 5 para tudo não diz nada sobre quais filmes são parecidos.
AVALIACOES = [
    (1, 1, 5), (1, 6, 5), (1, 7, 2), (1, 8, 2),
    (2, 1, 5), (2, 6, 4), (2, 7, 1), (2, 4, 2),
    (3, 4, 5), (3, 5, 5), (3, 1, 1), (3, 6, 2),
    (4, 4, 4), (4, 5, 5), (4, 8, 3), (4, 1, 2),
]  # fmt: skip


def criar_dados() -> DadosRecomendacao:
    filmes = [
        FilmeInfo(id=i, titulo=t, nota_media=VOTOS.get(i, (6.0, 100))[0],
                  total_votos=VOTOS.get(i, (6.0, 100))[1])
        for i, (t, _, _, _) in FILMES.items()
    ]  # fmt: skip
    creditos: list[tuple[int, int, str, int]] = []
    for filme_id, (_, _, diretor, atores) in FILMES.items():
        creditos.append((filme_id, diretor, PAPEL_DIRETOR, 0))
        creditos.extend((filme_id, ator, PAPEL_ATOR, ordem) for ordem, ator in enumerate(atores))

    return DadosRecomendacao(
        filmes=filmes,
        generos=GENEROS,
        pessoas=PESSOAS,
        filme_generos=[(f, g) for f, (_, generos, _, _) in FILMES.items() for g in generos],
        creditos=creditos,
        avaliacoes=AVALIACOES,
    )
