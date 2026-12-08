"""Checagens do batimento.

Cada checagem é uma função pura `(carteira, contexto) -> (Status, mensagem)`.
Regra de ouro: quando a fonte de comparação falha, o resultado é ATENÇÃO,
nunca OK. Um OK só aparece quando algo foi de fato conferido.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from fundops.analise import (
    despesas_vencidas,
    detectar_amortizacoes,
    percentual_cdi,
    provisao_diaria,
    rentabilidade,
)
from fundops.config import LIMITE_PRECO, LIMITE_QUEDA_COTA, TOLERANCIA_REAIS
from fundops.formatacao import brl, data_br, num, pct
from fundops.modelos import TAXA_ADM, Carteira, Fundo, Status


@dataclass
class Contexto:
    fundo: Fundo
    anterior: Carteira | None
    precos_referencia: dict[str, float] | None  # None = fonte indisponível
    extrato: dict[str, float] | None  # None = fonte indisponível
    cdi_dia: float | None
    tolerancia: float = TOLERANCIA_REAIS


@dataclass
class Resultado:
    checagem: str
    status: Status
    mensagem: str


Checagem = Callable[[Carteira, Contexto], tuple[Status, str]]


def checar_pl(c: Carteira, ctx: Contexto) -> tuple[Status, str]:
    calculado = c.valor_ativos + c.caixa + c.total_despesas
    dif = c.pl - calculado
    if abs(dif) <= ctx.tolerancia:
        return Status.OK, f"PL de {brl(c.pl)} confere com ativos + caixa + despesas."
    return Status.DIVERGENTE, (
        f"PL informado {brl(c.pl)} × calculado {brl(calculado)} (diferença de {brl(dif)})."
    )


def checar_cota(c: Carteira, ctx: Contexto) -> tuple[Status, str]:
    dif = c.cota * c.cotas_emitidas - c.pl
    if abs(dif) <= ctx.tolerancia:
        return Status.OK, "Cota × quantidade de cotas confere com o PL."
    return Status.DIVERGENTE, (
        f"Cota {num(c.cota, 8)} × {num(c.cotas_emitidas, 2)} cotas não fecha com o PL "
        f"(diferença de {brl(dif)})."
    )


def checar_valores(c: Carteira, ctx: Contexto) -> tuple[Status, str]:
    erradas = [p for p in c.posicoes if abs(p.quantidade * p.preco - p.valor) > ctx.tolerancia]
    if not erradas:
        return Status.OK, f"Quantidade × preço confere nas {len(c.posicoes)} posições."
    lista = "; ".join(f"{p.ativo} ({brl(p.valor - p.quantidade * p.preco)})" for p in erradas)
    return Status.DIVERGENTE, f"Valor da posição ≠ quantidade × preço: {lista}."


def checar_precos(c: Carteira, ctx: Contexto) -> tuple[Status, str]:
    if ctx.precos_referencia is None:
        return Status.ATENCAO, "Fonte de preços de referência indisponível: preços não conferidos."
    fora, sem_ref = [], []
    for p in c.posicoes:
        ref = ctx.precos_referencia.get(p.ativo)
        if ref is None:
            sem_ref.append(p.ativo)
            continue
        var = p.preco / ref - 1
        if abs(var) > LIMITE_PRECO:
            fora.append(f"{p.ativo}: {num(p.preco, 6)} × ref. {num(ref, 6)} ({pct(var)})")
    if fora:
        return Status.DIVERGENTE, f"Preço fora de ±{pct(LIMITE_PRECO)} da referência: " + "; ".join(fora) + "."
    if sem_ref:
        return Status.ATENCAO, "Sem preço de referência para: " + ", ".join(sem_ref) + "."
    return Status.OK, f"Os {len(c.posicoes)} preços estão dentro de ±{pct(LIMITE_PRECO)} da referência."


def checar_caixa(c: Carteira, ctx: Contexto) -> tuple[Status, str]:
    if ctx.extrato is None:
        return Status.ATENCAO, "Extrato do custodiante indisponível: caixa não conferido."
    saldo = ctx.extrato.get(c.fundo)
    if saldo is None:
        return Status.ATENCAO, "Fundo sem saldo no extrato do custodiante."
    dif = c.caixa - saldo
    if abs(dif) <= ctx.tolerancia:
        return Status.OK, f"Caixa de {brl(c.caixa)} confere com o extrato."
    return Status.DIVERGENTE, f"Caixa {brl(c.caixa)} × extrato {brl(saldo)} (diferença de {brl(dif)})."


def checar_taxa_adm(c: Carteira, ctx: Contexto) -> tuple[Status, str]:
    if ctx.anterior is None:
        return Status.ATENCAO, "Sem carteira anterior: provisão da taxa de administração não conferida."
    atual = -c.total_despesa(TAXA_ADM)
    antes = -ctx.anterior.total_despesa(TAXA_ADM)
    if atual < antes:
        return Status.ATENCAO, (
            f"Provisão da taxa caiu de {brl(antes)} para {brl(atual)}: houve pagamento? Conferir."
        )
    provisionado = atual - antes
    esperado = provisao_diaria(ctx.anterior.pl, ctx.fundo.taxa_adm_aa)
    dif = provisionado - esperado
    if abs(dif) <= ctx.tolerancia:
        return Status.OK, f"Taxa de administração provisionada no dia: {brl(provisionado)} (esperado {brl(esperado)})."
    return Status.DIVERGENTE, (
        f"Taxa provisionada {brl(provisionado)} × esperada {brl(esperado)} "
        f"({pct(ctx.fundo.taxa_adm_aa)} a.a. sobre o PL anterior); diferença de {brl(dif)}."
    )


def checar_despesas_vencidas(c: Carteira, ctx: Contexto) -> tuple[Status, str]:
    vencidas = despesas_vencidas(c)
    if not vencidas:
        return Status.OK, "Nenhuma despesa vencida na carteira."
    lista = "; ".join(f"{d.descricao} venceu em {data_br(d.vencimento)} ({brl(d.valor)})" for d in vencidas)
    return Status.ATENCAO, f"Provisão vencida e ainda na carteira: {lista}. Conferir com o administrador."


def checar_amortizacoes(c: Carteira, ctx: Contexto) -> tuple[Status, str]:
    if not ctx.fundo.investe_em_fundos:
        return Status.OK, "Não se aplica (o fundo não investe em cotas de fundos)."
    achadas = detectar_amortizacoes(c, ctx.anterior)
    if not achadas:
        return Status.OK, "Nenhuma amortização nos fundos investidos."
    lista = "; ".join(f"{a.ativo} ({pct(a.variacao)})" for a in achadas)
    return Status.ATENCAO, (
        f"Amortização identificada em {lista}. Conferir a entrada no caixa; o e-mail vai para revisão."
    )


def checar_rentabilidade(c: Carteira, ctx: Contexto) -> tuple[Status, str]:
    r = rentabilidade(c, ctx.anterior)
    if r is None:
        return Status.ATENCAO, "Sem carteira anterior: rentabilidade não calculada."
    texto = f"{pct(r, 4)} no dia"
    pc = percentual_cdi(r, ctx.cdi_dia)
    if pc is not None:
        texto += f" ({num(pc * 100, 1)}% do CDI)"
    if r <= LIMITE_QUEDA_COTA:
        return Status.ATENCAO, f"Queda forte da cota: {texto}."
    return Status.OK, texto[0].upper() + texto[1:] + "."


CHECAGENS: list[tuple[str, Checagem]] = [
    ("PL", checar_pl),
    ("Cota", checar_cota),
    ("Valor das posições", checar_valores),
    ("Preços × referência", checar_precos),
    ("Caixa × extrato", checar_caixa),
    ("Taxa de administração", checar_taxa_adm),
    ("Despesas vencidas", checar_despesas_vencidas),
    ("Amortizações", checar_amortizacoes),
    ("Rentabilidade", checar_rentabilidade),
]


def checar_carteira(c: Carteira, ctx: Contexto) -> list[Resultado]:
    resultados = []
    for nome, checagem in CHECAGENS:
        try:
            status, mensagem = checagem(c, ctx)
        except Exception as erro:  # uma checagem com defeito não derruba as outras
            status, mensagem = Status.ATENCAO, f"Erro ao executar a checagem: {erro}"
        resultados.append(Resultado(nome, status, mensagem))
    return resultados
