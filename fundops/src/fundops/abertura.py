"""Abertura do dia no sistema de destino (passivo).

A partir das carteiras aprovadas, gera os arquivos de importação:
- movimentos_passivo.csv: aplicações e resgates do dia;
- novos_cotistas.csv: cotistas que ainda não estão no cadastro.
Antes de gerar, confere se os movimentos explicam a variação da quantidade de cotas.
"""

from __future__ import annotations

import csv
import logging
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from fundops.config import Pastas
from fundops.fontes import Fontes, carteira_anterior
from fundops.modelos import Carteira

log = logging.getLogger(__name__)

TOLERANCIA_COTAS = 0.01
SINAL = {"aplicacao": 1, "resgate": -1}


@dataclass
class ResultadoAbertura:
    pasta: Path
    movimentos: int = 0
    novos_cotistas: list[str] = field(default_factory=list)
    inconsistencias: list[str] = field(default_factory=list)


def gerar_abertura(pastas: Pastas, d: date, fontes: Fontes | None = None) -> ResultadoAbertura:
    fontes = fontes or Fontes(pastas)
    fundos, cadastrados = fontes.fundos(), fontes.cotistas()
    resultado = ResultadoAbertura(pasta=pastas.saida / "abertura" / d.isoformat())
    movimentos: list[dict[str, str]] = []
    novos: dict[str, str] = {}

    for arquivo in sorted(pastas.aprovadas_do_dia(d).glob("*.json")):
        c = Carteira.carregar(arquivo)
        fundo = fundos[c.fundo]
        liquido = 0.0
        for m in c.movimentos:
            sinal = SINAL.get(m.tipo)
            if sinal is None:
                resultado.inconsistencias.append(f"{c.fundo}: tipo de movimento desconhecido '{m.tipo}'.")
                continue
            liquido += sinal * m.cotas
            movimentos.append(
                {
                    "data": d.isoformat(),
                    "cnpj_fundo": fundo.cnpj,
                    "codigo_fundo": c.fundo,
                    "cotista": m.cotista,
                    "tipo": m.tipo,
                    "valor": f"{m.valor:.2f}",
                    "cotas": f"{m.cotas:.8f}",
                    "cota": f"{c.cota:.8f}",
                }
            )
            if m.cotista not in cadastrados:
                novos.setdefault(m.cotista, m.nome_cotista)

        anterior = carteira_anterior(pastas, c.fundo, d)
        if anterior is not None:
            variacao = c.cotas_emitidas - anterior.cotas_emitidas
            if abs(variacao - liquido) > TOLERANCIA_COTAS:
                resultado.inconsistencias.append(
                    f"{c.fundo}: os movimentos somam {liquido:,.8f} cotas, "
                    f"mas a quantidade de cotas variou {variacao:,.8f}."
                )

    resultado.pasta.mkdir(parents=True, exist_ok=True)
    _gravar(resultado.pasta / "movimentos_passivo.csv", movimentos,
            ["data", "cnpj_fundo", "codigo_fundo", "cotista", "tipo", "valor", "cotas", "cota"])
    _gravar(resultado.pasta / "novos_cotistas.csv",
            [{"codigo": k, "nome": v} for k, v in sorted(novos.items())], ["codigo", "nome"])
    resultado.movimentos = len(movimentos)
    resultado.novos_cotistas = sorted(novos)
    log.info("Abertura %s: %d movimentos, %d novos cotistas, %d inconsistências",
             d, resultado.movimentos, len(novos), len(resultado.inconsistencias))
    return resultado


def _gravar(caminho: Path, linhas: list[dict[str, str]], campos: list[str]) -> None:
    with caminho.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=campos)
        escritor.writeheader()
        escritor.writerows(linhas)
