"""Verificador da rotina: diz, de manhã, o que rodou, o que atrasou e o que falhou.

As tarefas a vigiar ficam em <dados>/verificador.json. Tipos suportados:
- arquivo_recente: algum arquivo do padrão foi gerado nas últimas `max_horas`?
- log_sem_erro: o log mais recente do padrão está livre das `palavras` de erro?
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Any, Callable

from fundops.config import Pastas
from fundops.html_base import pagina, selo
from fundops.modelos import Status

ROTULOS = {Status.OK: "OK", Status.ATENCAO: "Atrasado", Status.DIVERGENTE: "Falhou"}


@dataclass(frozen=True)
class Verificacao:
    nome: str
    status: Status
    mensagem: str


def _mais_novo(pastas: Pastas, padrao: str) -> Path | None:
    arquivos = [p for p in pastas.base.glob(padrao) if p.is_file()]
    return max(arquivos, key=lambda p: p.stat().st_mtime) if arquivos else None


def _arquivo_recente(pastas: Pastas, tarefa: dict[str, Any], agora: datetime) -> tuple[Status, str]:
    arquivo = _mais_novo(pastas, tarefa["padrao"])
    if arquivo is None:
        return Status.DIVERGENTE, f"Nenhum arquivo encontrado em {tarefa['padrao']}."
    horas = (agora - datetime.fromtimestamp(arquivo.stat().st_mtime)).total_seconds() / 3600
    limite = float(tarefa.get("max_horas", 24))
    if horas > limite:
        return Status.ATENCAO, f"Último arquivo ({arquivo.name}) tem {horas:.1f} h; o limite é {limite:g} h."
    return Status.OK, f"{arquivo.name} gerado há {horas:.1f} h."


def _log_sem_erro(pastas: Pastas, tarefa: dict[str, Any], agora: datetime) -> tuple[Status, str]:
    arquivo = _mais_novo(pastas, tarefa["padrao"])
    if arquivo is None:
        return Status.DIVERGENTE, f"Nenhum log encontrado em {tarefa['padrao']}."
    palavras = tarefa.get("palavras", ["ERROR", "Traceback"])
    with arquivo.open(encoding="utf-8", errors="replace") as f:
        for numero, linha in enumerate(f, start=1):
            if any(p in linha for p in palavras):
                return Status.DIVERGENTE, f"{arquivo.name}, linha {numero}: {linha.strip()[:200]}"
    return Status.OK, f"{arquivo.name} sem erros."


TIPOS: dict[str, Callable[[Pastas, dict[str, Any], datetime], tuple[Status, str]]] = {
    "arquivo_recente": _arquivo_recente,
    "log_sem_erro": _log_sem_erro,
}


def carregar_tarefas(pastas: Pastas) -> list[dict[str, Any]]:
    return json.loads((pastas.base / "verificador.json").read_text(encoding="utf-8"))["tarefas"]


def verificar(pastas: Pastas, tarefas: list[dict[str, Any]] | None = None, agora: datetime | None = None) -> list[Verificacao]:
    tarefas = carregar_tarefas(pastas) if tarefas is None else tarefas
    agora = agora or datetime.now()
    resultado = []
    for t in tarefas:
        funcao = TIPOS.get(t.get("tipo", ""))
        if funcao is None:
            resultado.append(Verificacao(t.get("nome", "?"), Status.DIVERGENTE, f"Tipo desconhecido: {t.get('tipo')}."))
            continue
        try:
            status, mensagem = funcao(pastas, t, agora)
        except Exception as erro:
            status, mensagem = Status.DIVERGENTE, f"Erro ao verificar: {erro}"
        resultado.append(Verificacao(t["nome"], status, mensagem))
    return resultado


def salvar_relatorio(pastas: Pastas, itens: list[Verificacao], agora: datetime | None = None) -> Path:
    agora = agora or datetime.now()
    linhas = "".join(
        f"<tr><td>{escape(v.nome)}</td><td>{selo(v.status, ROTULOS[v.status])}</td><td>{escape(v.mensagem)}</td></tr>"
        for v in itens
    )
    problemas = sum(v.status is not Status.OK for v in itens)
    resumo = "Tudo rodou." if problemas == 0 else f"{problemas} item(ns) pedem atenção."
    corpo = (
        "<h1>Verificador da rotina</h1>"
        f'<p class="sub">{agora:%d/%m/%Y %H:%M} · {escape(resumo)}</p>'
        "<table><thead><tr><th style=\"width:220px\">Tarefa</th><th style=\"width:110px\">Status</th>"
        f"<th>Detalhe</th></tr></thead><tbody>{linhas}</tbody></table>"
    )
    destino = pastas.saida / "verificacao" / f"verificacao_{agora:%Y%m%d_%H%M}.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(pagina("Verificador da rotina", corpo), encoding="utf-8")
    return destino
