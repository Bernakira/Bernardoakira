"""Configuração: pastas de trabalho e limites das checagens.

Todos os caminhos saem de uma única pasta base, definida por --dados,
pela variável de ambiente FUNDOPS_DADOS ou, por padrão, ./dados_demo.
Nada de caminho fixo de usuário no código.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

# Limites das checagens
TOLERANCIA_REAIS = 1.00  # diferença aceita em PL, caixa, valor de posição e provisões
LIMITE_PRECO = 0.005  # ±0,50% contra o preço de referência
LIMITE_AMORTIZACAO = -0.005  # cota de fundo investido caindo 0,50% ou mais = amortização
LIMITE_QUEDA_COTA = -0.005  # queda da cota do próprio fundo que pede revisão
DIAS_UTEIS_ANO = 252


@dataclass(frozen=True)
class Pastas:
    base: Path

    @property
    def cadastro(self) -> Path:
        return self.base / "cadastro"

    @property
    def referencias(self) -> Path:
        return self.base / "referencias"

    @property
    def fonte_admin(self) -> Path:
        """Simula o portal/API do administrador de onde as carteiras são baixadas."""
        return self.base / "fonte_admin"

    @property
    def entrada(self) -> Path:
        return self.base / "entrada"

    @property
    def aprovadas(self) -> Path:
        return self.base / "aprovadas"

    @property
    def saida(self) -> Path:
        return self.base / "saida"

    @property
    def logs(self) -> Path:
        return self.base / "logs"

    @property
    def estado(self) -> Path:
        return self.base / "estado.sqlite3"

    @property
    def trava_envio(self) -> Path:
        return self.base / "envio.lock"

    def entrada_do_dia(self, d: date) -> Path:
        return self.entrada / d.isoformat()

    def aprovadas_do_dia(self, d: date) -> Path:
        return self.aprovadas / d.isoformat()


def pastas_padrao(base: str | Path | None = None) -> Pastas:
    if base is None:
        base = os.environ.get("FUNDOPS_DADOS") or Path.cwd() / "dados_demo"
    return Pastas(Path(base).resolve())
