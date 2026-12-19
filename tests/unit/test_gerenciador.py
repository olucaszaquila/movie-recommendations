from app.recommender.dados import DadosRecomendacao
from app.recommender.gerenciador import GerenciadorModelo


class FonteFalsa:
    def __init__(self, dados: DadosRecomendacao) -> None:
        self.dados = dados
        self.versao_dados = 1
        self.cargas = 0

    def carregar(self) -> DadosRecomendacao:
        self.cargas += 1
        return self.dados

    def assinatura(self) -> int:
        return self.versao_dados


def test_constroi_sob_demanda_e_reaproveita_enquanto_os_dados_nao_mudam(
    dados: DadosRecomendacao,
) -> None:
    fonte = FonteFalsa(dados)
    gerenciador = GerenciadorModelo(fonte.carregar, fonte.assinatura)

    primeiro = gerenciador.atual()
    assert gerenciador.atualizar() is primeiro
    assert gerenciador.atual() is primeiro
    assert fonte.cargas == 1


def test_reconstroi_quando_a_assinatura_muda(dados: DadosRecomendacao) -> None:
    fonte = FonteFalsa(dados)
    gerenciador = GerenciadorModelo(fonte.carregar, fonte.assinatura)
    primeiro = gerenciador.atual()

    fonte.versao_dados = 2
    novo = gerenciador.atualizar()

    assert novo is not primeiro
    assert novo.versao != primeiro.versao
    assert gerenciador.atual() is novo


def test_forcar_reconstroi_mesmo_sem_mudanca(dados: DadosRecomendacao) -> None:
    fonte = FonteFalsa(dados)
    gerenciador = GerenciadorModelo(fonte.carregar, fonte.assinatura)
    primeiro = gerenciador.atual()

    assert gerenciador.atualizar(forcar=True) is not primeiro
    assert fonte.cargas == 2
