"""Geração de usuários sintéticos com gostos coerentes.

O TMDB 5000 não traz avaliações individuais. Para o sistema ter histórico, cada usuário
sintético recebe um "perfil de gosto" oculto (gêneros favoritos e evitados, e talvez um
diretor ou ator favorito). Os filmes que ele assiste e as notas que dá são sorteados a
partir desse perfil, então existe sinal real para os algoritmos de recomendação
encontrarem. A geração é determinística: a mesma semente produz os mesmos dados.
"""

import heapq
import math
import random
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.seed.tmdb import FilmeTMDB

# Data de referência fixa para manter o seed reprodutível.
DATA_REFERENCIA = datetime(2026, 12, 1, tzinfo=UTC)
JANELA_HISTORICO = timedelta(days=730)

PROBABILIDADE_AVALIAR = 0.75

NOMES = [
    "Ana", "Bruno", "Camila", "Diego", "Eduarda", "Felipe", "Gabriela", "Henrique", "Isabela",
    "João", "Larissa", "Lucas", "Mariana", "Mateus", "Natália", "Otávio", "Paula", "Rafael",
    "Renata", "Rodrigo", "Sofia", "Thiago", "Valentina", "Vinícius", "Beatriz", "Carlos",
    "Fernanda", "Gustavo", "Juliana", "Pedro",
]  # fmt: skip
SOBRENOMES = [
    "Silva", "Santos", "Oliveira", "Souza", "Rodrigues", "Ferreira", "Alves", "Pereira",
    "Lima", "Gomes", "Costa", "Ribeiro", "Martins", "Carvalho", "Almeida", "Lopes", "Soares",
    "Fernandes", "Vieira", "Barbosa", "Rocha", "Dias", "Nascimento", "Andrade", "Moreira",
    "Nunes", "Marques", "Machado", "Mendes", "Freitas",
]  # fmt: skip


@dataclass(frozen=True, slots=True)
class PerfilGosto:
    generos_favoritos: frozenset[int]
    generos_evitados: frozenset[int]
    pessoas_favoritas: frozenset[int]


@dataclass(frozen=True, slots=True)
class Interacao:
    filme_id: int
    assistido_em: datetime
    nota: int | None  # None = assistiu mas não avaliou


@dataclass(slots=True)
class UsuarioSintetico:
    nome: str
    email: str
    perfil: PerfilGosto
    interacoes: list[Interacao] = field(default_factory=list)


def gerar_usuarios(
    filmes: list[FilmeTMDB], quantidade: int, semente: int
) -> list[UsuarioSintetico]:
    rng = random.Random(semente)
    todos_generos = sorted({g for f in filmes for g in f.genero_ids})
    diretores_frequentes, atores_frequentes = _pessoas_frequentes(filmes)

    usuarios: list[UsuarioSintetico] = []
    for i in range(1, quantidade + 1):
        nome = f"{rng.choice(NOMES)} {rng.choice(SOBRENOMES)}"
        perfil = _sortear_perfil(rng, todos_generos, diretores_frequentes, atores_frequentes)
        usuario = UsuarioSintetico(nome=nome, email=f"{_slug(nome)}.{i}@exemplo.com", perfil=perfil)
        usuario.interacoes = _sortear_interacoes(rng, filmes, perfil)
        usuarios.append(usuario)
    return usuarios


def _pessoas_frequentes(filmes: list[FilmeTMDB]) -> tuple[list[int], list[int]]:
    """Diretores com 5+ filmes e atores com 8+ filmes como protagonistas (top 3 do elenco)."""
    diretores = Counter(d_id for f in filmes for d_id, _ in f.diretores)
    atores = Counter(a_id for f in filmes for a_id, _ in f.elenco[:3])
    return (
        sorted(p for p, n in diretores.items() if n >= 5),
        sorted(p for p, n in atores.items() if n >= 8),
    )


def _sortear_perfil(
    rng: random.Random, generos: list[int], diretores: list[int], atores: list[int]
) -> PerfilGosto:
    # min(): catálogos pequenos podem ter menos gêneros do que o sorteado.
    favoritos = rng.sample(generos, k=min(rng.choice([1, 2, 2, 3]), len(generos)))
    restantes = [g for g in generos if g not in favoritos]
    evitados = rng.sample(restantes, k=min(rng.choice([0, 1, 1, 2]), len(restantes)))

    pessoas: set[int] = set()
    if diretores and rng.random() < 0.5:
        pessoas.add(rng.choice(diretores))
    if atores and rng.random() < 0.5:
        pessoas.add(rng.choice(atores))

    return PerfilGosto(frozenset(favoritos), frozenset(evitados), frozenset(pessoas))


def _afinidade(filme: FilmeTMDB, perfil: PerfilGosto) -> tuple[int, bool, bool]:
    """(gêneros favoritos em comum, tem gênero evitado, tem pessoa favorita)."""
    generos = set(filme.genero_ids)
    pessoas = {p for p, _ in filme.elenco} | {p for p, _ in filme.diretores}
    return (
        len(generos & perfil.generos_favoritos),
        bool(generos & perfil.generos_evitados),
        bool(pessoas & perfil.pessoas_favoritas),
    )


def _sortear_interacoes(
    rng: random.Random, filmes: list[FilmeTMDB], perfil: PerfilGosto
) -> list[Interacao]:
    # Tamanho do histórico com cauda longa: a maioria assiste ~30 filmes, alguns bem mais.
    quantidade = min(150, max(8, int(rng.lognormvariate(3.4, 0.5))))

    # Amostragem ponderada sem reposição (Efraimidis-Spirakis): chave = u^(1/peso).
    # Filmes populares e alinhados ao gosto têm mais chance de terem sido assistidos.
    def chave(filme: FilmeTMDB) -> float:
        favoritos, evitado, pessoa_favorita = _afinidade(filme, perfil)
        peso = math.log1p(filme.total_votos) + 0.1
        if favoritos:
            peso *= 4
        if evitado:
            peso *= 0.15
        if pessoa_favorita:
            peso *= 6
        return float(rng.random() ** (1 / peso))

    assistidos = heapq.nlargest(quantidade, filmes, key=chave)

    interacoes = []
    for filme in assistidos:
        assistido_em = DATA_REFERENCIA - JANELA_HISTORICO * rng.random()
        nota = _sortear_nota(rng, filme, perfil) if rng.random() < PROBABILIDADE_AVALIAR else None
        interacoes.append(Interacao(filme.id, assistido_em, nota))
    return interacoes


def _sortear_nota(rng: random.Random, filme: FilmeTMDB, perfil: PerfilGosto) -> int:
    favoritos, evitado, pessoa_favorita = _afinidade(filme, perfil)

    # Ponto de partida: qualidade "geral" do filme (nota TMDB, centrada em ~6,2 de 10).
    nota = 3.0 if filme.total_votos < 20 else 3.0 + (filme.nota_media - 6.2) * 0.6
    nota += min(favoritos * 0.8, 1.2)
    if evitado:
        nota -= 1.5
    if pessoa_favorita:
        nota += 1.0
    nota += rng.gauss(0, 0.6)
    return max(1, min(5, round(nota)))


def _slug(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sem_acento.lower().replace(" ", ".")
