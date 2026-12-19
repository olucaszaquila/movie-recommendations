from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_lista_todos_os_filmes_paginados(client: TestClient) -> None:
    resposta = client.get("/filmes", params={"tamanho": 3, "pagina": 2})

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["total"] == 8
    assert corpo["total_paginas"] == 3
    assert corpo["pagina"] == 2
    assert len(corpo["itens"]) == 3


def test_ordena_por_popularidade_por_padrao(client: TestClient) -> None:
    ids = [f["id"] for f in client.get("/filmes").json()["itens"]]

    assert ids == [8, 7, 6, 5, 4, 3, 2, 1]  # no catálogo de teste, popularidade = 10 * id


def test_filtra_por_genero_sem_diferenciar_maiusculas(client: TestClient) -> None:
    corpo = client.get("/filmes", params={"genero": "ROMANCE"}).json()

    assert {f["id"] for f in corpo["itens"]} == {4, 5}
    assert all("Romance" in f["generos"] for f in corpo["itens"])


def test_busca_por_trecho_do_titulo(client: TestClient) -> None:
    corpo = client.get("/filmes", params={"busca": "nolan"}).json()

    assert {f["titulo"] for f in corpo["itens"]} == {"Nolan A", "Nolan B", "Nolan C"}


def test_busca_trata_curingas_do_like_como_texto(client: TestClient) -> None:
    assert client.get("/filmes", params={"busca": "%%"}).json()["total"] == 0


def test_filtra_por_ano(client: TestClient) -> None:
    corpo = client.get("/filmes", params={"ano": 2003}).json()

    assert [f["id"] for f in corpo["itens"]] == [3]


def test_ordena_por_titulo(client: TestClient) -> None:
    titulos = [
        f["titulo"] for f in client.get("/filmes", params={"ordenar_por": "titulo"}).json()["itens"]
    ]

    assert titulos == sorted(titulos)


def test_rejeita_tamanho_de_pagina_acima_do_limite(client: TestClient) -> None:
    assert client.get("/filmes", params={"tamanho": 101}).status_code == 422


def test_detalha_filme_com_diretor_e_elenco(client: TestClient) -> None:
    corpo = client.get("/filmes/1").json()

    assert corpo["titulo"] == "Nolan A"
    assert corpo["diretores"] == [{"id": 100, "nome": "Christopher Nolan"}]
    assert [p["nome"] for p in corpo["elenco"]] == ["Michael Caine", "Christian Bale"]
    assert corpo["ano"] == 2001


def test_filme_inexistente_retorna_404(client: TestClient) -> None:
    resposta = client.get("/filmes/999")

    assert resposta.status_code == 404
    assert resposta.json() == {"detail": "Filme 999 não encontrado."}


def test_lista_generos_em_ordem_alfabetica(client: TestClient) -> None:
    nomes = [g["nome"] for g in client.get("/generos").json()]

    assert nomes == sorted(nomes)
    assert "Ficção científica" in nomes
