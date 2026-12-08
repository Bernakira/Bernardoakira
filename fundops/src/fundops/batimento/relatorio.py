"""Tela HTML do batimento: resumo de todos os fundos e o detalhe de cada checagem."""

from __future__ import annotations

from collections import Counter
from datetime import date
from html import escape

from fundops.batimento.executor import ResultadoFundo
from fundops.formatacao import brl, data_br, num, pct
from fundops.html_base import pagina, selo
from fundops.modelos import Fundo, Status


def gerar_html(d: date, resultados: list[ResultadoFundo], fundos: dict[str, Fundo]) -> str:
    ordem = sorted(resultados, key=lambda r: (-r.status.peso, r.fundo.nome))
    contagem = Counter(r.status for r in resultados)
    sem_carteira = sorted(
        (f for cod, f in fundos.items() if cod not in {r.fundo.codigo for r in resultados}),
        key=lambda f: f.nome,
    )

    cartoes = "".join(
        f'<div class="cartao">{selo(s)}<b>{contagem.get(s, 0)}</b></div>'
        for s in (Status.DIVERGENTE, Status.ATENCAO, Status.OK)
    )
    cartoes += f'<div class="cartao">Sem carteira<b>{len(sem_carteira)}</b></div>'

    linhas = "".join(
        "<tr>"
        f'<td><a href="#f-{escape(r.fundo.codigo)}">{escape(r.fundo.nome)}</a></td>'
        f"<td>{selo(r.status)}</td>"
        f'<td class="num">{brl(r.carteira.pl)}</td>'
        f'<td class="num">{num(r.carteira.cota, 8)}</td>'
        f'<td class="num">{pct(r.rentabilidade, 4)}</td>'
        f'<td class="num">{"—" if r.pct_cdi is None else num(r.pct_cdi * 100, 1) + "%"}</td>'
        "</tr>"
        for r in ordem
    )
    resumo = (
        "<table><thead><tr><th>Fundo</th><th>Status</th><th class=\"num\">PL</th>"
        "<th class=\"num\">Cota</th><th class=\"num\">Rent. dia</th><th class=\"num\">% CDI</th>"
        f"</tr></thead><tbody>{linhas}</tbody></table>"
    )

    faltantes = ""
    if sem_carteira:
        itens = "".join(f"<li>{escape(f.nome)}</li>" for f in sem_carteira)
        faltantes = f"<section><h2>Sem carteira no dia</h2><ul>{itens}</ul></section>"

    detalhes = "".join(_detalhe(r) for r in ordem)
    corpo = (
        f"<h1>Batimento de carteiras</h1>"
        f'<p class="sub">Carteiras de {data_br(d)} · conferência antes da aprovação</p>'
        f'<div class="cartoes">{cartoes}</div>{resumo}{faltantes}{detalhes}'
    )
    return pagina(f"Batimento {data_br(d)}", corpo)


def _detalhe(r: ResultadoFundo) -> str:
    linhas = "".join(
        f"<tr><td>{escape(x.checagem)}</td><td>{selo(x.status)}</td><td>{escape(x.mensagem)}</td></tr>"
        for x in r.resultados
    )
    return (
        f'<section id="f-{escape(r.fundo.codigo)}">'
        f'<div class="cabeca"><h2>{escape(r.fundo.nome)}</h2>{selo(r.status)}</div>'
        "<table><thead><tr><th style=\"width:200px\">Checagem</th><th style=\"width:110px\">Status</th>"
        f"<th>Detalhe</th></tr></thead><tbody>{linhas}</tbody></table></section>"
    )
