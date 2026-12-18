"""Popula o banco com o catálogo TMDB 5000 e usuários sintéticos.

Uso:
    python -m app.seed            # popula apenas se o banco estiver vazio
    python -m app.seed --reset    # apaga tudo e popula de novo
"""

import argparse
import logging
import sys
import time

from sqlalchemy import func, insert, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_engine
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
from app.seed.tmdb import DadosTMDB, DatasetNaoEncontradoError, carregar_tmdb
from app.seed.usuarios_sinteticos import UsuarioSintetico, gerar_usuarios

logger = logging.getLogger("app.seed")

# Chave arbitrária do advisory lock: impede que duas instâncias da API rodem o seed ao mesmo tempo.
CHAVE_LOCK_SEED = 7_041_982

TABELAS = "avaliacoes, visualizacoes, usuarios, creditos, filme_genero, pessoas, generos, filmes"


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reset", action="store_true", help="apaga os dados antes de popular")
    args = parser.parse_args(argv)

    settings = get_settings()
    inicio = time.perf_counter()

    with Session(get_engine()) as session, session.begin():
        session.execute(text("SELECT pg_advisory_xact_lock(:chave)"), {"chave": CHAVE_LOCK_SEED})

        if args.reset:
            logger.info("Apagando dados existentes...")
            session.execute(text(f"TRUNCATE {TABELAS} RESTART IDENTITY CASCADE"))
        elif session.scalar(select(func.count()).select_from(Filme)):
            logger.info("Banco já populado; nada a fazer (use --reset para recriar).")
            return 0

        try:
            dados = carregar_tmdb(settings.data_dir)
        except DatasetNaoEncontradoError as erro:
            logger.error("%s", erro)
            return 1

        _inserir_catalogo(session, dados)
        usuarios = gerar_usuarios(dados.filmes, settings.seed_usuarios, settings.seed_random)
        _inserir_usuarios(session, usuarios)

    logger.info("Seed concluído em %.1fs.", time.perf_counter() - inicio)
    return 0


def _inserir_catalogo(session: Session, dados: DadosTMDB) -> None:
    pessoas: dict[int, str] = {}
    creditos: list[dict[str, object]] = []
    filme_generos: list[dict[str, int]] = []

    for f in dados.filmes:
        filme_generos.extend({"filme_id": f.id, "genero_id": g} for g in f.genero_ids)
        for ordem, (pessoa_id, nome) in enumerate(f.elenco):
            pessoas[pessoa_id] = nome
            creditos.append(
                {
                    "filme_id": f.id,
                    "pessoa_id": pessoa_id,
                    "papel": PapelCredito.ATOR,
                    "ordem": ordem,
                }
            )
        for pessoa_id, nome in f.diretores:
            pessoas[pessoa_id] = nome
            creditos.append(
                {
                    "filme_id": f.id,
                    "pessoa_id": pessoa_id,
                    "papel": PapelCredito.DIRETOR,
                    "ordem": 0,
                }
            )

    session.execute(insert(Genero), [{"id": i, "nome": n} for i, n in dados.generos.items()])
    session.execute(insert(Pessoa), [{"id": i, "nome": n} for i, n in pessoas.items()])
    session.execute(
        insert(Filme),
        [
            {
                "id": f.id,
                "titulo": f.titulo,
                "titulo_original": f.titulo_original,
                "sinopse": f.sinopse,
                "data_lancamento": f.data_lancamento,
                "duracao_minutos": f.duracao_minutos,
                "idioma_original": f.idioma_original,
                "popularidade": f.popularidade,
                "nota_media": f.nota_media,
                "total_votos": f.total_votos,
            }
            for f in dados.filmes
        ],
    )
    session.execute(insert(filme_genero), filme_generos)
    session.execute(insert(Credito), creditos)

    logger.info(
        "Catálogo: %d filmes, %d gêneros, %d pessoas, %d créditos.",
        len(dados.filmes),
        len(dados.generos),
        len(pessoas),
        len(creditos),
    )


def _inserir_usuarios(session: Session, usuarios: list[UsuarioSintetico]) -> None:
    ids = session.scalars(
        insert(Usuario).returning(Usuario.id, sort_by_parameter_order=True),
        [{"nome": u.nome, "email": u.email} for u in usuarios],
    ).all()

    visualizacoes: list[dict[str, object]] = []
    avaliacoes: list[dict[str, object]] = []
    for usuario_id, usuario in zip(ids, usuarios, strict=True):
        for i in usuario.interacoes:
            visualizacoes.append(
                {"usuario_id": usuario_id, "filme_id": i.filme_id, "assistido_em": i.assistido_em}
            )
            if i.nota is not None:
                avaliacoes.append(
                    {
                        "usuario_id": usuario_id,
                        "filme_id": i.filme_id,
                        "nota": i.nota,
                        "criado_em": i.assistido_em,
                        "atualizado_em": i.assistido_em,
                    }
                )

    session.execute(insert(Visualizacao), visualizacoes)
    session.execute(insert(Avaliacao), avaliacoes)
    logger.info(
        "Usuários: %d usuários, %d visualizações, %d avaliações.",
        len(usuarios),
        len(visualizacoes),
        len(avaliacoes),
    )


if __name__ == "__main__":
    sys.exit(main())
