"""Avaliação offline do recomendador (holdout por usuário).

Para cada usuário com histórico suficiente, uma fração das interações é escondida. O modelo
é treinado com o restante e gera um top-k; medimos quantos dos filmes escondidos que o
usuário avaliou bem (nota >= 4) aparecem nesse top-k. O processo é repetido com sementes
diferentes e as métricas são a média das repetições.

Uso:
    python -m app.recommender.avaliacao_offline [--k 10] [--fracao-teste 0.2] [--repeticoes 5]
"""

import argparse
import random
import statistics
import sys
from dataclasses import dataclass, replace

from app.recommender.dados import DadosRecomendacao
from app.recommender.hibrido import PesosHibrido, recomendar
from app.recommender.historico import Interacao
from app.recommender.modelo import construir_modelo

NOTA_RELEVANTE = 4
MINIMO_INTERACOES = 10

# None = linha de base aleatória (sorteia k filmes não vistos).
ESTRATEGIAS: dict[str, PesosHibrido | None] = {
    "aleatório": None,
    "popularidade": PesosHibrido(0.0, 0.0, 1.0),
    "conteúdo": PesosHibrido(1.0, 0.0, 0.0),
    "colaborativo": PesosHibrido(0.0, 1.0, 0.0, avaliacoes_para_colaborativo_pleno=0),
    "híbrido 0.5/0.4/0.1": PesosHibrido(0.5, 0.4, 0.1),
    "híbrido 0.7/0.2/0.1": PesosHibrido(0.7, 0.2, 0.1),
    "híbrido 0.6/0.2/0.2": PesosHibrido(0.6, 0.2, 0.2),
    "híbrido 0.5/0.2/0.3": PesosHibrido(0.5, 0.2, 0.3),
    "híbrido 0.4/0.4/0.2": PesosHibrido(0.4, 0.4, 0.2),
    "híbrido 0.3/0.6/0.1": PesosHibrido(0.3, 0.6, 0.1),
}


@dataclass(frozen=True, slots=True)
class Metricas:
    precisao: float  # fração do top-k que era relevante
    revocacao: float  # fração dos relevantes escondidos que apareceu no top-k
    taxa_acerto: float  # fração dos usuários com pelo menos um acerto
    cobertura: float  # fração do catálogo que apareceu em algum top-k
    usuarios: int


def dividir(
    interacoes: dict[int, list[Interacao]], fracao_teste: float, semente: int
) -> tuple[dict[int, list[Interacao]], dict[int, list[Interacao]]]:
    """Separa treino e teste por usuário. Usuários com pouco histórico ficam só no treino."""
    rng = random.Random(semente)
    treino: dict[int, list[Interacao]] = {}
    teste: dict[int, list[Interacao]] = {}
    for usuario_id, historico in sorted(interacoes.items()):
        if len(historico) < MINIMO_INTERACOES:
            treino[usuario_id] = list(historico)
            continue
        embaralhado = rng.sample(historico, len(historico))
        corte = max(1, round(len(embaralhado) * fracao_teste))
        teste[usuario_id] = embaralhado[:corte]
        treino[usuario_id] = embaralhado[corte:]
    return treino, teste


def vistos_por(historico: list[Interacao]) -> set[int]:
    return {i.filme_id for i in historico}


def avaliar(
    dados: DadosRecomendacao,
    interacoes: dict[int, list[Interacao]],
    estrategias: dict[str, PesosHibrido | None],
    k: int = 10,
    fracao_teste: float = 0.2,
    semente: int = 42,
) -> dict[str, Metricas]:
    treino, teste = dividir(interacoes, fracao_teste, semente)
    avaliacoes_treino = [
        (u, i.filme_id, i.nota) for u, hist in treino.items() for i in hist if i.nota is not None
    ]
    modelo = construir_modelo(replace(dados, avaliacoes=avaliacoes_treino))
    todos_filmes = modelo.filme_ids.tolist()
    rng = random.Random(semente)

    resultados: dict[str, Metricas] = {}
    for nome, pesos in estrategias.items():
        precisoes, revocacoes, acertos_usuario = [], [], []
        recomendados: set[int] = set()
        for usuario_id, escondidos in teste.items():
            relevantes = {
                i.filme_id for i in escondidos if i.nota is not None and i.nota >= NOTA_RELEVANTE
            }
            if not relevantes:
                continue
            if pesos is None:
                vistos = vistos_por(treino[usuario_id])
                nao_vistos = [f for f in todos_filmes if f not in vistos]
                top = set(rng.sample(nao_vistos, min(k, len(nao_vistos))))
            else:
                itens = recomendar(modelo, treino[usuario_id], k, pesos=pesos).itens
                top = {r.filme_id for r in itens}
            recomendados |= top
            acertos = len(top & relevantes)
            precisoes.append(acertos / k)
            revocacoes.append(acertos / len(relevantes))
            acertos_usuario.append(acertos > 0)

        total = len(precisoes)
        resultados[nome] = Metricas(
            precisao=sum(precisoes) / total if total else 0.0,
            revocacao=sum(revocacoes) / total if total else 0.0,
            taxa_acerto=sum(acertos_usuario) / total if total else 0.0,
            cobertura=len(recomendados) / len(todos_filmes) if todos_filmes else 0.0,
            usuarios=total,
        )
    return resultados


def avaliar_repetido(
    dados: DadosRecomendacao,
    interacoes: dict[int, list[Interacao]],
    estrategias: dict[str, PesosHibrido | None],
    k: int = 10,
    fracao_teste: float = 0.2,
    repeticoes: int = 5,
    semente: int = 42,
) -> dict[str, Metricas]:
    """Média das métricas em várias divisões treino/teste, para reduzir o efeito do acaso."""
    rodadas = [
        avaliar(dados, interacoes, estrategias, k, fracao_teste, semente + r)
        for r in range(repeticoes)
    ]
    return {
        nome: Metricas(
            precisao=statistics.fmean(r[nome].precisao for r in rodadas),
            revocacao=statistics.fmean(r[nome].revocacao for r in rodadas),
            taxa_acerto=statistics.fmean(r[nome].taxa_acerto for r in rodadas),
            cobertura=statistics.fmean(r[nome].cobertura for r in rodadas),
            usuarios=round(statistics.fmean(r[nome].usuarios for r in rodadas)),
        )
        for nome in estrategias
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Avaliação offline do recomendador.")
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--fracao-teste", type=float, default=0.2)
    parser.add_argument("--repeticoes", type=int, default=5)
    parser.add_argument("--semente", type=int, default=42)
    args = parser.parse_args(argv)

    # Imports locais: o restante do módulo não depende do banco.
    from app.core.database import get_session_factory
    from app.repositories.recomendacao_repository import RecomendacaoRepository

    with get_session_factory()() as session:
        repositorio = RecomendacaoRepository(session)
        dados = repositorio.carregar_dados()
        interacoes = repositorio.interacoes_por_usuario()

    resultados = avaliar_repetido(
        dados, interacoes, ESTRATEGIAS, args.k, args.fracao_teste, args.repeticoes, args.semente
    )

    usuarios = next(iter(resultados.values())).usuarios if resultados else 0
    print(
        f"\nHoldout de {args.fracao_teste:.0%} por usuário, top-{args.k}, ~{usuarios} usuários, "
        f"média de {args.repeticoes} repetições\n"
    )
    print(f"{'estratégia':24} {'precisão':>9} {'revocação':>10} {'acerto':>8} {'cobertura':>10}")
    for nome, m in resultados.items():
        print(
            f"{nome:24} {m.precisao:9.4f} {m.revocacao:10.4f} "
            f"{m.taxa_acerto:8.1%} {m.cobertura:10.1%}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
