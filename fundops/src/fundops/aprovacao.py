"""Aprovação das carteiras conferidas.

- OK: aprovada (vai para a pasta de aprovadas, de onde sai o e-mail).
- Atenção: fica pendente até uma pessoa revisar e forçar (--forcar CODIGO).
- Divergente: bloqueada; é preciso corrigir na origem e coletar de novo.
Toda decisão vai para um log CSV com usuário e horário.
"""

from __future__ import annotations

import csv
import getpass
import logging
import shutil
from dataclasses import dataclass
from datetime import date, datetime
from typing import Iterable

from fundops.batimento import ResultadoFundo
from fundops.config import Pastas
from fundops.modelos import Status

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Decisao:
    fundo: str
    status: Status
    decisao: str  # aprovada | pendente | bloqueada | ja_aprovada | sem_arquivo
    motivo: str


def aprovar(
    pastas: Pastas, d: date, resultados: Iterable[ResultadoFundo], forcar: Iterable[str] = ()
) -> list[Decisao]:
    forcar = set(forcar)
    decisoes = []
    for r in resultados:
        codigo = r.fundo.codigo
        origem = pastas.entrada_do_dia(d) / f"{codigo}.json"
        destino = pastas.aprovadas_do_dia(d) / f"{codigo}.json"
        if destino.exists():
            dec = Decisao(codigo, r.status, "ja_aprovada", "Carteira já estava aprovada.")
        elif not origem.exists():
            dec = Decisao(codigo, r.status, "sem_arquivo", "Arquivo de entrada não encontrado.")
        elif r.status is Status.DIVERGENTE:
            motivo = next(x.mensagem for x in r.resultados if x.status is Status.DIVERGENTE)
            dec = Decisao(codigo, r.status, "bloqueada", motivo)
        elif r.status is Status.ATENCAO and codigo not in forcar:
            dec = Decisao(codigo, r.status, "pendente", f"Revisar e aprovar com --forcar {codigo}.")
        else:
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(origem), str(destino))
            motivo = "Aprovada após revisão manual." if r.status is Status.ATENCAO else "Batimento OK."
            dec = Decisao(codigo, r.status, "aprovada", motivo)
        log.info("Aprovação %s %s: %s", d.isoformat(), codigo, dec.decisao)
        decisoes.append(dec)
    _registrar(pastas, d, decisoes)
    return decisoes


def _registrar(pastas: Pastas, d: date, decisoes: list[Decisao]) -> None:
    caminho = pastas.saida / "aprovacoes.csv"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = not caminho.exists()
    agora = datetime.now().isoformat(timespec="seconds")
    usuario = getpass.getuser()
    with caminho.open("a", encoding="utf-8", newline="") as f:
        escritor = csv.writer(f)
        if novo:
            escritor.writerow(["data_carteira", "fundo", "status_batimento", "decisao", "motivo", "usuario", "horario"])
        for x in decisoes:
            escritor.writerow([d.isoformat(), x.fundo, x.status.value, x.decisao, x.motivo, usuario, agora])
