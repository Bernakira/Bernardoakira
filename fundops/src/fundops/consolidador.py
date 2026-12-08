"""Consolidação das cotas do dia num histórico único (CSV) e lista de fundos faltantes."""

from __future__ import annotations

import csv
import logging
from datetime import date
from pathlib import Path

from fundops.analise import percentual_cdi, rentabilidade
from fundops.config import Pastas
from fundops.fontes import Fontes, carteira_anterior
from fundops.modelos import Carteira

log = logging.getLogger(__name__)

CAMPOS = ["data", "fundo", "nome", "cota", "pl", "rentabilidade_dia", "pct_cdi"]


def consolidar(pastas: Pastas, d: date, fontes: Fontes | None = None) -> tuple[Path, list[str]]:
    """Grava/atualiza saida/cotas_consolidadas.csv. Reexecutar no mesmo dia não duplica linhas."""
    fontes = fontes or Fontes(pastas)
    cdi_dia = fontes.cdi().get(d)
    novas: dict[tuple[str, str], dict[str, str]] = {}
    faltantes = []

    for codigo, fundo in sorted(fontes.fundos().items()):
        arquivo = pastas.aprovadas_do_dia(d) / f"{codigo}.json"
        if not arquivo.exists():
            faltantes.append(codigo)
            continue
        carteira = Carteira.carregar(arquivo)
        rent = rentabilidade(carteira, carteira_anterior(pastas, codigo, d))
        pc = percentual_cdi(rent, cdi_dia)
        novas[(d.isoformat(), codigo)] = {
            "data": d.isoformat(),
            "fundo": codigo,
            "nome": fundo.nome,
            "cota": f"{carteira.cota:.8f}",
            "pl": f"{carteira.pl:.2f}",
            "rentabilidade_dia": "" if rent is None else f"{rent:.8f}",
            "pct_cdi": "" if pc is None else f"{pc:.4f}",
        }

    destino = pastas.saida / "cotas_consolidadas.csv"
    linhas: dict[tuple[str, str], dict[str, str]] = {}
    if destino.exists():
        with destino.open(encoding="utf-8", newline="") as f:
            linhas = {(l["data"], l["fundo"]): l for l in csv.DictReader(f)}
    linhas.update(novas)

    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=CAMPOS)
        escritor.writeheader()
        for chave in sorted(linhas):
            escritor.writerow(linhas[chave])

    log.info("Consolidação %s: %d cotas, %d faltantes", d, len(novas), len(faltantes))
    return destino, faltantes
