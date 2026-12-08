"""Monta o e-mail da carteira: rentabilidade, maiores ganhos e perdas, despesas e amortizações.

O HTML usa tabelas e estilos inline, que é o que os clientes de e-mail respeitam.
As cores e a assinatura vêm da marca do fundo (cadastro/marcas.json).
"""

from __future__ import annotations

import csv
import io
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from html import escape

from fundops.analise import Amortizacao, percentual_cdi, rentabilidade, resultado_por_ativo
from fundops.formatacao import brl, data_br, num, pct
from fundops.modelos import Carteira, Fundo

QTD_DESTAQUES = 5


def montar_email(
    fundo: Fundo,
    marca: dict[str, str],
    carteira: Carteira,
    anterior: Carteira | None,
    cdi_dia: float | None,
    amortizacoes: list[Amortizacao] | None = None,
) -> EmailMessage:
    amortizacoes = amortizacoes or []
    rent = rentabilidade(carteira, anterior)
    pc = percentual_cdi(rent, cdi_dia)
    resultados = resultado_por_ativo(carteira, anterior)
    ganhos = [x for x in resultados if x[1] > 0][:QTD_DESTAQUES]
    perdas = [x for x in reversed(resultados) if x[1] < 0][:QTD_DESTAQUES]

    msg = EmailMessage()
    msg["Subject"] = f"Carteira {fundo.nome} - {data_br(carteira.data)}"
    msg["From"] = marca["remetente"]
    msg["To"] = ", ".join(fundo.destinatarios)
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=marca["remetente"].split("@")[-1])
    msg.set_content(_texto(fundo, marca, carteira, rent, pc, amortizacoes))
    msg.add_alternative(_html(fundo, marca, carteira, rent, pc, ganhos, perdas, amortizacoes), subtype="html")
    msg.add_attachment(
        _csv_posicoes(carteira).encode("utf-8-sig"),
        maintype="text",
        subtype="csv",
        filename=f"carteira_{fundo.codigo}_{carteira.data.isoformat()}.csv",
    )
    return msg


def _texto(fundo, marca, c, rent, pc, amortizacoes) -> str:
    linhas = [
        f"{fundo.nome} - carteira de {data_br(c.data)}",
        "",
        f"Rentabilidade do dia: {pct(rent, 4)}" + ("" if pc is None else f" ({num(pc * 100, 1)}% do CDI)"),
        f"PL: {brl(c.pl)}",
        f"Cota: {num(c.cota, 8)}",
    ]
    if amortizacoes:
        linhas += ["", "Amortizações nos fundos investidos:"]
        for a in amortizacoes:
            linhas.append(
                f"- {a.ativo}: cota pré-amortização {num(a.cota_antes, 6)} / cota amortizada {num(a.cota_depois, 6)}"
            )
    linhas += ["", "A carteira completa segue em anexo.", "", marca["assinatura"]]
    return "\n".join(linhas)


def _html(fundo, marca, c, rent, pc, ganhos, perdas, amortizacoes) -> str:
    primaria, destaque = marca["cor_primaria"], marca["cor_destaque"]
    fonte = "font-family:Segoe UI,Arial,sans-serif;"
    pc_txt = "" if pc is None else f"{num(pc * 100, 1)}% do CDI"

    blocos = [
        f'<tr><td style="background:{primaria};color:#fff;padding:18px 24px;{fonte}font-size:15px;'
        f'font-weight:600;letter-spacing:.5px">{escape(marca["nome"])}</td></tr>',
        f'<tr><td style="padding:24px 24px 8px;{fonte}">'
        f'<div style="font-size:13px;color:#5B6475">Carteira de {data_br(c.data)}</div>'
        f'<div style="font-size:20px;font-weight:600;color:#1D2430">{escape(fundo.nome)}</div></td></tr>',
        f'<tr><td style="padding:8px 24px 16px;{fonte}">'
        f'<span style="font-size:34px;font-weight:700;color:{destaque}">{pct(rent, 4)}</span>'
        f'<span style="font-size:14px;color:#5B6475;margin-left:10px">no dia · {pc_txt}</span>'
        f'<div style="font-size:14px;color:#1D2430;margin-top:6px">PL {brl(c.pl)} · Cota {num(c.cota, 8)}</div>'
        "</td></tr>",
    ]
    if amortizacoes:
        linhas = "".join(
            f"<tr><td style='padding:4px 0'>{escape(a.ativo)}</td>"
            f"<td style='padding:4px 0;text-align:right'>{num(a.cota_antes, 6)}</td>"
            f"<td style='padding:4px 0;text-align:right'>{num(a.cota_depois, 6)}</td></tr>"
            for a in amortizacoes
        )
        blocos.append(
            f'<tr><td style="padding:8px 24px;{fonte}font-size:14px">'
            f'<div style="font-weight:600;margin-bottom:6px">Amortizações nos fundos investidos</div>'
            '<table width="100%" cellpadding="0" cellspacing="0" style="font-size:14px">'
            "<tr style='color:#5B6475'><td>Fundo</td><td style='text-align:right'>Cota pré-amortização</td>"
            f"<td style='text-align:right'>Cota amortizada</td></tr>{linhas}</table></td></tr>"
        )
    if ganhos or perdas:
        blocos.append(_bloco_destaques("Maiores ganhos do dia", ganhos, primaria, fonte))
        blocos.append(_bloco_destaques("Maiores perdas do dia", perdas, "#B54A3A", fonte))
    if c.despesas:
        linhas = "".join(
            f"<tr><td style='padding:4px 0'>{escape(d.descricao)}</td>"
            f"<td style='padding:4px 0;text-align:right'>{brl(d.valor)}</td>"
            f"<td style='padding:4px 0;text-align:right'>{data_br(d.vencimento)}</td></tr>"
            for d in c.despesas
        )
        blocos.append(
            f'<tr><td style="padding:8px 24px;{fonte}font-size:14px">'
            '<div style="font-weight:600;margin-bottom:6px">Despesas provisionadas</div>'
            '<table width="100%" cellpadding="0" cellspacing="0" style="font-size:14px">'
            "<tr style='color:#5B6475'><td>Despesa</td><td style='text-align:right'>Valor</td>"
            f"<td style='text-align:right'>Vencimento</td></tr>{linhas}</table></td></tr>"
        )
    blocos.append(
        f'<tr><td style="padding:16px 24px 24px;{fonte}font-size:13px;color:#5B6475;'
        f'border-top:1px solid #E3E6EB">A carteira completa segue em anexo.<br>'
        f"<b style='color:{primaria}'>{escape(marca['assinatura'])}</b></td></tr>"
    )
    return (
        f'<!doctype html><html><body style="margin:0;background:{marca.get("cor_fundo", "#F4F5F7")}">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:24px 8px">'
        '<table role="presentation" width="640" cellpadding="0" cellspacing="0" '
        'style="background:#fff;border:1px solid #E3E6EB;border-radius:8px;overflow:hidden">'
        + "".join(blocos)
        + "</table></td></tr></table></body></html>"
    )


def _bloco_destaques(titulo, itens, cor, fonte) -> str:
    if not itens:
        return ""
    maior = max(abs(v) for _, v in itens) or 1
    linhas = "".join(
        "<tr>"
        f"<td style='padding:3px 8px 3px 0;width:130px'>{escape(p.ativo)}</td>"
        f"<td style='padding:3px 0'><div style='background:{cor};height:10px;width:{max(2, round(abs(v) / maior * 100))}%;"
        "border-radius:2px'></div></td>"
        f"<td style='padding:3px 0 3px 8px;text-align:right;white-space:nowrap;width:120px'>{brl(v)}</td>"
        "</tr>"
        for p, v in itens
    )
    return (
        f'<tr><td style="padding:8px 24px;{fonte}font-size:14px">'
        f'<div style="font-weight:600;margin-bottom:6px">{escape(titulo)}</div>'
        f'<table width="100%" cellpadding="0" cellspacing="0" style="font-size:14px">{linhas}</table></td></tr>'
    )


def _csv_posicoes(c: Carteira) -> str:
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";")
    escritor.writerow(["ativo", "classe", "quantidade", "preco", "valor"])
    for p in c.posicoes:
        escritor.writerow([p.ativo, p.classe, num(p.quantidade, 2), num(p.preco, 6), num(p.valor, 2)])
    escritor.writerow(["CAIXA", "", "", "", num(c.caixa, 2)])
    for d in c.despesas:
        escritor.writerow([d.descricao, "despesa", "", "", num(d.valor, 2)])
    escritor.writerow(["PL", "", "", "", num(c.pl, 2)])
    return saida.getvalue()
