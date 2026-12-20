import csv
import json
from datetime import date
from pathlib import Path

import pytest

from app.seed.tmdb import (
    ARQUIVO_CREDITOS,
    ARQUIVO_FILMES,
    ARQUIVO_REDUZIDO,
    MAX_ELENCO,
    DatasetNaoEncontradoError,
    carregar_reduzido,
    carregar_tmdb,
    salvar_reduzido,
)
from app.seed.usuarios_sinteticos import gerar_usuarios

COLUNAS_FILMES = [
    "budget", "genres", "homepage", "id", "keywords", "original_language", "original_title",
    "overview", "popularity", "production_companies", "production_countries", "release_date",
    "revenue", "runtime", "spoken_languages", "status", "tagline", "title", "vote_average",
    "vote_count",
]  # fmt: skip


def escrever_dataset(pasta: Path) -> None:
    filmes = [
        {
            "id": "27205",
            "title": "Inception",
            "original_title": "Inception",
            "genres": json.dumps(
                [{"id": 28, "name": "Action"}, {"id": 878, "name": "Science Fiction"}]
            ),
            "overview": "Cobb, a skilled thief...",
            "release_date": "2010-07-14",
            "runtime": "148.0",
            "original_language": "en",
            "popularity": "167.58",
            "vote_average": "8.1",
            "vote_count": "13752",
        },
        {
            "id": "1",
            "title": " Sem Dados ",
            "original_title": "Sem Dados",
            "genres": "[]",
            "overview": "",
            "release_date": "",
            "runtime": "0",
            "original_language": "pt",
            "popularity": "0.1",
            "vote_average": "0",
            "vote_count": "0",
        },
    ]
    with (pasta / ARQUIVO_FILMES).open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS_FILMES, restval="")
        escritor.writeheader()
        escritor.writerows(filmes)

    elenco = [{"id": 6193, "name": "Leonardo DiCaprio", "order": 0}]
    elenco += [{"id": 6193, "name": "Leonardo DiCaprio", "order": 1}]  # mesmo ator, 2 papéis
    elenco += [{"id": 100 + i, "name": f"Ator {i}", "order": 2 + i} for i in range(10)]
    equipe = [
        {"id": 525, "name": "Christopher Nolan", "job": "Director"},
        {"id": 525, "name": "Christopher Nolan", "job": "Screenplay"},
        {"id": 999, "name": "Hans Zimmer", "job": "Original Music Composer"},
    ]
    with (pasta / ARQUIVO_CREDITOS).open("w", encoding="utf-8", newline="") as arquivo:
        escritor_creditos = csv.writer(arquivo)
        escritor_creditos.writerow(["movie_id", "title", "cast", "crew"])
        escritor_creditos.writerow(["27205", "Inception", json.dumps(elenco), json.dumps(equipe)])
        escritor_creditos.writerow(["1", "Sem Dados", "[]", "[]"])


def test_le_filmes_generos_elenco_e_diretores(tmp_path: Path) -> None:
    escrever_dataset(tmp_path)

    dados = carregar_tmdb(tmp_path)

    inception = next(f for f in dados.filmes if f.id == 27205)
    assert inception.titulo == "Inception"
    assert inception.data_lancamento == date(2010, 7, 14)
    assert inception.duracao_minutos == 148
    assert inception.total_votos == 13752
    assert dados.generos == {28: "Ação", 878: "Ficção científica"}  # traduzidos
    assert inception.diretores == ((525, "Christopher Nolan"),)  # só o cargo "Director"
    assert inception.elenco[0] == (6193, "Leonardo DiCaprio")
    assert len({p for p, _ in inception.elenco}) == len(inception.elenco)  # sem repetidos
    assert len(inception.elenco) == MAX_ELENCO


def test_campos_vazios_viram_nulos(tmp_path: Path) -> None:
    escrever_dataset(tmp_path)

    filme = next(f for f in carregar_tmdb(tmp_path).filmes if f.id == 1)

    assert filme.titulo == "Sem Dados"  # espaços removidos
    assert filme.sinopse is None
    assert filme.data_lancamento is None
    assert filme.duracao_minutos is None  # runtime 0 = desconhecido
    assert filme.genero_ids == ()


def test_dataset_ausente_explica_como_baixar(tmp_path: Path) -> None:
    with pytest.raises(DatasetNaoEncontradoError, match="kaggle"):
        carregar_tmdb(tmp_path)


def test_arquivo_reduzido_reproduz_os_csvs(tmp_path: Path) -> None:
    escrever_dataset(tmp_path)
    dados = carregar_tmdb(tmp_path)
    destino = tmp_path / ARQUIVO_REDUZIDO

    salvar_reduzido(dados, destino)
    bytes_gerados = destino.read_bytes()
    salvar_reduzido(dados, destino)

    assert carregar_reduzido(destino) == dados
    assert destino.read_bytes() == bytes_gerados  # determinístico: não muda à toa no git


def test_sem_csvs_usa_o_arquivo_reduzido(tmp_path: Path) -> None:
    escrever_dataset(tmp_path)
    dados = carregar_tmdb(tmp_path)
    salvar_reduzido(dados, tmp_path / ARQUIVO_REDUZIDO)
    (tmp_path / ARQUIVO_FILMES).unlink()
    (tmp_path / ARQUIVO_CREDITOS).unlink()

    assert carregar_tmdb(tmp_path) == dados


def test_arquivo_reduzido_versionado_tem_o_catalogo_completo() -> None:
    dados = carregar_reduzido(Path("data") / ARQUIVO_REDUZIDO)

    assert len(dados.filmes) == 4803
    assert len(dados.generos) == 20
    inception = next(f for f in dados.filmes if f.id == 27205)
    assert inception.diretores == ((525, "Christopher Nolan"),)


def test_usuarios_sinteticos_sao_reprodutiveis_e_validos(tmp_path: Path) -> None:
    escrever_dataset(tmp_path)
    filmes = carregar_tmdb(tmp_path).filmes

    usuarios = gerar_usuarios(filmes, quantidade=20, semente=123)

    assert usuarios == gerar_usuarios(filmes, quantidade=20, semente=123)
    assert len({u.email for u in usuarios}) == 20
    ids_validos = {f.id for f in filmes}
    for usuario in usuarios:
        assert usuario.interacoes
        assert {i.filme_id for i in usuario.interacoes} <= ids_validos
        assert all(i.nota is None or 1 <= i.nota <= 5 for i in usuario.interacoes)
