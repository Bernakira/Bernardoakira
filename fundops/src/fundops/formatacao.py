"""Formatação no padrão brasileiro (R$ 1.234,56 / 0,45% / 26/11/2026)."""

from __future__ import annotations

import re
import unicodedata
from datetime import date


def _padrao_br(texto: str) -> str:
    return texto.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def num(valor: float, casas: int = 2) -> str:
    """Número com separador de milhar e vírgula decimal."""
    return _padrao_br(f"{valor:,.{casas}f}")


def brl(valor: float) -> str:
    """Valor em reais: -1234.5 -> '-R$ 1.234,50'."""
    sinal = "-" if round(valor, 2) < 0 else ""
    return f"{sinal}R$ {num(abs(valor), 2)}"


def pct(valor: float | None, casas: int = 2) -> str:
    """Fração em percentual: 0.0123 -> '1,23%'. None vira travessão."""
    if valor is None:
        return "—"
    return f"{num(valor * 100, casas)}%"


def data_br(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def slug(texto: str, limite: int = 80) -> str:
    """Texto seguro para nome de arquivo: sem acento, espaço ou símbolo."""
    ascii_ = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "_", ascii_).strip("_")[:limite]
