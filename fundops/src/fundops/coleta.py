"""Coleta das carteiras do dia junto ao administrador.

Cada fundo é baixado e gravado pela sua própria chave (o código do fundo).
Uma falha num fundo nunca desloca o arquivo de outro: não há listas paralelas
casadas por posição, e o conteúdo baixado é conferido contra o fundo pedido.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Iterable, Protocol

from fundops.config import Pastas
from fundops.modelos import Carteira

log = logging.getLogger(__name__)


class ErroFonte(Exception):
    """O administrador não entregou a carteira (fora do ar, atraso, arquivo inválido)."""


class FonteAdministrador(Protocol):
    def baixar_carteira(self, codigo: str, d: date) -> Carteira: ...


class FonteSimulada:
    """Lê as carteiras de uma pasta que faz o papel do portal do administrador."""

    def __init__(self, pastas: Pastas) -> None:
        self.pastas = pastas

    def baixar_carteira(self, codigo: str, d: date) -> Carteira:
        caminho = self.pastas.fonte_admin / d.isoformat() / f"{codigo}.json"
        if not caminho.exists():
            raise ErroFonte(f"o administrador não disponibilizou a carteira de {codigo}")
        try:
            return Carteira.carregar(caminho)
        except (json.JSONDecodeError, KeyError, ValueError) as erro:
            raise ErroFonte(f"arquivo inválido para {codigo}: {erro}") from erro


@dataclass
class ResultadoColeta:
    baixadas: dict[str, Path] = field(default_factory=dict)
    falhas: dict[str, str] = field(default_factory=dict)
    ja_aprovadas: list[str] = field(default_factory=list)


def coletar(pastas: Pastas, d: date, fonte: FonteAdministrador, codigos: Iterable[str]) -> ResultadoColeta:
    resultado = ResultadoColeta()
    for codigo in codigos:
        if (pastas.aprovadas_do_dia(d) / f"{codigo}.json").exists():
            resultado.ja_aprovadas.append(codigo)  # não sobrescreve o que já foi aprovado
            continue
        try:
            carteira = fonte.baixar_carteira(codigo, d)
            if carteira.fundo != codigo or carteira.data != d:
                raise ErroFonte(
                    f"pedido {codigo} em {d.isoformat()}, recebido {carteira.fundo} em {carteira.data.isoformat()}"
                )
        except ErroFonte as erro:
            log.warning("Coleta %s %s falhou: %s", d.isoformat(), codigo, erro)
            resultado.falhas[codigo] = str(erro)
            continue
        destino = carteira.salvar(pastas.entrada_do_dia(d) / f"{codigo}.json")
        resultado.baixadas[codigo] = destino
        log.info("Coleta %s %s: ok", d.isoformat(), codigo)
    return resultado
