from fastapi.testclient import TestClient


def criar_usuario(client: TestClient, email: str = "nova@exemplo.com") -> int:
    resposta = client.post("/usuarios", json={"nome": "Nova Usuária", "email": email})
    assert resposta.status_code == 201
    usuario_id: int = resposta.json()["id"]
    return usuario_id


def test_cria_e_detalha_usuario(client: TestClient) -> None:
    usuario_id = criar_usuario(client)

    corpo = client.get(f"/usuarios/{usuario_id}").json()

    assert corpo["nome"] == "Nova Usuária"
    assert corpo["total_avaliacoes"] == 0
    assert corpo["total_visualizacoes"] == 0


def test_email_duplicado_retorna_409(client: TestClient) -> None:
    criar_usuario(client, "repetido@exemplo.com")

    resposta = client.post("/usuarios", json={"nome": "Outra", "email": "REPETIDO@exemplo.com"})

    assert resposta.status_code == 409


def test_email_invalido_retorna_422(client: TestClient) -> None:
    assert client.post("/usuarios", json={"nome": "X", "email": "sem-arroba"}).status_code == 422


def test_usuario_inexistente_retorna_404(client: TestClient) -> None:
    assert client.get("/usuarios/999").status_code == 404


def test_lista_usuarios(client: TestClient) -> None:
    corpo = client.get("/usuarios").json()

    assert corpo["total"] == 4
    assert [u["id"] for u in corpo["itens"]] == [1, 2, 3, 4]


def test_avaliar_cria_atualiza_e_registra_visualizacao(client: TestClient) -> None:
    usuario_id = criar_usuario(client)

    primeira = client.put(f"/usuarios/{usuario_id}/avaliacoes/3", json={"nota": 2})
    segunda = client.put(f"/usuarios/{usuario_id}/avaliacoes/3", json={"nota": 5})

    assert primeira.status_code == segunda.status_code == 200
    assert segunda.json()["nota"] == 5
    assert segunda.json()["filme"]["titulo"] == "Nolan C"
    usuario = client.get(f"/usuarios/{usuario_id}").json()
    assert usuario["total_avaliacoes"] == 1  # a segunda chamada atualizou, não duplicou
    assert usuario["total_visualizacoes"] == 1  # avaliar também marca como assistido


def test_nota_fora_do_intervalo_retorna_422(client: TestClient) -> None:
    for nota in (0, 6):
        assert client.put("/usuarios/1/avaliacoes/3", json={"nota": nota}).status_code == 422


def test_avaliar_filme_inexistente_retorna_404(client: TestClient) -> None:
    resposta = client.put("/usuarios/1/avaliacoes/999", json={"nota": 4})

    assert resposta.status_code == 404
    assert resposta.json()["detail"] == "Filme 999 não encontrado."


def test_remover_avaliacao_mantem_a_visualizacao(client: TestClient) -> None:
    usuario_id = criar_usuario(client)
    client.put(f"/usuarios/{usuario_id}/avaliacoes/3", json={"nota": 4})

    assert client.delete(f"/usuarios/{usuario_id}/avaliacoes/3").status_code == 204
    assert client.delete(f"/usuarios/{usuario_id}/avaliacoes/3").status_code == 404
    usuario = client.get(f"/usuarios/{usuario_id}").json()
    assert usuario["total_avaliacoes"] == 0
    assert usuario["total_visualizacoes"] == 1


def test_registrar_visualizacao_e_idempotente(client: TestClient) -> None:
    usuario_id = criar_usuario(client)

    for _ in range(2):
        assert client.put(f"/usuarios/{usuario_id}/visualizacoes/6").status_code == 200

    corpo = client.get(f"/usuarios/{usuario_id}/visualizacoes").json()
    assert corpo["total"] == 1
    assert corpo["itens"][0]["filme"]["titulo"] == "Terror A"


def test_lista_avaliacoes_do_usuario(client: TestClient) -> None:
    corpo = client.get("/usuarios/1/avaliacoes").json()

    assert corpo["total"] == 4
    assert {a["filme"]["id"]: a["nota"] for a in corpo["itens"]} == {1: 5, 6: 5, 7: 2, 8: 2}


def test_perfil_mostra_diretor_e_ator_favoritos(client: TestClient) -> None:
    usuario_id = criar_usuario(client)
    for filme_id in (1, 2):
        client.put(f"/usuarios/{usuario_id}/avaliacoes/{filme_id}", json={"nota": 5})

    perfil = client.get(f"/usuarios/{usuario_id}/perfil").json()

    assert [d["nome"] for d in perfil["diretores_favoritos"]] == ["Christopher Nolan"]
    assert [a["nome"] for a in perfil["atores_favoritos"]] == ["Michael Caine"]
    assert perfil["generos_favoritos"][0]["nome"] == "Ação"
