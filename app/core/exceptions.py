class DominioError(Exception):
    """Erro de regra de negócio, traduzido para uma resposta HTTP pela camada de API."""

    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class RecursoNaoEncontradoError(DominioError):
    """O recurso pedido (filme, usuário...) não existe."""


class ConflitoError(DominioError):
    """A operação viola uma restrição de unicidade (ex.: e-mail já cadastrado)."""


class ParametroInvalidoError(DominioError):
    """Parâmetro com formato válido, mas sem sentido no domínio (ex.: gênero inexistente)."""
