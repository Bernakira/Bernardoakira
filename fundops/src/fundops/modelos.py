"""Modelos de dados: fundo, carteira e seus componentes."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Any, Iterable

TAXA_ADM = "TAXA ADMINISTRACAO"


class Status(str, Enum):
    """Resultado de uma checagem. A ordem importa: o pior status vence."""

    OK = "OK"
    ATENCAO = "ATENCAO"
    DIVERGENTE = "DIVERGENTE"

    @property
    def peso(self) -> int:
        return _PESOS[self]

    @property
    def rotulo(self) -> str:
        return _ROTULOS[self]


_PESOS = {Status.OK: 0, Status.ATENCAO: 1, Status.DIVERGENTE: 2}
_ROTULOS = {Status.OK: "OK", Status.ATENCAO: "Atenção", Status.DIVERGENTE: "Divergente"}


def pior(statuses: Iterable[Status]) -> Status:
    """Status mais grave de uma lista (lista vazia = OK)."""
    return max(statuses, key=lambda s: s.peso, default=Status.OK)


@dataclass(frozen=True)
class Fundo:
    codigo: str
    nome: str
    marca: str
    cnpj: str
    taxa_adm_aa: float
    destinatarios: list[str]
    investe_em_fundos: bool = False

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Fundo:
        return cls(
            codigo=d["codigo"],
            nome=d["nome"],
            marca=d["marca"],
            cnpj=d["cnpj"],
            taxa_adm_aa=float(d["taxa_adm_aa"]),
            destinatarios=list(d["destinatarios"]),
            investe_em_fundos=bool(d.get("investe_em_fundos", False)),
        )


@dataclass
class Posicao:
    ativo: str
    classe: str
    quantidade: float
    preco: float
    valor: float


@dataclass
class Despesa:
    descricao: str
    valor: float  # provisões são negativas
    vencimento: date


@dataclass
class Movimento:
    tipo: str  # "aplicacao" ou "resgate"
    cotista: str
    nome_cotista: str
    valor: float
    cotas: float


@dataclass
class Carteira:
    """Carteira diária de um fundo, como enviada pelo administrador."""

    fundo: str
    data: date
    cota: float
    cotas_emitidas: float
    pl: float
    caixa: float
    posicoes: list[Posicao] = field(default_factory=list)
    despesas: list[Despesa] = field(default_factory=list)
    movimentos: list[Movimento] = field(default_factory=list)

    @property
    def valor_ativos(self) -> float:
        return sum(p.valor for p in self.posicoes)

    @property
    def total_despesas(self) -> float:
        return sum(d.valor for d in self.despesas)

    def posicao(self, ativo: str) -> Posicao | None:
        return next((p for p in self.posicoes if p.ativo == ativo), None)

    def total_despesa(self, descricao: str) -> float:
        return sum(d.valor for d in self.despesas if d.descricao == descricao)

    # ---- serialização ----
    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["data"] = self.data.isoformat()
        for desp in d["despesas"]:
            desp["vencimento"] = desp["vencimento"].isoformat()
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Carteira:
        return cls(
            fundo=d["fundo"],
            data=date.fromisoformat(d["data"]),
            cota=float(d["cota"]),
            cotas_emitidas=float(d["cotas_emitidas"]),
            pl=float(d["pl"]),
            caixa=float(d["caixa"]),
            posicoes=[Posicao(**p) for p in d.get("posicoes", [])],
            despesas=[
                Despesa(x["descricao"], float(x["valor"]), date.fromisoformat(x["vencimento"]))
                for x in d.get("despesas", [])
            ],
            movimentos=[Movimento(**m) for m in d.get("movimentos", [])],
        )

    def salvar(self, caminho: Path) -> Path:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return caminho

    @classmethod
    def carregar(cls, caminho: Path) -> Carteira:
        return cls.from_dict(json.loads(caminho.read_text(encoding="utf-8")))
