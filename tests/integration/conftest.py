"""Infraestrutura dos testes de integração.

Cria um banco temporário (<banco>_test) no mesmo servidor do DATABASE_URL, aplica as
migrations do Alembic (o que também testa as migrations) e insere o catálogo pequeno de
tests/catalogo.py. Antes de cada teste, usuários e interações são recriados do zero.
Se o Postgres não estiver acessível, os testes de integração são pulados.
"""

import os
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, insert, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import get_settings
from app.core.database import get_engine, get_session_factory
from app.models import (
    Avaliacao,
    Credito,
    Filme,
    Genero,
    PapelCredito,
    Pessoa,
    Usuario,
    Visualizacao,
    filme_genero,
)
from tests.catalogo import AVALIACOES, FILMES, GENEROS, PESSOAS, VOTOS

RAIZ = Path(__file__).resolve().parents[2]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if "integration" in item.path.parts:
            item.add_marker(pytest.mark.integracao)


def _limpar_caches() -> None:
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()


@pytest.fixture(scope="session")
def banco_teste() -> Iterator[str]:
    url_base = make_url(os.environ.get("TEST_DATABASE_URL") or get_settings().database_url)
    url_teste = url_base.set(database=f"{url_base.database}_test")
    admin = create_engine(url_base.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conexao:
            conexao.execute(text(f'DROP DATABASE IF EXISTS "{url_teste.database}" WITH (FORCE)'))
            conexao.execute(text(f'CREATE DATABASE "{url_teste.database}"'))
    except OperationalError as erro:
        admin.dispose()
        mensagem = f"Postgres indisponível em {url_base.host}:{url_base.port} ({erro.orig})."
        if os.environ.get("EXIGIR_POSTGRES_NOS_TESTES") == "1":
            pytest.fail(mensagem)
        pytest.skip(mensagem)

    url = url_teste.render_as_string(hide_password=False)
    os.environ["DATABASE_URL"] = url
    _limpar_caches()
    command.upgrade(Config(str(RAIZ / "alembic.ini")), "head")
    with Session(get_engine()) as session, session.begin():
        _inserir_catalogo(session)

    yield url

    get_engine().dispose()
    _limpar_caches()
    with admin.connect() as conexao:
        conexao.execute(text(f'DROP DATABASE IF EXISTS "{url_teste.database}" WITH (FORCE)'))
    admin.dispose()


@pytest.fixture
def client(banco_teste: str) -> Iterator[TestClient]:
    with Session(get_engine()) as session, session.begin():
        session.execute(
            text("TRUNCATE avaliacoes, visualizacoes, usuarios RESTART IDENTITY CASCADE")
        )
        _inserir_usuarios_base(session)

    from app.main import create_app

    with TestClient(create_app()) as cliente:
        yield cliente


def _inserir_catalogo(session: Session) -> None:
    session.execute(insert(Genero), [{"id": i, "nome": n} for i, n in GENEROS.items()])
    session.execute(insert(Pessoa), [{"id": i, "nome": n} for i, n in PESSOAS.items()])
    session.execute(
        insert(Filme),
        [
            {
                "id": filme_id,
                "titulo": titulo,
                "titulo_original": titulo,
                "sinopse": f"Sinopse de {titulo}.",
                "data_lancamento": date(2000 + filme_id, 1, 1),
                "duracao_minutos": 100 + filme_id,
                "idioma_original": "en",
                "popularidade": float(10 * filme_id),
                "nota_media": VOTOS.get(filme_id, (6.0, 100))[0],
                "total_votos": VOTOS.get(filme_id, (6.0, 100))[1],
            }
            for filme_id, (titulo, _, _, _) in FILMES.items()
        ],
    )
    session.execute(
        insert(filme_genero),
        [{"filme_id": f, "genero_id": g} for f, (_, gs, _, _) in FILMES.items() for g in gs],
    )
    creditos = []
    for filme_id, (_, _, diretor, atores) in FILMES.items():
        creditos.append(
            {"filme_id": filme_id, "pessoa_id": diretor, "papel": PapelCredito.DIRETOR, "ordem": 0}
        )
        creditos.extend(
            {"filme_id": filme_id, "pessoa_id": a, "papel": PapelCredito.ATOR, "ordem": o}
            for o, a in enumerate(atores)
        )
    session.execute(insert(Credito), creditos)


def _inserir_usuarios_base(session: Session) -> None:
    """Usuários 1 a 4 do catálogo de teste, com as avaliações (e visualizações) deles."""
    usuarios = sorted({u for u, _, _ in AVALIACOES})
    session.execute(
        insert(Usuario),
        [{"nome": f"Usuário {u}", "email": f"usuario{u}@exemplo.com"} for u in usuarios],
    )
    session.execute(
        insert(Avaliacao), [{"usuario_id": u, "filme_id": f, "nota": n} for u, f, n in AVALIACOES]
    )
    session.execute(
        insert(Visualizacao), [{"usuario_id": u, "filme_id": f} for u, f, _ in AVALIACOES]
    )
