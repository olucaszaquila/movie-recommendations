class DominioError(Exception):
    """Erro de regra de negócio, traduzido para uma resposta HTTP pela camada de API."""

    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class RecursoNaoEncontradoError(DominioError):
    """O recurso pedido (filme, usuário...) não existe."""
