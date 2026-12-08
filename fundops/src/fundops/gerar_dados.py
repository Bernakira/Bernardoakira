"""Gera um conjunto de dados 100% fictício para demonstração e testes.

Seis fundos inventados, duas marcas inventadas, carteiras de D-1 (já aprovadas)
e D0 (no "portal do administrador"), preços de referência, extrato e CDI.
Alguns problemas são plantados de propósito, para cada checagem ter o que mostrar:

- AURORA_RF: preço de uma debênture 2% acima da referência  -> Divergente
- BOREAL_FIDC: caixa R$ 350,00 diferente do extrato          -> Divergente
- CEDRO_ACOES: tudo certo                                    -> OK
- DUNA_FIC: fundo investido amortiza 3%                      -> Atenção (e-mail vai para revisão)
- ESTUARIO_PREV: provisão de auditoria vencida               -> Atenção
- FAROL_MM: administrador não entrega a carteira             -> falha na coleta

Feriados não são considerados no cálculo de dia útil.
"""

from __future__ import annotations

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

from fundops.analise import provisao_diaria
from fundops.config import Pastas
from fundops.modelos import TAXA_ADM, Carteira, Despesa, Movimento, Posicao

D0_PADRAO = date(2026, 11, 26)
CDI_AA = 0.1490
SEMENTE = 42
MARCADOR = ".fundops_demo"  # identifica a pasta como gerada aqui (o demo só apaga pastas com ele)

MARCAS = {
    "alfa": {
        "nome": "Gestora Alfa",
        "cor_primaria": "#1F3A5F",
        "cor_destaque": "#B08D3C",
        "cor_fundo": "#F4F5F7",
        "assinatura": "Backoffice · Gestora Alfa",
        "remetente": "backoffice@gestora-alfa.example",
    },
    "beta": {
        "nome": "Beta Serviços Fiduciários",
        "cor_primaria": "#24453A",
        "cor_destaque": "#C46A2B",
        "cor_fundo": "#F5F1EA",
        "assinatura": "Middle Office · Beta Serviços Fiduciários",
        "remetente": "middleoffice@beta-servicos.example",
    },
}

FUNDOS = [
    {"codigo": "AURORA_RF", "nome": "Aurora Renda Fixa Crédito Privado FIM", "marca": "alfa",
     "cnpj": "00.000.001/0001-01", "taxa_adm_aa": 0.0080, "investe_em_fundos": False},
    {"codigo": "BOREAL_FIDC", "nome": "Boreal FIDC Multissetorial", "marca": "alfa",
     "cnpj": "00.000.002/0001-02", "taxa_adm_aa": 0.0120, "investe_em_fundos": False},
    {"codigo": "CEDRO_ACOES", "nome": "Cedro Ações FIA", "marca": "alfa",
     "cnpj": "00.000.003/0001-03", "taxa_adm_aa": 0.0150, "investe_em_fundos": False},
    {"codigo": "DUNA_FIC", "nome": "Duna FIC FIM", "marca": "alfa",
     "cnpj": "00.000.004/0001-04", "taxa_adm_aa": 0.0050, "investe_em_fundos": True},
    {"codigo": "ESTUARIO_PREV", "nome": "Estuário Previdência Renda Fixa", "marca": "beta",
     "cnpj": "00.000.005/0001-05", "taxa_adm_aa": 0.0070, "investe_em_fundos": False},
    {"codigo": "FAROL_MM", "nome": "Farol Multimercado", "marca": "beta",
     "cnpj": "00.000.006/0001-06", "taxa_adm_aa": 0.0100, "investe_em_fundos": False},
]

# ativo: (classe, preço em D-1)
ATIVOS = {
    "DEB-ALFA-28": ("debenture", 1020.453100),
    "DEB-BRISA-30": ("debenture", 987.120400),
    "TPF-POS-29": ("titulo_publico", 15350.882134),
    "TPF-PRE-27": ("titulo_publico", 870.310455),
    "DC-LOTE-0425": ("direito_creditorio", 1.000000),
    "DC-LOTE-0626": ("direito_creditorio", 1.000000),
    "ALVO3": ("acao", 21.37),
    "BRUMA4": ("acao", 8.92),
    "CORAL3": ("acao", 45.10),
    "DELTA11": ("acao", 12.05),
    "EIXO3": ("acao", 33.80),
    "FOLHA3": ("acao", 5.44),
    "FIC-GAMA-SR": ("cota_fundo", 1.384512),
    "FIC-ORLA-RF": ("cota_fundo", 2.118733),
}

CARTEIRAS = {
    "AURORA_RF": {"itens": [("DEB-ALFA-28", 12_000), ("DEB-BRISA-30", 8_000), ("TPF-POS-29", 600)],
                  "caixa": 350_000.00, "cotas": 18_000_000.0},
    "BOREAL_FIDC": {"itens": [("DC-LOTE-0425", 25_000_000), ("DC-LOTE-0626", 18_000_000), ("TPF-POS-29", 200)],
                    "caixa": 1_200_000.00, "cotas": 40_000_000.0},
    "CEDRO_ACOES": {"itens": [("ALVO3", 150_000), ("BRUMA4", 400_000), ("CORAL3", 80_000),
                              ("DELTA11", 200_000), ("EIXO3", 60_000), ("FOLHA3", 500_000)],
                    "caixa": 500_000.00, "cotas": 9_500_000.0},
    "DUNA_FIC": {"itens": [("FIC-GAMA-SR", 9_000_000), ("FIC-ORLA-RF", 4_000_000)],
                 "caixa": 150_000.00, "cotas": 15_000_000.0},
    "ESTUARIO_PREV": {"itens": [("TPF-POS-29", 900), ("TPF-PRE-27", 20_000), ("DEB-BRISA-30", 5_000)],
                      "caixa": 400_000.00, "cotas": 30_000_000.0},
    "FAROL_MM": {"itens": [("TPF-POS-29", 300), ("ALVO3", 50_000)],
                 "caixa": 200_000.00, "cotas": 5_000_000.0},
}

# fundo: [(tipo, cotista, nome, valor)]
MOVIMENTOS = {
    "CEDRO_ACOES": [("aplicacao", "C003", "Cotista Exemplo 03", 250_000.00)],
    "ESTUARIO_PREV": [("resgate", "C002", "Cotista Exemplo 02", 100_000.00),
                      ("aplicacao", "C011", "Cotista Exemplo 11", 500_000.00)],
}

AMORTIZACAO = ("DUNA_FIC", "FIC-GAMA-SR", 0.03)
PRECO_ERRADO = ("AURORA_RF", "DEB-ALFA-28", 1.02)
DIFERENCA_EXTRATO = ("BOREAL_FIDC", 350.00)
FALHA_COLETA = "FAROL_MM"
AUDITORIA_VENCIDA = "ESTUARIO_PREV"


def dia_util_anterior(d: date) -> date:
    d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _retornos(rng: random.Random, cdi_dia: float) -> dict[str, float]:
    r = {}
    for ativo, (classe, _) in ATIVOS.items():
        if classe == "acao":
            r[ativo] = rng.gauss(0.0010, 0.006)
        elif classe == "debenture":
            r[ativo] = cdi_dia + rng.gauss(0.00005, 0.0002)
        elif classe == "titulo_publico":
            r[ativo] = cdi_dia if "POS" in ativo else rng.gauss(cdi_dia, 0.0006)
        elif classe == "direito_creditorio":
            r[ativo] = cdi_dia * 1.35
        else:  # cota_fundo
            r[ativo] = cdi_dia * rng.uniform(0.9, 1.15)
    return r


def _posicoes(itens, precos: dict[str, float]) -> list[Posicao]:
    return [Posicao(a, ATIVOS[a][0], float(q), precos[a], round(q * precos[a], 2)) for a, q in itens]


def gerar(pastas: Pastas, d0: date = D0_PADRAO, semente: int = SEMENTE) -> None:
    rng = random.Random(semente)
    d1 = dia_util_anterior(d0)
    cdi_dia = (1 + CDI_AA) ** (1 / 252) - 1

    p1 = {a: preco for a, (_, preco) in ATIVOS.items()}
    ret = _retornos(rng, cdi_dia)
    p0 = {a: round(p1[a] * (1 + ret[a]), 6) for a in ATIVOS}
    fundo_am, ativo_am, perc_am = AMORTIZACAO
    preco_pre_amort = p0[ativo_am]
    p0[ativo_am] = round(preco_pre_amort * (1 - perc_am), 6)

    extrato: dict[str, float] = {}
    for f in FUNDOS:
        cod, taxa_aa = f["codigo"], f["taxa_adm_aa"]
        spec = CARTEIRAS[cod]
        venc_auditoria = date(2026, 10, 31) if cod == AUDITORIA_VENCIDA else date(2027, 1, 15)

        # ---- D-1 (já aprovada) ----
        pos1 = _posicoes(spec["itens"], p1)
        caixa1 = spec["caixa"]
        bruto1 = sum(p.valor for p in pos1) + caixa1
        desp1 = [
            Despesa(TAXA_ADM, -round(provisao_diaria(bruto1, taxa_aa) * 17, 2), date(2026, 12, 5)),
            Despesa("AUDITORIA EXTERNA", -15_000.00, venc_auditoria),
        ]
        pl1 = round(bruto1 + sum(d.valor for d in desp1), 2)
        cotas1 = spec["cotas"]
        c1 = Carteira(cod, d1, round(pl1 / cotas1, 8), cotas1, pl1, caixa1, pos1, desp1, [])
        c1.salvar(pastas.aprovadas_do_dia(d1) / f"{cod}.json")

        # ---- D0 (no portal do administrador) ----
        pos0 = _posicoes(spec["itens"], p0)
        if cod == PRECO_ERRADO[0]:
            for p in pos0:
                if p.ativo == PRECO_ERRADO[1]:
                    p.preco = round(p.preco * PRECO_ERRADO[2], 6)
                    p.valor = round(p.quantidade * p.preco, 2)
        caixa = round(caixa1 * (1 + cdi_dia), 2)
        if cod == fundo_am:  # o valor amortizado entra no caixa: a rentabilidade fica preservada
            qtd = dict(spec["itens"])[ativo_am]
            caixa = round(caixa + qtd * preco_pre_amort * perc_am, 2)
        desp0 = [
            Despesa(TAXA_ADM, round(desp1[0].valor - provisao_diaria(pl1, taxa_aa), 2), desp1[0].vencimento),
            Despesa(desp1[1].descricao, desp1[1].valor, desp1[1].vencimento),
        ]
        pl_pre = round(sum(p.valor for p in pos0) + caixa + sum(d.valor for d in desp0), 2)
        cota0 = round(pl_pre / cotas1, 8)

        movs, liq_valor, liq_cotas = [], 0.0, 0.0
        for tipo, cotista, nome, valor in MOVIMENTOS.get(cod, []):
            cotas = round(valor / cota0, 8)
            sinal = 1 if tipo == "aplicacao" else -1
            movs.append(Movimento(tipo, cotista, nome, valor, cotas))
            liq_valor += sinal * valor
            liq_cotas += sinal * cotas
        caixa = round(caixa + liq_valor, 2)
        c0 = Carteira(cod, d0, cota0, round(cotas1 + liq_cotas, 8), round(pl_pre + liq_valor, 2),
                      caixa, pos0, desp0, movs)
        if cod != FALHA_COLETA:
            c0.salvar(pastas.fonte_admin / d0.isoformat() / f"{cod}.json")
        extrato[cod] = caixa

    extrato[DIFERENCA_EXTRATO[0]] = round(extrato[DIFERENCA_EXTRATO[0]] - DIFERENCA_EXTRATO[1], 2)

    # ---- cadastro e referências ----
    cadastro = pastas.cadastro
    cadastro.mkdir(parents=True, exist_ok=True)
    fundos = [dict(f, destinatarios=[f"cotistas.{f['codigo'].lower()}@example.com"]) for f in FUNDOS]
    _json(cadastro / "fundos.json", fundos)
    _json(cadastro / "marcas.json", MARCAS)
    _csv(cadastro / "cotistas.csv", ["codigo", "nome"],
         [[f"C{i:03d}", f"Cotista Exemplo {i:02d}"] for i in range(1, 11)])

    ref = pastas.referencias
    ref.mkdir(parents=True, exist_ok=True)
    _csv(ref / f"precos_{d0.isoformat()}.csv", ["ativo", "preco"], [[a, f"{p:.6f}"] for a, p in sorted(p0.items())])
    _csv(ref / f"extrato_{d0.isoformat()}.csv", ["fundo", "saldo"], [[k, f"{v:.2f}"] for k, v in sorted(extrato.items())])
    _csv(ref / "cdi.csv", ["data", "taxa_dia"], [[d.isoformat(), f"{cdi_dia:.10f}"] for d in (d1, d0)])

    _json(pastas.base / "verificador.json", {"tarefas": [
        {"nome": "Coleta de carteiras", "tipo": "arquivo_recente", "padrao": "entrada/*/*.json", "max_horas": 24},
        {"nome": "Batimento", "tipo": "arquivo_recente", "padrao": "saida/batimento_*.html", "max_horas": 24},
        {"nome": "Envio de carteiras (log)", "tipo": "log_sem_erro", "padrao": "logs/fundops_*.log",
         "palavras": ["ERROR", "Traceback"]},
        {"nome": "Consolidação de cotas", "tipo": "arquivo_recente", "padrao": "saida/cotas_consolidadas.csv",
         "max_horas": 24},
        {"nome": "Arquivos de abertura", "tipo": "arquivo_recente", "padrao": "saida/abertura/*/movimentos_passivo.csv",
         "max_horas": 24},
    ]})
    (pastas.base / MARCADOR).write_text("pasta gerada por fundops gerar-dados\n", encoding="utf-8")


def _json(caminho: Path, dados) -> None:
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def _csv(caminho: Path, cabecalho: list[str], linhas: list[list[str]]) -> None:
    with caminho.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.writer(f)
        escritor.writerow(cabecalho)
        escritor.writerows(linhas)
