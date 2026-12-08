from datetime import date

from conftest import nova_carteira

from fundops.analise import provisao_diaria
from fundops.batimento.checagens import (
    Contexto,
    checar_amortizacoes,
    checar_caixa,
    checar_carteira,
    checar_despesas_vencidas,
    checar_pl,
    checar_precos,
    checar_taxa_adm,
)
from fundops.modelos import Despesa, Posicao, Status, pior


def contexto(fundo, carteira, anterior=None, precos="auto", extrato="auto"):
    if precos == "auto":
        precos = {p.ativo: p.preco for p in carteira.posicoes}
    if extrato == "auto":
        extrato = {carteira.fundo: carteira.caixa}
    return Contexto(fundo, anterior, precos, extrato, cdi_dia=0.0005)


def test_carteira_consistente_passa_em_tudo(fundo):
    anterior = nova_carteira(d=date(2026, 11, 25))
    atual = nova_carteira(taxa=round(-50.0 - provisao_diaria(anterior.pl, fundo.taxa_adm_aa), 2))
    atual.posicoes[0].classe = "cota_fundo"
    resultados = checar_carteira(atual, contexto(fundo, atual, anterior))
    assert pior(r.status for r in resultados) is Status.OK, resultados


def test_pl_que_nao_fecha_e_divergente(fundo):
    c = nova_carteira()
    c.pl += 10
    assert checar_pl(c, contexto(fundo, c))[0] is Status.DIVERGENTE


def test_diferenca_dentro_da_tolerancia_e_ok(fundo):
    c = nova_carteira()
    c.pl += 0.99
    assert checar_pl(c, contexto(fundo, c))[0] is Status.OK


def test_preco_fora_da_referencia_e_divergente(fundo):
    c = nova_carteira(preco=10.0)
    status, msg = checar_precos(c, contexto(fundo, c, precos={"ATIVO1": 9.90}))
    assert status is Status.DIVERGENTE
    assert "ATIVO1" in msg


def test_fonte_de_precos_fora_do_ar_nunca_vira_ok(fundo):
    c = nova_carteira()
    assert checar_precos(c, contexto(fundo, c, precos=None))[0] is Status.ATENCAO


def test_ativo_sem_referencia_pede_atencao(fundo):
    c = nova_carteira()
    assert checar_precos(c, contexto(fundo, c, precos={}))[0] is Status.ATENCAO


def test_caixa_diferente_do_extrato(fundo):
    c = nova_carteira(caixa=1_000.0)
    assert checar_caixa(c, contexto(fundo, c, extrato={"TESTE": 900.0}))[0] is Status.DIVERGENTE
    assert checar_caixa(c, contexto(fundo, c, extrato=None))[0] is Status.ATENCAO


def test_taxa_de_administracao_errada(fundo):
    anterior = nova_carteira(d=date(2026, 11, 25))
    atual = nova_carteira(taxa=-50.0 - 100.0)  # provisionou R$ 100 num dia
    assert checar_taxa_adm(atual, contexto(fundo, atual, anterior))[0] is Status.DIVERGENTE


def test_pagamento_da_taxa_pede_atencao(fundo):
    anterior = nova_carteira(d=date(2026, 11, 25), taxa=-500.0)
    atual = nova_carteira(taxa=-1.0)
    assert checar_taxa_adm(atual, contexto(fundo, atual, anterior))[0] is Status.ATENCAO


def test_despesa_vencida(fundo):
    c = nova_carteira()
    c.despesas.append(Despesa("AUDITORIA", -10.0, date(2026, 1, 31)))
    status, msg = checar_despesas_vencidas(c, contexto(fundo, c))
    assert status is Status.ATENCAO
    assert "31/01/2026" in msg


def test_amortizacao_de_fundo_investido(fundo):
    anterior = nova_carteira(d=date(2026, 11, 25), preco=10.0)
    anterior.posicoes[0].classe = "cota_fundo"
    atual = nova_carteira(preco=9.70)
    atual.posicoes[0].classe = "cota_fundo"
    assert checar_amortizacoes(atual, contexto(fundo, atual, anterior))[0] is Status.ATENCAO


def test_checagem_com_defeito_nao_derruba_as_outras(fundo):
    c = nova_carteira()
    c.posicoes.append(Posicao("RUIM", "acao", 1.0, 0.0, 0.0))  # preço zero -> divisão por zero
    resultados = checar_carteira(c, contexto(fundo, c, precos={"ATIVO1": 10.0, "RUIM": 0.0}))
    assert len(resultados) == 9
    precos = next(r for r in resultados if r.checagem == "Preços × referência")
    assert precos.status is Status.ATENCAO
    assert "Erro ao executar" in precos.mensagem
