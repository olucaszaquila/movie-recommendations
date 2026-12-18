"""Leitura do dataset TMDB 5000 (Kaggle) para estruturas em memória."""

import csv
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

ARQUIVO_FILMES = "tmdb_5000_movies.csv"
ARQUIVO_CREDITOS = "tmdb_5000_credits.csv"
URL_DATASET = "https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata"

# Quantos atores do elenco (por ordem de crédito) são guardados por filme.
MAX_ELENCO = 8

GENEROS_PT: dict[str, str] = {
    "Action": "Ação",
    "Adventure": "Aventura",
    "Animation": "Animação",
    "Comedy": "Comédia",
    "Crime": "Crime",
    "Documentary": "Documentário",
    "Drama": "Drama",
    "Family": "Família",
    "Fantasy": "Fantasia",
    "Foreign": "Estrangeiro",
    "History": "História",
    "Horror": "Terror",
    "Music": "Música",
    "Mystery": "Mistério",
    "Romance": "Romance",
    "Science Fiction": "Ficção científica",
    "TV Movie": "Filme para TV",
    "Thriller": "Suspense",
    "War": "Guerra",
    "Western": "Faroeste",
}

PessoaTMDB = tuple[int, str]  # (id, nome)


@dataclass(frozen=True, slots=True)
class FilmeTMDB:
    id: int
    titulo: str
    titulo_original: str
    sinopse: str | None
    data_lancamento: date | None
    duracao_minutos: int | None
    idioma_original: str
    popularidade: float
    nota_media: float
    total_votos: int
    genero_ids: tuple[int, ...]
    elenco: tuple[PessoaTMDB, ...]
    diretores: tuple[PessoaTMDB, ...]


@dataclass(frozen=True, slots=True)
class DadosTMDB:
    filmes: list[FilmeTMDB]
    generos: dict[int, str]  # id -> nome em português


class DatasetNaoEncontradoError(FileNotFoundError):
    pass


def carregar_tmdb(data_dir: Path) -> DadosTMDB:
    caminho_filmes = data_dir / ARQUIVO_FILMES
    caminho_creditos = data_dir / ARQUIVO_CREDITOS
    for caminho in (caminho_filmes, caminho_creditos):
        if not caminho.is_file():
            raise DatasetNaoEncontradoError(
                f"Arquivo {caminho} não encontrado. Baixe o dataset em {URL_DATASET} "
                f"e coloque {ARQUIVO_FILMES} e {ARQUIVO_CREDITOS} em {data_dir}/."
            )

    # As colunas de elenco/equipe passam do limite padrão de tamanho de campo do módulo csv.
    csv.field_size_limit(2**31 - 1)

    creditos = _ler_creditos(caminho_creditos)
    generos: dict[int, str] = {}
    filmes: list[FilmeTMDB] = []

    for linha in _ler_csv(caminho_filmes):
        filme_id = int(linha["id"])
        genero_ids: list[int] = []
        for genero in json.loads(linha["genres"]):
            generos[genero["id"]] = GENEROS_PT.get(genero["name"], genero["name"])
            genero_ids.append(genero["id"])

        elenco, diretores = creditos.get(filme_id, ((), ()))
        filmes.append(
            FilmeTMDB(
                id=filme_id,
                titulo=linha["title"].strip(),
                titulo_original=linha["original_title"].strip(),
                sinopse=linha["overview"].strip() or None,
                data_lancamento=_data(linha["release_date"]),
                duracao_minutos=_duracao(linha["runtime"]),
                idioma_original=linha["original_language"],
                popularidade=float(linha["popularity"] or 0),
                nota_media=float(linha["vote_average"] or 0),
                total_votos=int(float(linha["vote_count"] or 0)),
                genero_ids=tuple(genero_ids),
                elenco=elenco,
                diretores=diretores,
            )
        )

    return DadosTMDB(filmes=filmes, generos=generos)


def _ler_csv(caminho: Path) -> csv.DictReader[str]:
    return csv.DictReader(caminho.open(encoding="utf-8", newline=""))


def _ler_creditos(
    caminho: Path,
) -> dict[int, tuple[tuple[PessoaTMDB, ...], tuple[PessoaTMDB, ...]]]:
    resultado: dict[int, tuple[tuple[PessoaTMDB, ...], tuple[PessoaTMDB, ...]]] = {}
    for linha in _ler_csv(caminho):
        elenco_bruto: list[dict[str, Any]] = sorted(
            json.loads(linha["cast"]), key=lambda a: a["order"]
        )
        equipe: list[dict[str, Any]] = json.loads(linha["crew"])

        # Um ator pode aparecer mais de uma vez (vários personagens); mantém a primeira aparição.
        elenco = _sem_repetidos((a["id"], a["name"]) for a in elenco_bruto)[:MAX_ELENCO]
        diretores = _sem_repetidos((p["id"], p["name"]) for p in equipe if p["job"] == "Director")
        resultado[int(linha["movie_id"])] = (tuple(elenco), tuple(diretores))
    return resultado


def _sem_repetidos(pessoas: Any) -> list[PessoaTMDB]:
    vistos: set[int] = set()
    unicos: list[PessoaTMDB] = []
    for pessoa_id, nome in pessoas:
        if pessoa_id not in vistos:
            vistos.add(pessoa_id)
            unicos.append((pessoa_id, nome))
    return unicos


def _data(valor: str) -> date | None:
    return date.fromisoformat(valor) if valor else None


def _duracao(valor: str) -> int | None:
    minutos = int(float(valor)) if valor else 0
    return minutos or None
