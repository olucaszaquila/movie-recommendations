"""Leitura do dataset TMDB 5000 (Kaggle) para estruturas em memória.

Há duas fontes possíveis em `data/`, nesta ordem de preferência:

1. Os CSVs originais do Kaggle (45 MB, não versionados).
2. `tmdb_5000_reduzido.json.gz`: só os campos que a aplicação usa, já processados (versionado,
   para o projeto rodar logo após o clone). Gere de novo a partir dos CSVs com
   `python -m app.seed.tmdb`.
"""

import csv
import gzip
import json
import logging
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

ARQUIVO_FILMES = "tmdb_5000_movies.csv"
ARQUIVO_CREDITOS = "tmdb_5000_credits.csv"
ARQUIVO_REDUZIDO = "tmdb_5000_reduzido.json.gz"
URL_DATASET = "https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata"
VERSAO_REDUZIDO = 1

logger = logging.getLogger(__name__)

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
    """Lê os CSVs originais se estiverem em `data_dir`; senão, o arquivo reduzido."""
    if (data_dir / ARQUIVO_FILMES).is_file() and (data_dir / ARQUIVO_CREDITOS).is_file():
        logger.info("Fonte dos dados: dataset completo (CSVs do Kaggle em %s/).", data_dir)
        return carregar_csvs(data_dir)
    if (data_dir / ARQUIVO_REDUZIDO).is_file():
        logger.info("Fonte dos dados: versão reduzida (%s/%s).", data_dir, ARQUIVO_REDUZIDO)
        return carregar_reduzido(data_dir / ARQUIVO_REDUZIDO)
    raise DatasetNaoEncontradoError(
        f"Dataset não encontrado em {data_dir}/: era esperado {ARQUIVO_REDUZIDO} (versionado "
        f"no repositório) ou os arquivos {ARQUIVO_FILMES} e {ARQUIVO_CREDITOS}, baixados de "
        f"{URL_DATASET} (kaggle)."
    )


def carregar_csvs(data_dir: Path) -> DadosTMDB:
    caminho_filmes = data_dir / ARQUIVO_FILMES
    caminho_creditos = data_dir / ARQUIVO_CREDITOS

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


def salvar_reduzido(dados: DadosTMDB, caminho: Path) -> None:
    """Grava os dados já processados em JSON compactado.

    O conteúdo é determinístico (mesmos CSVs geram os mesmos bytes), para o arquivo
    versionado só mudar no git quando os dados mudarem.
    """
    conteudo = {
        "versao": VERSAO_REDUZIDO,
        "fonte": f"TMDB 5000 Movie Dataset ({URL_DATASET}), dados de themoviedb.org",
        "generos": {str(genero_id): nome for genero_id, nome in dados.generos.items()},
        "filmes": [
            [
                f.id,
                f.titulo,
                f.titulo_original,
                f.sinopse,
                f.data_lancamento.isoformat() if f.data_lancamento else None,
                f.duracao_minutos,
                f.idioma_original,
                f.popularidade,
                f.nota_media,
                f.total_votos,
                list(f.genero_ids),
                [list(p) for p in f.elenco],
                [list(p) for p in f.diretores],
            ]
            for f in dados.filmes
        ],
    }
    texto = json.dumps(conteudo, ensure_ascii=False, separators=(",", ":"))
    with gzip.GzipFile(caminho, "wb", compresslevel=9, mtime=0) as arquivo:
        arquivo.write(texto.encode("utf-8"))


def carregar_reduzido(caminho: Path) -> DadosTMDB:
    with gzip.open(caminho, "rt", encoding="utf-8") as arquivo:
        conteudo = json.load(arquivo)
    if conteudo.get("versao") != VERSAO_REDUZIDO:
        raise ValueError(f"{caminho}: versão {conteudo.get('versao')!r} não suportada.")

    filmes = [
        FilmeTMDB(
            id=filme_id,
            titulo=titulo,
            titulo_original=titulo_original,
            sinopse=sinopse,
            data_lancamento=date.fromisoformat(data) if data else None,
            duracao_minutos=duracao,
            idioma_original=idioma,
            popularidade=popularidade,
            nota_media=nota,
            total_votos=votos,
            genero_ids=tuple(generos),
            elenco=tuple((p[0], p[1]) for p in elenco),
            diretores=tuple((p[0], p[1]) for p in diretores),
        )
        for (
            filme_id,
            titulo,
            titulo_original,
            sinopse,
            data,
            duracao,
            idioma,
            popularidade,
            nota,
            votos,
            generos,
            elenco,
            diretores,
        ) in conteudo["filmes"]
    ]
    generos_pt = {int(genero_id): nome for genero_id, nome in conteudo["generos"].items()}
    return DadosTMDB(filmes=filmes, generos=generos_pt)


def main() -> int:
    """Gera data/tmdb_5000_reduzido.json.gz a partir dos CSVs originais."""
    data_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data")
    dados = carregar_csvs(data_dir)
    destino = data_dir / ARQUIVO_REDUZIDO
    salvar_reduzido(dados, destino)
    if carregar_reduzido(destino) != dados:
        print("Erro: o arquivo gerado não reproduz os CSVs.", file=sys.stderr)
        return 1
    tamanho_mb = destino.stat().st_size / 1_000_000
    print(f"{destino}: {len(dados.filmes)} filmes, {tamanho_mb:.1f} MB.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
