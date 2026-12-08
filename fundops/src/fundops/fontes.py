"""Leitura do cadastro e das fontes de referência (preços, extrato, CDI)."""

from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

from fundops.config import Pastas
from fundops.modelos import Carteira, Fundo


class FonteIndisponivel(Exception):
    """A fonte de referência não respondeu. Quem chama decide: nunca vira OK."""


def _ler_csv(caminho: Path) -> list[dict[str, str]]:
    with caminho.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Fontes:
    def __init__(self, pastas: Pastas) -> None:
        self.pastas = pastas

    def fundos(self) -> dict[str, Fundo]:
        dados = json.loads((self.pastas.cadastro / "fundos.json").read_text(encoding="utf-8"))
        return {f["codigo"]: Fundo.from_dict(f) for f in dados}

    def marcas(self) -> dict[str, dict[str, str]]:
        return json.loads((self.pastas.cadastro / "marcas.json").read_text(encoding="utf-8"))

    def cotistas(self) -> dict[str, str]:
        caminho = self.pastas.cadastro / "cotistas.csv"
        if not caminho.exists():
            return {}
        return {linha["codigo"]: linha["nome"] for linha in _ler_csv(caminho)}

    def cdi(self) -> dict[date, float]:
        """Taxa DI diária (fração) por data."""
        caminho = self.pastas.referencias / "cdi.csv"
        if not caminho.exists():
            return {}
        return {date.fromisoformat(l["data"]): float(l["taxa_dia"]) for l in _ler_csv(caminho)}

    def precos_referencia(self, d: date) -> dict[str, float]:
        """Preços de mercado do dia (no mundo real: ANBIMA, bolsa, administrador)."""
        caminho = self.pastas.referencias / f"precos_{d.isoformat()}.csv"
        if not caminho.exists():
            raise FonteIndisponivel(f"preços de referência de {d.isoformat()} não encontrados")
        return {l["ativo"]: float(l["preco"]) for l in _ler_csv(caminho)}

    def extrato(self, d: date) -> dict[str, float]:
        """Saldo de caixa por fundo segundo o extrato do custodiante."""
        caminho = self.pastas.referencias / f"extrato_{d.isoformat()}.csv"
        if not caminho.exists():
            raise FonteIndisponivel(f"extrato de {d.isoformat()} não encontrado")
        return {l["fundo"]: float(l["saldo"]) for l in _ler_csv(caminho)}


def carteira_anterior(pastas: Pastas, codigo: str, d: date) -> Carteira | None:
    """Última carteira aprovada do fundo antes da data informada."""
    candidatas = sorted(
        p for p in pastas.aprovadas.glob(f"*/{codigo}.json") if p.parent.name < d.isoformat()
    )
    return Carteira.carregar(candidatas[-1]) if candidatas else None
