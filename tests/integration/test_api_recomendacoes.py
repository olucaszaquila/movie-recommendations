from typing import Any

from fastapi.testclient import TestClient


def recomendacoes(client: TestClient, usuario_id: int, **params: Any) -> dict[str, Any]:
    resposta = client.get(f"/filmes/{usuario_id}/recomendacoes", params=params)
    assert resposta.status_code == 200, resposta.text
    corpo: dict[str, Any] = resposta.json()
    return corpo


def ids(corpo: dict[str, Any]) -> list[int]:
    return [item["filme"]["id"] for item in corpo["itens"]]


def novo_usuario(client: TestClient) -> int:
    resposta = client.post("/usuarios", json={"nome": "Nova", "email": "nova@exemplo.com"})
    usuario_id: int = resposta.json()["id"]
    return usuario_id


def test_usuario_sem_historico_recebe_recomendacao_por_popularidade(client: TestClient) -> None:
    corpo = recomendacoes(client, novo_usuario(client), limite=3)

    assert corpo["estrategia"] == "popularidade"
    assert ids(corpo)[0] == 8  # "Clássico": a maior nota ponderada do catálogo de teste


def test_fa_do_nolan_recebe_o_filme_do_nolan_que_falta(client: TestClient) -> None:
    usuario_id = novo_usuario(client)
    for filme_id in (1, 2):
        client.put(f"/usuarios/{usuario_id}/avaliacoes/{filme_id}", json={"nota": 5})

    corpo = recomendacoes(client, usuario_id, limite=3)

    assert corpo["estrategia"] == "hibrida"
    primeiro = corpo["itens"][0]
    assert primeiro["filme"]["titulo"] == "Nolan C"
    assert "Christopher Nolan" in primeiro["motivo"]
    componentes = primeiro["componentes"]
    assert primeiro["score"] == round(sum(componentes.values()), 4)


def test_nao_recomenda_filmes_ja_assistidos(client: TestClient) -> None:
    corpo = recomendacoes(client, 1, limite=10)  # usuário 1 já viu os filmes 1, 6, 7 e 8

    assert set(ids(corpo)) == {2, 3, 4, 5}


def test_nova_avaliacao_muda_as_recomendacoes_imediatamente(client: TestClient) -> None:
    usuario_id = novo_usuario(client)
    client.put(f"/usuarios/{usuario_id}/avaliacoes/1", json={"nota": 5})
    antes = recomendacoes(client, usuario_id, limite=10)
    primeiro = ids(antes)[0]

    # Avaliar o primeiro recomendado precisa invalidar o cache: ele some da lista.
    client.put(f"/usuarios/{usuario_id}/avaliacoes/{primeiro}", json={"nota": 4})
    depois = recomendacoes(client, usuario_id, limite=10)

    assert primeiro not in ids(depois)
    assert depois["gerado_em"] != antes["gerado_em"]


def test_segunda_chamada_igual_vem_do_cache(client: TestClient) -> None:
    primeira = recomendacoes(client, 2, limite=5)
    segunda = recomendacoes(client, 2, limite=5)

    assert segunda == primeira  # mesmo gerado_em: não recalculou


def test_filtra_por_genero(client: TestClient) -> None:
    corpo = recomendacoes(client, 3, genero="ação")

    assert corpo["itens"]
    assert all("Ação" in item["filme"]["generos"] for item in corpo["itens"])


def test_genero_inexistente_retorna_422(client: TestClient) -> None:
    resposta = client.get("/filmes/1/recomendacoes", params={"genero": "xyz"})

    assert resposta.status_code == 422
    assert "xyz" in resposta.json()["detail"]


def test_usuario_inexistente_retorna_404(client: TestClient) -> None:
    assert client.get("/filmes/999/recomendacoes").status_code == 404


def test_respeita_o_limite(client: TestClient) -> None:
    assert len(recomendacoes(client, 1, limite=2)["itens"]) == 2
    assert client.get("/filmes/1/recomendacoes", params={"limite": 51}).status_code == 422
