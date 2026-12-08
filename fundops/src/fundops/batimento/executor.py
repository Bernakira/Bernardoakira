"""Executa o batimento das carteiras do dia e grava o relatório."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from fundops.analise import percentual_cdi, rentabilidade
from fundops.batimento.checagens import Contexto, Resultado, checar_carteira
from fundops.config import Pastas
from fundops.fontes import Fontes, FonteIndisponivel, carteira_anterior
from fundops.modelos import Carteira, Fundo, Status, pior

log = logging.getLogger(__name__)


@dataclass
class ResultadoFundo:
    fundo: Fundo
    carteira: Carteira
    anterior: Carteira | None
    resultados: list[Resultado]
    cdi_dia: float | None

    @property
    def status(self) -> Status:
        return pior(r.status for r in self.resultados)

    @property
    def rentabilidade(self) -> float | None:
        return rentabilidade(self.carteira, self.anterior)

    @property
    def pct_cdi(self) -> float | None:
        return percentual_cdi(self.rentabilidade, self.cdi_dia)


def executar_batimento(pastas: Pastas, d: date, fontes: Fontes | None = None) -> list[ResultadoFundo]:
    fontes = fontes or Fontes(pastas)
    fundos = fontes.fundos()

    try:
        precos = fontes.precos_referencia(d)
    except FonteIndisponivel as erro:
        log.warning("Batimento sem preços de referência: %s", erro)
        precos = None
    try:
        extrato = fontes.extrato(d)
    except FonteIndisponivel as erro:
        log.warning("Batimento sem extrato: %s", erro)
        extrato = None
    cdi_dia = fontes.cdi().get(d)

    resultados = []
    for arquivo in sorted(pastas.entrada_do_dia(d).glob("*.json")):
        carteira = Carteira.carregar(arquivo)
        fundo = fundos.get(carteira.fundo)
        if fundo is None:
            log.warning("Carteira de fundo fora do cadastro ignorada: %s", arquivo.name)
            continue
        anterior = carteira_anterior(pastas, fundo.codigo, d)
        ctx = Contexto(fundo, anterior, precos, extrato, cdi_dia)
        r = ResultadoFundo(fundo, carteira, anterior, checar_carteira(carteira, ctx), cdi_dia)
        log.info("Batimento %s %s: %s", d.isoformat(), fundo.codigo, r.status.value)
        resultados.append(r)
    return resultados


def salvar_relatorio(
    pastas: Pastas, d: date, resultados: list[ResultadoFundo], fundos: dict[str, Fundo] | None = None
) -> Path:
    """Grava a tela HTML e um resumo JSON (para outras ferramentas lerem)."""
    from fundops.batimento.relatorio import gerar_html

    fundos = fundos or Fontes(pastas).fundos()
    pastas.saida.mkdir(parents=True, exist_ok=True)
    destino = pastas.saida / f"batimento_{d.isoformat()}.html"
    destino.write_text(gerar_html(d, resultados, fundos), encoding="utf-8")
    resumo = {r.fundo.codigo: r.status.value for r in resultados}
    (pastas.saida / f"batimento_{d.isoformat()}.json").write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return destino
