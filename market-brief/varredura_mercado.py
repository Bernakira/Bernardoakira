# -*- coding: utf-8 -*-
"""Varredura diária do mercado .

Busca números (Banco Central, Yahoo Finance) e manchetes (RSS), monta uma tela
HTML com Mercado brasileiro / Mercado lá fora / Notícias e abre no navegador.

Uso:  python varredura_mercado.py            (gera e abre)
      python varredura_mercado.py --nao-abrir
"""
import datetime as dt
import html
import os
import sys
import webbrowser
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

import requests
from urllib.parse import quote

PASTA = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(PASTA, "telas")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
TIMEOUT = 20

# ----------------------------------------------------------------- ativos
BRASIL = [
    ("Ibovespa", "^BVSP", "pts"),
    ("Dólar (USD/BRL)", "BRL=X", "R$"),
    ("Euro (EUR/BRL)", "EURBRL=X", "R$"),
    ("Petrobras PN", "PETR4.SA", "R$"),
    ("Vale ON", "VALE3.SA", "R$"),
    ("Itaú PN", "ITUB4.SA", "R$"),
    ("BTG Pactual Unit", "BPAC11.SA", "R$"),
    ("EWZ (Brasil em NY)", "EWZ", "US$"),
]
EXTERIOR = {
    "Estados Unidos": [
        ("S&P 500", "^GSPC", "pts"),
        ("Nasdaq", "^IXIC", "pts"),
        ("Dow Jones", "^DJI", "pts"),
        ("Treasury 10 anos", "^TNX", "%"),
        ("VIX (medo)", "^VIX", "pts"),
        ("DXY (dólar global)", "DX-Y.NYB", "pts"),
    ],
    "Europa e Ásia": [
        ("Euro Stoxx 50", "^STOXX50E", "pts"),
        ("FTSE 100 (Londres)", "^FTSE", "pts"),
        ("DAX (Alemanha)", "^GDAXI", "pts"),
        ("Nikkei (Japão)", "^N225", "pts"),
        ("Hang Seng (Hong Kong)", "^HSI", "pts"),
        ("Xangai", "000001.SS", "pts"),
    ],
    "Commodities e cripto": [
        ("Petróleo Brent", "BZ=F", "US$"),
        ("Petróleo WTI", "CL=F", "US$"),
        ("Ouro", "GC=F", "US$"),
        ("Minério de ferro", "TIO=F", "US$"),
        ("Bitcoin", "BTC-USD", "US$"),
    ],
}
NOTICIAS = {
    "Brasil": [
        ("Valor Econômico", "https://valor.globo.com/rss/valor"),
        ("InfoMoney", "https://www.infomoney.com.br/feed/"),
        ("Google Notícias", "https://news.google.com/rss/search?q=mercado+financeiro+OR+ibovespa+OR+copom+when:1d&hl=pt-BR&gl=BR&ceid=BR:pt-419"),
    ],
    "Lá fora": [
        ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
        ("Google News", "https://news.google.com/rss/search?q=stock+market+OR+fed+OR+treasury+when:1d&hl=en-US&gl=US&ceid=US:en"),
    ],
}


# ----------------------------------------------------------------- coleta
def yahoo(ticker):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{requests.utils.quote(ticker)}"
    r = requests.get(url, params={"range": "1y", "interval": "1d"}, headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    ts = res.get("timestamp") or []
    fech = res["indicators"]["quote"][0]["close"]
    serie = [(dt.date.fromtimestamp(t), c) for t, c in zip(ts, fech) if c is not None]
    if len(serie) < 2:
        raise ValueError("sem dados")
    ult_d, ult = serie[-1]
    ant = serie[-2][1]

    def desde(dias):
        alvo = ult_d - dt.timedelta(days=dias)
        base = [c for d, c in serie if d <= alvo]
        return (ult / base[-1] - 1) * 100 if base else None

    ano = [c for d, c in serie if d.year < ult_d.year]
    return {
        "data": ult_d, "valor": ult,
        "dia": (ult / ant - 1) * 100,
        "sem": desde(7), "mes": desde(30),
        "ano": (ult / ano[-1] - 1) * 100 if ano else None,
        "spark": [c for _, c in serie[-30:]],
    }


def sgs(codigo, n=1):
    url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados/ultimos/{n}?formato=json"
    r = requests.get(url, headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()


def juros_brasil():
    out = {}
    try:
        s = sgs(432)[-1]
        out["Selic meta"] = (br(f"{float(s['valor']):.2f}") + "% a.a.", s["data"])
    except Exception as e:
        out["Selic meta"] = ("—", str(e)[:40])
    try:
        s = sgs(12)[-1]
        anual = ((1 + float(s["valor"]) / 100) ** 252 - 1) * 100
        out["CDI"] = (br(f"{anual:.2f}") + "% a.a. (" + br(f"{float(s['valor']):.6f}") + "% no dia)", s["data"])
    except Exception as e:
        out["CDI"] = ("—", str(e)[:40])
    try:
        s = sgs(1)[-1]
        out["PTAX venda"] = ("R$ " + br(f"{float(s['valor']):.4f}"), s["data"])
    except Exception as e:
        out["PTAX venda"] = ("—", str(e)[:40])
    try:
        ult = sgs(433, 12)
        acum = 1.0
        for x in ult:
            acum *= 1 + float(x["valor"]) / 100
        out["IPCA"] = (br(f"{float(ult[-1]['valor']):.2f}") + "% no mês · " + br(f"{(acum - 1) * 100:.2f}") + "% em 12 meses", ult[-1]["data"][3:])
    except Exception as e:
        out["IPCA"] = ("—", str(e)[:40])
    return out


def focus():
    """Últimas medianas do Boletim Focus (ano corrente e próximo)."""
    ano = dt.date.today().year
    url = ("https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/"
           "ExpectativasMercadoAnuais")
    linhas = {}
    for ind in ["IPCA", "Selic", "PIB Total", "Câmbio"]:
        try:
            filtro = quote(f"Indicador eq '{ind}' and baseCalculo eq 0")
            r = requests.get(f"{url}?$top=10&$format=json&$orderby=Data%20desc&$filter={filtro}"
                             "&$select=Data,DataReferencia,Mediana", headers=UA, timeout=TIMEOUT)
            r.raise_for_status()
            dados = r.json()["value"]
            data = dados[0]["Data"]
            vals = {d["DataReferencia"]: d["Mediana"] for d in dados if d["Data"] == data}
            linhas[ind] = (vals.get(str(ano)), vals.get(str(ano + 1)), data)
        except Exception:
            linhas[ind] = (None, None, None)
    return ano, linhas


def rss(url, n=8):
    r = requests.get(url, headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    raiz = ET.fromstring(r.content)
    itens = []
    for it in raiz.iter("item"):
        titulo = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        quando = (it.findtext("pubDate") or "").strip()
        fonte = it.findtext("source")
        if titulo:
            itens.append((titulo, link, quando[5:22] if quando else "", fonte))
        if len(itens) >= n:
            break
    return itens


# ----------------------------------------------------------------- HTML
def pct(v):
    if v is None:
        return '<td class="num">—</td>'
    cls = "pos" if v > 0 else "neg" if v < 0 else ""
    seta = "▲" if v > 0 else "▼" if v < 0 else ""
    return f'<td class="num {cls}">{seta} {br(f"{abs(v):.2f}")}%</td>'


def valor_fmt(v, un):
    if un == "%":
        return f"{v:.2f}%"
    if un == "R$":
        return f"R$ {v:,.2f}" if v >= 10 else f"R$ {v:,.4f}"
    if un == "US$":
        return f"US$ {v:,.2f}"
    return f"{v:,.0f}" if v > 1000 else f"{v:,.2f}"


def br(s):
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def spark(vals, w=90, h=24):
    if not vals or len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    rng = (hi - lo) or 1
    pts = " ".join(f"{i * w / (len(vals) - 1):.1f},{h - (v - lo) / rng * (h - 2) - 1:.1f}"
                   for i, v in enumerate(vals))
    cor = "var(--pos)" if vals[-1] >= vals[0] else "var(--neg)"
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<polyline fill="none" stroke="{cor}" stroke-width="1.5" points="{pts}"/></svg>')


def tabela(lista, dados):
    linhas = []
    for nome, tk, un in lista:
        d = dados.get(tk)
        if isinstance(d, Exception) or d is None:
            linhas.append(f'<tr><td>{nome}</td><td class="num" colspan="6" style="color:var(--mut)">sem dados</td></tr>')
            continue
        linhas.append(
            f'<tr><td>{nome}<span class="dt">{d["data"]:%d/%m}</span></td>'
            f'<td class="num v">{br(valor_fmt(d["valor"], un))}</td>'
            f'{pct(d["dia"])}{pct(d["sem"])}{pct(d["mes"])}{pct(d["ano"])}'
            f'<td class="sp">{spark(d["spark"])}</td></tr>')
    return ('<table><thead><tr><th>Ativo</th><th class="num">Último</th><th class="num">Dia</th>'
            '<th class="num">Semana</th><th class="num">Mês</th><th class="num">Ano</th><th>30 dias</th></tr></thead>'
            f'<tbody>{"".join(linhas)}</tbody></table>').replace("%</td>", "%</td>")


def destaques(dados, todos):
    """Maiores movimentos do dia entre todos os ativos."""
    mov = [(nome, dados[tk]["dia"]) for nome, tk, _ in todos
           if isinstance(dados.get(tk), dict)]
    mov.sort(key=lambda x: abs(x[1]), reverse=True)
    return "".join(
        f'<span class="chip {"pos" if v > 0 else "neg"}">{nome} {"▲" if v > 0 else "▼"} {br(f"{abs(v):.2f}")}%</span>'
        for nome, v in mov[:6])


def bloco_noticias(grupo):
    out = []
    for fonte, itens in grupo:
        if isinstance(itens, Exception):
            out.append(f'<div class="fonte">{fonte}: <span style="color:var(--mut)">indisponível</span></div>')
            continue
        lis = "".join(
            f'<li><a href="{html.escape(l)}" target="_blank">{html.escape(t)}</a>'
            f'<span class="dt">{html.escape(q)}</span></li>' for t, l, q, _ in itens)
        out.append(f'<div class="fonte">{fonte}</div><ul>{lis}</ul>')
    return "".join(out)


CSS = """
:root{--bg:#f6f7f9;--card:#fff;--tx:#1b1f24;--mut:#6b7280;--ln:#e5e7eb;--pos:#0a7d4f;--neg:#c2410c;--ac:#1d4ed8}
@media (prefers-color-scheme:dark){:root{--bg:#0f1115;--card:#171a21;--tx:#e6e8eb;--mut:#9aa1ab;--ln:#2a2f3a;--pos:#34d399;--neg:#fb923c;--ac:#7aa2ff}}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 "Segoe UI",system-ui,sans-serif;background:var(--bg);color:var(--tx)}
header{padding:22px 32px 6px}h1{margin:0;font-size:22px}header p{margin:4px 0 0;color:var(--mut)}
nav{padding:8px 32px;position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--ln);z-index:2}
nav a{margin-right:18px;color:var(--ac);text-decoration:none;font-weight:600}
main{padding:16px 32px 40px;max-width:1400px}
section{margin-bottom:28px}h2{font-size:18px;margin:0 0 10px}h3{font-size:14px;margin:16px 0 6px;color:var(--mut);text-transform:uppercase;letter-spacing:.04em}
.card{background:var(--card);border:1px solid var(--ln);border-radius:10px;padding:14px 16px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-bottom:12px}
.kpi .l{color:var(--mut);font-size:12px}.kpi .v{font-size:18px;font-weight:600;margin-top:2px}.kpi .d{color:var(--mut);font-size:11px}
table{width:100%;border-collapse:collapse}th,td{padding:6px 8px;border-bottom:1px solid var(--ln);text-align:left}
th{color:var(--mut);font-weight:500;font-size:12px}.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
td.v{font-weight:600}.pos{color:var(--pos)}.neg{color:var(--neg)}.dt{color:var(--mut);font-size:11px;margin-left:8px}
.sp{width:100px}.chip{display:inline-block;padding:4px 10px;border-radius:999px;border:1px solid var(--ln);background:var(--card);margin:0 6px 6px 0;font-weight:600;font-size:13px}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media(max-width:900px){.cols{grid-template-columns:1fr}}
ul{margin:0 0 10px;padding-left:18px}li{margin:4px 0}li a{color:var(--tx);text-decoration:none}li a:hover{color:var(--ac);text-decoration:underline}
.fonte{font-weight:600;margin:8px 0 4px;color:var(--ac)}
"""


def montar():
    todos_br = BRASIL
    todos_ex = [x for g in EXTERIOR.values() for x in g]
    tickers = [tk for _, tk, _ in todos_br + todos_ex]

    with ThreadPoolExecutor(12) as ex:
        fut_y = {tk: ex.submit(yahoo, tk) for tk in tickers}
        fut_j = ex.submit(juros_brasil)
        fut_f = ex.submit(focus)
        fut_n = {g: [(nome, ex.submit(rss, url)) for nome, url in fontes]
                 for g, fontes in NOTICIAS.items()}

        def res(f):
            try:
                return f.result()
            except Exception as e:
                return e

        dados = {tk: res(f) for tk, f in fut_y.items()}
        juros = res(fut_j)
        foc = res(fut_f)
        noticias = {g: [(nome, res(f)) for nome, f in lst] for g, lst in fut_n.items()}

    agora = dt.datetime.now()
    # Juros / macro Brasil
    kpis = ""
    if isinstance(juros, dict):
        for k, (v, d) in juros.items():
            kpis += f'<div class="card kpi"><div class="l">{k}</div><div class="v">{v}</div><div class="d">ref. {d}</div></div>'
    focus_html = ""
    if isinstance(foc, tuple):
        ano, linhas = foc
        data_f = next((d for _, _, d in linhas.values() if d), "")
        fmt = lambda v: br(f"{v:.2f}") if isinstance(v, (int, float)) else "—"
        rows = "".join(f'<tr><td>{k}</td><td class="num">{fmt(a)}</td><td class="num">{fmt(b)}</td></tr>'
                       for k, (a, b, _) in linhas.items())
        focus_html = (f'<h3>Boletim Focus — medianas ({data_f})</h3><div class="card"><table><thead><tr><th>Indicador</th>'
                      f'<th class="num">{ano}</th><th class="num">{ano + 1}</th></tr></thead><tbody>{rows}</tbody></table></div>')

    ex_html = "".join(f'<h3>{g}</h3><div class="card">{tabela(lst, dados)}</div>' for g, lst in EXTERIOR.items())

    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Varredura de mercado — {agora:%d/%m/%Y}</title><style>{CSS}</style></head><body>
<header><h1>Varredura de mercado</h1><p>{agora:%A, %d/%m/%Y · %H:%M} · fechamentos mais recentes disponíveis</p></header>
<nav><a href="#destaques">Destaques</a><a href="#brasil">Mercado brasileiro</a><a href="#fora">Mercado lá fora</a><a href="#noticias">Notícias</a></nav>
<main>
<section id="destaques"><h2>Maiores movimentos do último pregão</h2>{destaques(dados, todos_br + todos_ex)}</section>
<section id="brasil"><h2>🇧🇷 Mercado brasileiro</h2>
<h3>Juros, câmbio e inflação</h3><div class="grid">{kpis}</div>{focus_html}
<h3>Bolsa e câmbio</h3><div class="card">{tabela(BRASIL, dados)}</div></section>
<section id="fora"><h2>🌎 Mercado lá fora</h2>{ex_html}</section>
<section id="noticias"><h2>📰 Notícias relevantes</h2><div class="cols">
<div class="card"><h3 style="margin-top:0">Brasil</h3>{bloco_noticias(noticias["Brasil"])}</div>
<div class="card"><h3 style="margin-top:0">Lá fora</h3>{bloco_noticias(noticias["Lá fora"])}</div></div></section>
</main></body></html>"""


def main():
    import locale
    try:
        locale.setlocale(locale.LC_TIME, "pt_BR.UTF-8")
    except Exception:
        try:
            locale.setlocale(locale.LC_TIME, "Portuguese_Brazil")
        except Exception:
            pass
    os.makedirs(SAIDA, exist_ok=True)
    pagina = montar()
    arq = os.path.join(SAIDA, f"varredura_{dt.datetime.now():%Y-%m-%d}.html")
    with open(arq, "w", encoding="utf-8") as f:
        f.write(pagina)
    with open(os.path.join(PASTA, "varredura_hoje.html"), "w", encoding="utf-8") as f:
        f.write(pagina)
    print(arq)
    if "--nao-abrir" not in sys.argv:
        webbrowser.open("file:///" + arq.replace("\\", "/"))


if __name__ == "__main__":
    main()
