"""Cálculos usados pelo batimento e pelo e-mail: rentabilidade, resultado por ativo, amortizações."""

from __future__ import annotations

from dataclasses import dataclass

from fundops.config import DIAS_UTEIS_ANO, LIMITE_AMORTIZACAO
from fundops.modelos import Carteira, Despesa, Posicao


@dataclass(frozen=True)
class Amortizacao:
    ativo: str
    cota_antes: float
    cota_depois: float

    @property
    def variacao(self) -> float:
        return self.cota_depois / self.cota_antes - 1


def rentabilidade(atual: Carteira, anterior: Carteira | None) -> float | None:
    if anterior is None or anterior.cota == 0:
        return None
    return atual.cota / anterior.cota - 1


def percentual_cdi(rent: float | None, cdi_dia: float | None) -> float | None:
    if rent is None or not cdi_dia:
        return None
    return rent / cdi_dia


def resultado_por_ativo(atual: Carteira, anterior: Carteira | None) -> list[tuple[Posicao, float]]:
    """Ganho/perda do dia em R$ por ativo, do maior ganho para a maior perda."""
    if anterior is None:
        return []
    resultado = []
    for p in atual.posicoes:
        antes = anterior.posicao(p.ativo)
        if antes is None:
            continue
        quantidade = min(p.quantidade, antes.quantidade)
        resultado.append((p, round((p.preco - antes.preco) * quantidade, 2)))
    return sorted(resultado, key=lambda item: item[1], reverse=True)


def detectar_amortizacoes(
    atual: Carteira, anterior: Carteira | None, limite: float = LIMITE_AMORTIZACAO
) -> list[Amortizacao]:
    """Cotas de fundos investidos que caíram além do limite no dia."""
    if anterior is None:
        return []
    achadas = []
    for p in atual.posicoes:
        if p.classe != "cota_fundo":
            continue
        antes = anterior.posicao(p.ativo)
        if antes and antes.preco > 0 and p.preco / antes.preco - 1 <= limite:
            achadas.append(Amortizacao(p.ativo, antes.preco, p.preco))
    return achadas


def despesas_vencidas(carteira: Carteira) -> list[Despesa]:
    return [d for d in carteira.despesas if d.vencimento < carteira.data]


def provisao_diaria(pl: float, taxa_aa: float) -> float:
    """Provisão de um dia útil de uma taxa anual sobre o PL."""
    return pl * ((1 + taxa_aa) ** (1 / DIAS_UTEIS_ANO) - 1)
