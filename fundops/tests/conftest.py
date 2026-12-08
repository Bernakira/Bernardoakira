from datetime import date

import pytest

from fundops.config import Pastas
from fundops.gerar_dados import D0_PADRAO, gerar
from fundops.modelos import TAXA_ADM, Carteira, Despesa, Fundo, Posicao

D0 = D0_PADRAO


@pytest.fixture
def pastas_demo(tmp_path) -> Pastas:
    """Pasta de dados fictícios nova para cada teste."""
    pastas = Pastas(tmp_path / "dados")
    gerar(pastas, D0)
    return pastas


@pytest.fixture
def fundo() -> Fundo:
    return Fundo("TESTE", "Fundo Teste", "alfa", "00.000.000/0001-00", 0.01, ["a@example.com"], True)


def nova_carteira(d: date = D0, preco: float = 10.0, caixa: float = 1_000.0, taxa: float = -50.0) -> Carteira:
    """Carteira pequena e consistente: 100 cotas de um ativo + caixa + taxa."""
    posicoes = [Posicao("ATIVO1", "acao", 100.0, preco, round(100 * preco, 2))]
    despesas = [Despesa(TAXA_ADM, taxa, date(2027, 1, 5))]
    pl = round(sum(p.valor for p in posicoes) + caixa + taxa, 2)
    return Carteira("TESTE", d, round(pl / 1_000, 8), 1_000.0, pl, caixa, posicoes, despesas, [])
