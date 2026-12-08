# -*- coding: utf-8 -*-
"""Varredura de mercado — modelo Noite (versão estendida) + versão e-mail.

Gera em noite\\:
  varredura_noite_AAAA-MM-DD.html  — tela completa (abre no navegador)
  email_AAAA-MM-DD.html            — mesma informação em HTML compatível com Outlook
e, com --rascunho, salva o e-mail nos Rascunhos do Outlook (NÃO envia).

Uso:  python varredura_noite.py [--nao-abrir] [--rascunho] [--para email@x]
"""
import datetime as dt
import os
import sys
import webbrowser
from concurrent.futures import ThreadPoolExecutor

import requests

PASTA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PASTA)
import varredura_mercado as vm  # noqa: E402
import modelos_visuais as mv  # noqa: E402
import noticias as nm  # noqa: E402
import carteira_watch as cw  # noqa: E402

SAIDA = os.path.join(PASTA, "noite")
E = mv.E
PARA_PADRAO = "voce@exemplo.com"

# ------------------------------------------------------------------ ativos
G = {
    "br_idx": ("Índices, ETFs e câmbio", [
        ("Ibovespa", "^BVSP", "pts"), ("Small caps (SMAL11)", "SMAL11.SA", "R$"),
        ("Dividendos (DIVO11)", "DIVO11.SA", "R$"), ("FIIs (XFIX11)", "XFIX11.SA", "R$"),
        ("Cripto na B3 (HASH11)", "HASH11.SA", "R$"), ("EWZ (Brasil em NY)", "EWZ", "US$"),
        ("Dólar (USD/BRL)", "BRL=X", "R$"), ("Euro (EUR/BRL)", "EURBRL=X", "R$")]),
    "rf": ("Renda fixa, crédito e FI-Infra (listados)", [
        ("IMA-B (IMAB11)", "IMAB11.SA", "R$"), ("IMA-B 5 (B5P211)", "B5P211.SA", "R$"), ("IRF-M pré (IRFM11)", "IRFM11.SA", "R$"),
        ("FI-Infra Sparta (JURO11)", "JURO11.SA", "R$"), ("FI-Infra CDI (CDII11)", "CDII11.SA", "R$"),
        ("FI-Infra Kinea (KDIF11)", "KDIF11.SA", "R$"), ("FI-Infra BTG (BDIF11)", "BDIF11.SA", "R$"),
        ("FI-Infra Capitânia (CPTI11)", "CPTI11.SA", "R$"), ("FII CRI Kinea (KNCR11)", "KNCR11.SA", "R$"),
        ("FII Maxi Renda (MXRF11)", "MXRF11.SA", "R$")]),
    "br_acoes": ("Ações", [
        ("Petrobras PN", "PETR4.SA", "R$"), ("Vale ON", "VALE3.SA", "R$"), ("Itaú PN", "ITUB4.SA", "R$"),
        ("Bradesco PN", "BBDC4.SA", "R$"), ("Banco do Brasil ON", "BBAS3.SA", "R$"),
        ("BTG Pactual Unit", "BPAC11.SA", "R$"), ("B3 ON", "B3SA3.SA", "R$"), ("WEG ON", "WEGE3.SA", "R$"),
        ("Ambev ON", "ABEV3.SA", "R$"), ("Axia (ex-Eletrobras)", "AXIA3.SA", "R$"),
        ("Suzano ON", "SUZB3.SA", "R$"), ("PRIO ON", "PRIO3.SA", "R$"), ("Localiza ON", "RENT3.SA", "R$"),
        ("Magazine Luiza ON", "MGLU3.SA", "R$")]),
    "eua": ("Índices EUA", [
        ("S&P 500", "^GSPC", "pts"), ("Nasdaq", "^IXIC", "pts"), ("Dow Jones", "^DJI", "pts"),
        ("Russell 2000", "^RUT", "pts"), ("VIX (medo)", "^VIX", "pts"), ("DXY (dólar global)", "DX-Y.NYB", "pts")]),
    "fut": ("Futuros EUA", [
        ("S&P 500 futuro", "ES=F", "pts"), ("Nasdaq futuro", "NQ=F", "pts"),
        ("Dow Jones futuro", "YM=F", "pts"), ("Russell 2000 futuro", "RTY=F", "pts")]),
    "jeua": ("Juros EUA (Treasuries)", [
        ("T-Bill 3 meses", "^IRX", "%"), ("Treasury 5 anos", "^FVX", "%"),
        ("Treasury 10 anos", "^TNX", "%"), ("Treasury 30 anos", "^TYX", "%")]),
    "tech": ("Big techs", [
        ("Apple", "AAPL", "US$"), ("Microsoft", "MSFT", "US$"), ("Nvidia", "NVDA", "US$"),
        ("Amazon", "AMZN", "US$"), ("Alphabet", "GOOGL", "US$"), ("Meta", "META", "US$"), ("Tesla", "TSLA", "US$")]),
    "eur": ("Europa e Ásia", [
        ("Euro Stoxx 50", "^STOXX50E", "pts"), ("FTSE 100 (Londres)", "^FTSE", "pts"),
        ("DAX (Alemanha)", "^GDAXI", "pts"), ("Nikkei (Japão)", "^N225", "pts"),
        ("Hang Seng (Hong Kong)", "^HSI", "pts"), ("Xangai", "000001.SS", "pts")]),
    "com": ("Energia e metais", [
        ("Petróleo Brent", "BZ=F", "US$"), ("Petróleo WTI", "CL=F", "US$"), ("Gás natural", "NG=F", "US$"),
        ("Ouro", "GC=F", "US$"), ("Prata", "SI=F", "US$"), ("Cobre", "HG=F", "US$"), ("Minério de ferro", "TIO=F", "US$")]),
    "agro": ("Agrícolas (¢ por bushel/libra)", [
        ("Soja", "ZS=F", "pts"), ("Milho", "ZC=F", "pts"), ("Café arábica", "KC=F", "pts"),
        ("Açúcar", "SB=F", "pts"), ("Boi gordo (EUA)", "LE=F", "pts")]),
    "cripto": ("Cripto", [
        ("Bitcoin", "BTC-USD", "US$"), ("Ethereum", "ETH-USD", "US$"), ("Solana", "SOL-USD", "US$"),
        ("XRP", "XRP-USD", "US$"), ("BNB", "BNB-USD", "US$")]),
}
HERO = [("Ibovespa", "^BVSP", "pts"), ("Dólar", "BRL=X", "R$"), ("S&P 500", "^GSPC", "pts"), ("Bitcoin", "BTC-USD", "US$")]
VERTICES = [(126, "6 meses"), (252, "1 ano"), (504, "2 anos"), (756, "3 anos"), (1260, "5 anos"), (2520, "10 anos")]


# ------------------------------------------------------------------ coleta
def anbima_dia(d):
    r = requests.post("https://www.anbima.com.br/informacoes/est-termo/CZ-down.asp",
                      data={"Idioma": "PT", "Dt_Ref": d.strftime("%d/%m/%Y"), "saida": "csv"},
                      headers=vm.UA, timeout=30)
    r.raise_for_status()
    txt = r.content.decode("latin-1")
    if "Vertices" not in txt:
        return None
    linhas, on = {}, False
    for ln in txt.splitlines():
        if ln.startswith("Vertices"):
            on = True
            continue
        if on:
            p = ln.split(";")
            if len(p) < 4 or not p[0].strip():
                break
            num = lambda s: float(s.replace(".", "").replace(",", ".")) if s.strip() else None
            if num(p[2]) is not None:
                linhas[int(num(p[0]))] = (num(p[2]), num(p[1]), num(p[3]))  # pré, IPCA real, implícita
    return linhas or None


def curva_juros():
    """ETTJ ANBIMA: último dia disponível e o anterior."""
    achados, d = [], dt.date.today()
    for _ in range(10):
        if d.weekday() < 5:
            try:
                c = anbima_dia(d)
            except Exception:
                c = None
            if c:
                achados.append((d, c))
                if len(achados) == 2:
                    break
        d -= dt.timedelta(days=1)
    return achados


def coletar():
    todos = [x for _, lst in G.values() for x in lst]
    tks = list(dict.fromkeys(tk for _, tk, _ in todos + HERO))
    with ThreadPoolExecutor(14) as ex:
        fy = {tk: ex.submit(vm.yahoo, tk) for tk in tks}
        fj, ff, fc = ex.submit(vm.juros_brasil), ex.submit(vm.focus), ex.submit(curva_juros)
        fi = ex.submit(mv.ipca_por_periodo)
        fn = ex.submit(nm.coletar)

        def r(f):
            try:
                return f.result()
            except Exception:
                return None

        dados = {tk: r(f) for tk, f in fy.items()}
        juros = r(fj) or {}
        if juros.get("IPCA", ("—",))[0] == "—" and r(fi):
            juros["IPCA"] = r(fi)
        foc, curva = r(ff), r(fc) or []
        news = nm.por_tema(r(fn) or [])

    it = lambda n, tk, un: {"nome": n, "tk": tk, "un": un, "d": dados.get(tk)}
    grupos = {k: (titulo, [it(*x) for x in lst]) for k, (titulo, lst) in G.items()}
    unicos = {i["tk"]: i for _, lst in grupos.values() for i in lst}.values()
    movers = sorted([i for i in unicos if i["d"] and i["un"] != "%"],
                    key=lambda i: abs(i["d"]["dia"]), reverse=True)[:8]
    focus_rows, fdata, ano = [], "", dt.date.today().year
    if foc:
        ano, linhas = foc
        focus_rows = [(k, a, b) for k, (a, b, _) in linhas.items()]
        fdata = next((d for _, _, d in linhas.values() if d), "")
        fdata = dt.date.fromisoformat(fdata).strftime("%d/%m") if fdata else ""
    return {"agora": dt.datetime.now(), "g": grupos, "hero": [it(*x) for x in HERO], "movers": movers,
            "juros": [(k, v, ref) for k, (v, ref) in juros.items()], "focus": (ano, focus_rows, fdata),
            "curva": curva, "news": news}


# ------------------------------------------------------------------ formatação
def tx(v):
    return "—" if v is None else vm.br(f"{v:.2f}") + "%"


def var(i, k):
    """Variação formatada: em % ou, para taxas (un '%'), em pontos-base."""
    d = i["d"]
    v = d[k] if d else None
    if v is None:
        return "—", ""
    if i["un"] == "%":
        bps = (d["valor"] - d["valor"] / (1 + v / 100)) * 100
        return (("+" if bps > 0 else "−" if bps < 0 else "") + f"{abs(bps):.0f} bps"), mv.tom(bps)
    return mv.pct(v), mv.tom(v)


def curva_linhas(c):
    if not c:
        return [], None, None
    (d0, hoje), anterior = c[0], (c[1] if len(c) > 1 else (None, {}))
    d1, ant = anterior
    out = []
    for du, nome in VERTICES:
        if du not in hoje:
            continue
        pre, real, impl = hoje[du]
        dif = (pre - ant[du][0]) * 100 if du in ant else None
        out.append((nome, du, pre, dif, real, impl))
    return out, d0, d1


def blocos_txt(vals, n=18):
    """Mini gráfico em caracteres (funciona no Outlook)."""
    if not vals or len(vals) < 2:
        return ""
    passo = max(1, len(vals) // n)
    v = vals[::passo][-n:]
    lo, hi = min(v), max(v)
    rng = (hi - lo) or 1
    return "".join("▁▂▃▄▅▆▇█"[min(7, int((x - lo) / rng * 7.999))] for x in v)


def radar_itens(c, n=5):
    """Radar: primeiro o que é risco E está na carteira, depois o restante do tema risco."""
    casa = next((l for t, l in c["news"] if t["id"] == "carteira"), [])
    risco = next((l for t, l in c["news"] if t["id"] == "risco"), [])
    out, vistos = [], set()
    for i in [x for x in casa if x["risco"]] + risco:
        if i["link"] not in vistos:
            vistos.add(i["link"])
            out.append(i)
    return out[:n]


# ================================================================== TELA (web)
def curva_svg(c):
    linhas, d0, d1 = curva_linhas(c)
    if not c:
        return ""
    hoje = c[0][1]
    ant = c[1][1] if len(c) > 1 else {}
    dus = sorted(hoje)
    w, h, pl, pr, pt, pb = 560, 170, 38, 10, 10, 24
    ys = [hoje[k][0] for k in dus] + [ant[k][0] for k in dus if k in ant]
    lo, hi = min(ys) - .05, max(ys) + .05
    X = lambda du: pl + (du - dus[0]) / (dus[-1] - dus[0]) * (w - pl - pr)
    Y = lambda y: pt + (hi - y) / (hi - lo) * (h - pt - pb)
    pol = lambda serie: " ".join(f"{X(k):.1f},{Y(serie[k][0]):.1f}" for k in dus if k in serie)
    grid = ""
    for i in range(4):
        y = lo + (hi - lo) * i / 3
        grid += (f'<line x1="{pl}" x2="{w - pr}" y1="{Y(y):.1f}" y2="{Y(y):.1f}" stroke="#1d2433"/>'
                 f'<text x="{pl - 6}" y="{Y(y) + 4:.1f}" text-anchor="end">{vm.br(f"{y:.2f}")}</text>')
    for du, nome in VERTICES:
        if dus[0] <= du <= dus[-1]:
            grid += f'<text x="{X(du):.1f}" y="{h - 6}" text-anchor="middle">{nome.replace(" anos", "a").replace(" ano", "a").replace(" meses", "m")}</text>'
    leg = (f'<span class="lg"><i style="background:var(--ac)"></i>{d0:%d/%m}</span>'
           + (f'<span class="lg"><i style="background:#5b6478"></i>{d1:%d/%m}</span>' if d1 else ""))
    return (f'<div class="curva"><svg viewBox="0 0 {w} {h}" class="cv">{grid}'
            + (f'<polyline points="{pol(ant)}" fill="none" stroke="#5b6478" stroke-width="1.5" stroke-dasharray="4 3"/>' if ant else "")
            + f'<polyline points="{pol(hoje)}" fill="none" stroke="var(--ac)" stroke-width="2.2"/></svg>{leg}</div>')


def tela(c):
    tabela_cols = ('<thead><tr><th>Ativo</th><th class="n">Último</th><th class="n">Dia</th><th class="n">Sem</th>'
                   '<th class="n">Mês</th><th class="n">Ano</th><th></th></tr></thead>')

    def tabela(k):
        titulo, lst = c["g"][k]
        rows = ""
        for i in lst:
            if not i["d"]:
                rows += f'<tr><td>{E(i["nome"])}</td><td colspan="6" class="mut">sem dados</td></tr>'
                continue
            cel = "".join(f'<td class="n {t}">{s}</td>' for s, t in (var(i, x) for x in ("dia", "sem", "mes", "ano")))
            rows += (f'<tr><td>{E(i["nome"])}</td><td class="n b">{mv.preco(i)}</td>{cel}'
                     f'<td class="sp">{mv.spark(i["d"]["spark"], 90, 22, area=False, stroke=1.4)}</td></tr>')
        return f'<h4>{E(titulo)}</h4><table>{tabela_cols}<tbody>{rows}</tbody></table>'

    vis = [i for i in (x for _, l in c["g"].values() for x in l) if i["d"]]
    vis = list({i["tk"]: i for i in vis}.values())
    tape = "".join(f'<span class="ti"><b>{E(i["nome"])}</b> {mv.preco(i)} <em class="{var(i, "dia")[1]}">{var(i, "dia")[0]}</em></span>'
                   for i in vis)
    hero = "".join(
        f'<div class="tile"><div class="tl">{E(i["nome"])}</div><div class="tv">{mv.preco(i)}</div>'
        f'<div class="tc {var(i, "dia")[1]}">{var(i, "dia")[0]}<span>hoje · 30 dias abaixo</span></div>'
        f'{mv.spark(i["d"]["spark"], 300, 60) if i["d"] else ""}</div>' for i in c["hero"])
    movers = "".join(f'<span class="mv {var(i, "dia")[1]}">{E(i["nome"])} <b>{var(i, "dia")[0]}</b></span>' for i in c["movers"])
    macro = "".join(f'<div class="mk"><span>{E(k)}</span><b>{E(v.split(" (")[0])}</b><small>ref. {E(ref)}</small></div>'
                    for k, v, ref in c["juros"])
    ano, frows, fdata = c["focus"]
    focus = "".join(f'<tr><td>{k}</td><td class="n">{mv.fnum(a)}</td><td class="n">{mv.fnum(b)}</td></tr>' for k, a, b in frows)
    cl, d0, d1 = curva_linhas(c["curva"])
    crow = "".join(
        f'<tr><td>{n}</td><td class="n b">{vm.br(f"{p:.2f}")}%</td>'
        f'<td class="n {mv.tom(df)}">{"—" if df is None else ("+" if df > 0 else "−" if df < 0 else "") + f"{abs(df):.0f} bps"}</td>'
        f'<td class="n">{tx(r)}</td><td class="n">{tx(im)}</td></tr>'
        for n, du, p, df, r, im in cl)
    curva = (f'<h4>Curva de juros · ANBIMA (ETTJ) · {d0:%d/%m}</h4>{curva_svg(c["curva"])}'
             f'<table><thead><tr><th>Prazo</th><th class="n">Pré (≈ DI)</th><th class="n">Var. dia</th>'
             f'<th class="n">IPCA+ real</th><th class="n">Inflação implícita</th></tr></thead><tbody>{crow}</tbody></table>') if cl else ""

    def selo(i):
        if not i.get("carteira"):
            return ""
        partes = []
        for h in i["carteira"][:2]:
            dica = E(", ".join(h["fundos"]))
            partes.append(f'<span class="selo" title="{dica}">NA CARTEIRA · {E(h["nome"])} · {len(h["fundos"])} fundo(s)'
                          f'{" · " + cw.mi(h["fin"]) if h["fin"] else ""}</span>')
        return "".join(partes)

    def cartao(t, lst):
        if not lst:
            return ""
        its = "".join(f'<a class="nw" href="{E(i["link"])}" target="_blank"><span class="src">{E(i["fonte"])}<small>{nm.ha_quanto(i["quando"])}</small></span>'
                      f'<span class="tt">{E(i["titulo"])}{selo(i)}</span></a>' for i in lst)
        cls = " alerta" if t.get("alerta") else " casa" if t["id"] == "carteira" else ""
        sub = f'<p class="tdesc">{E(t["desc"])}</p>' if t["id"] == "carteira" else ""
        return f'<div class="tema{cls}"><h4>{E(t["nome"])}</h4>{sub}{its}</div>'

    news_br = "".join(cartao(t, l) for t, l in c["news"] if t["lado"] == "br")
    news_fora = "".join(cartao(t, l) for t, l in c["news"] if t["lado"] == "fora")
    risco = radar_itens(c)
    radar = ('<div class="radar"><b>⚠ Radar de crédito</b>' + "".join(
        f'<a href="{E(i["link"])}" target="_blank">{E(i["titulo"])} <small>{E(i["fonte"])} · {nm.ha_quanto(i["quando"])}</small>{selo(i)}</a>'
        for i in risco) + '</div>') if risco else ""

    a = c["agora"]
    css = CSS_NOITE
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Varredura · {a:%d/%m}</title>{mv.FONTES}<style>{css}</style></head><body>
<header><div class="brand"><i>◆</i> VARREDURA</div><nav><a href="#br">Brasil</a><a href="#fora">Lá fora</a><a href="#cmd">Commodities & cripto</a><a href="#news">Notícias</a></nav>
<div class="when"><span class="live"></span>{mv.dia_extenso(a).capitalize()} · atualizado às {a:%H:%M}</div></header>
<div class="tape"><div class="track">{tape}{tape}</div></div>
<main>
<div class="hero">{hero}</div>
<div class="movers"><span>Maiores movimentos</span>{movers}</div>
{radar}
<div class="cols">
<section class="panel" id="br"><h2>Mercado brasileiro</h2><div class="macro">{macro}</div>{curva}
<h4>Boletim Focus · medianas · {fdata}</h4><table><thead><tr><th>Indicador</th><th class="n">{ano}</th><th class="n">{ano + 1}</th></tr></thead><tbody>{focus}</tbody></table>
{tabela("br_idx")}{tabela("rf")}{tabela("br_acoes")}</section>
<section class="panel" id="fora"><h2>Mercado lá fora</h2>{tabela("eua")}{tabela("fut")}{tabela("jeua")}{tabela("tech")}{tabela("eur")}</section>
</div>
<section class="panel" id="news" style="margin-top:18px"><h2>Notícias que importam para a carteira · Brasil</h2><div class="temas">{news_br}</div></section>
<section class="panel" style="margin-top:18px"><h2>Notícias que importam para a carteira · Lá fora</h2><div class="temas">{news_fora}</div></section>
<div class="cols3" id="cmd"><section class="panel"><h2>Energia e metais</h2>{tabela("com").split("</h4>", 1)[1]}</section>
<section class="panel"><h2>Agrícolas</h2>{tabela("agro").split("</h4>", 1)[1]}</section>
<section class="panel"><h2>Cripto</h2>{tabela("cripto").split("</h4>", 1)[1]}</section></div>
<footer>Fontes: Banco Central do Brasil · ANBIMA · Yahoo Finance · Valor · InfoMoney · CNBC · Google Notícias. Cotações podem ter atraso.</footer>
</main></body></html>"""


CSS_NOITE = """
:root{--bg:#07090e;--p:#0e121a;--p2:#121826;--ln:#1d2433;--tx:#e8ebf1;--mut:#7e889c;--up:#2ee59d;--down:#ff5c7a;--ac:#7cc4ff}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:radial-gradient(1200px 600px at 10% -10%,#13203a 0,transparent 60%),var(--bg);color:var(--tx);font:14px/1.5 Inter,system-ui,sans-serif}
.n,.tv,.ti,.mk b,.tc{font-family:"JetBrains Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums}
.up{color:var(--up)}.down{color:var(--down)}.mut{color:var(--mut)}
header{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:18px 32px}
.brand{font-weight:800;letter-spacing:.02em;font-size:18px}.brand i{color:var(--ac);font-style:normal}
nav a{color:var(--mut);text-decoration:none;margin:0 10px;font-weight:500;font-size:13px}nav a:hover{color:var(--ac)}
.when{color:var(--mut);font-size:13px}.live{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--up);margin-right:8px;box-shadow:0 0 10px var(--up);animation:pulse 2s infinite}
@keyframes pulse{50%{opacity:.35}}
.tape{overflow:hidden;border-block:1px solid var(--ln);background:#0a0d14;white-space:nowrap}
.track{display:inline-block;padding:9px 0;animation:roll 220s linear infinite}.tape:hover .track{animation-play-state:paused}
@keyframes roll{to{transform:translateX(-50%)}}
.ti{margin:0 22px;font-size:12.5px;color:#c7cdd9}.ti b{font-family:Inter;font-weight:600;color:var(--tx);margin-right:4px}.ti em{font-style:normal;margin-left:4px}
main{padding:22px 32px 40px;max-width:1560px;margin:auto}
.hero{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.tile{background:linear-gradient(180deg,var(--p2),var(--p));border:1px solid var(--ln);border-radius:14px;padding:16px 18px 0;overflow:hidden}
.tl{color:var(--mut);font-size:12px;text-transform:uppercase;letter-spacing:.08em}.tv{font-size:28px;font-weight:600;margin:4px 0 2px}
.tc{font-size:14px}.tc span{color:var(--mut);font-family:Inter;font-size:11px;margin-left:8px}
.tile .spark{display:block;width:calc(100% + 36px);margin:8px -18px 0;height:60px}
.spark.up{color:var(--up)}.spark.down{color:var(--down)}
.movers{margin:18px 0 6px;display:flex;gap:8px;flex-wrap:wrap;align-items:center}.movers>span:first-child{color:var(--mut);font-size:12px;text-transform:uppercase;letter-spacing:.08em;margin-right:6px}
.mv{border:1px solid var(--ln);background:var(--p);border-radius:999px;padding:5px 12px;font-size:13px;color:var(--tx)}.mv b{font-family:"JetBrains Mono";margin-left:4px}.mv.up b{color:var(--up)}.mv.down b{color:var(--down)}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:18px;align-items:start}
.cols3 .sp,.cols3 th:last-child{display:none}.cols3 td,.cols3 th{padding:6px 4px}.cols3{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;margin-top:18px;align-items:start}
.panel{background:var(--p);border:1px solid var(--ln);border-radius:14px;padding:18px 20px}
h2{margin:0 0 14px;font-size:15px;letter-spacing:.06em;text-transform:uppercase;display:flex;align-items:center;gap:10px}h2:before{content:"";width:4px;height:16px;border-radius:2px;background:var(--ac)}
h4{margin:22px 0 6px;font-size:12px;color:var(--mut);text-transform:uppercase;letter-spacing:.08em;font-weight:600}
.macro{display:grid;grid-template-columns:repeat(2,1fr);gap:10px}
.mk{background:var(--p2);border:1px solid var(--ln);border-radius:10px;padding:10px 12px;display:flex;flex-direction:column}.mk span{color:var(--mut);font-size:12px}.mk b{font-size:15px;margin:2px 0}.mk small{color:var(--mut);font-size:11px}
table{width:100%;border-collapse:collapse;font-size:13px}th{color:var(--mut);font-weight:500;font-size:11px;text-transform:uppercase;letter-spacing:.06em;text-align:left;padding:6px;border-bottom:1px solid var(--ln)}
td{padding:7px 6px;border-bottom:1px solid #151b27}tr:hover td{background:#121a29}.n{text-align:right;white-space:nowrap}.b{font-weight:600}
.sp{width:96px}.sp .spark{width:90px;height:22px;display:block}
.curva{background:var(--p2);border:1px solid var(--ln);border-radius:10px;padding:10px 12px 6px;margin-bottom:6px}.cv{width:100%;height:auto;display:block}
.cv text{fill:var(--mut);font:10px "JetBrains Mono",monospace}.lg{font-size:11px;color:var(--mut);margin-right:14px}.lg i{display:inline-block;width:14px;height:3px;border-radius:2px;margin-right:6px;vertical-align:middle}
.temas{display:grid;grid-template-columns:1fr 1fr;gap:6px 28px}.tema h4{margin:14px 0 4px;color:var(--ac)}.tema.alerta h4{color:var(--down)}
.tema.alerta{grid-column:1/-1;background:rgba(255,92,122,.06);border:1px solid rgba(255,92,122,.35);border-radius:10px;padding:2px 14px 6px}
.selo{display:inline-block;margin-left:8px;font:600 10px "JetBrains Mono",monospace;color:#ffd166;border:1px solid rgba(255,209,102,.45);border-radius:4px;padding:0 5px;vertical-align:1px}
.tema.casa{grid-column:1/-1;border:1px solid rgba(255,209,102,.35);background:rgba(255,209,102,.04);border-radius:10px;padding:2px 14px 6px}.tema.casa h4{color:#ffd166}.tdesc{margin:-2px 0 4px;color:var(--mut);font-size:12px}
.src small{display:block;color:var(--mut);text-transform:none;letter-spacing:0;font-size:10.5px}
.radar{margin:14px 0 0;border:1px solid rgba(255,92,122,.45);background:linear-gradient(90deg,rgba(255,92,122,.12),rgba(255,92,122,.03));border-radius:12px;padding:10px 16px;display:flex;flex-direction:column;gap:4px}
.radar b{color:var(--down);font-size:12px;letter-spacing:.08em;text-transform:uppercase}.radar a{color:var(--tx);text-decoration:none}.radar a:hover{color:var(--down)}.radar small{color:var(--mut);margin-left:8px}
.nw{display:flex;gap:12px;padding:10px 4px;border-bottom:1px solid var(--ln);color:var(--tx);text-decoration:none}.nw:hover .tt{color:var(--ac)}
.src{flex:0 0 135px;color:var(--ac);font-size:11px;text-transform:uppercase;letter-spacing:.05em;padding-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
footer{color:var(--mut);font-size:11px;text-align:center;margin-top:26px}
@media(max-width:1200px){.hero{grid-template-columns:repeat(2,1fr)}.cols,.temas,.cols3{grid-template-columns:1fr}nav{display:none}}
"""


# ================================================================== E-MAIL (Outlook)
BG, P, P2, LN, TX, MUT, UP, DOWN, AC = "#07090e", "#0e121a", "#121826", "#1d2433", "#e8ebf1", "#8a93a6", "#2ee59d", "#ff5c7a", "#7cc4ff"
FONT = "font-family:'Segoe UI',Arial,sans-serif;"
MONO = "font-family:Consolas,'Courier New',monospace;"


def cor(t):
    return UP if t == "up" else DOWN if t == "down" else TX


def email(c, link_tela=None):
    a = c["agora"]

    def secao(titulo):
        return (f'<tr><td style="padding:26px 0 8px;"><table cellpadding="0" cellspacing="0" border="0"><tr>'
                f'<td width="4" bgcolor="{AC}" style="background:{AC};">&nbsp;</td>'
                f'<td style="padding-left:10px;{FONT}font-size:15px;font-weight:700;letter-spacing:1px;color:{TX};text-transform:uppercase;">{titulo}</td>'
                f'</tr></table></td></tr>')

    def sub(titulo):
        return (f'<tr><td style="padding:14px 0 4px;{FONT}font-size:11px;font-weight:600;letter-spacing:1px;'
                f'color:{MUT};text-transform:uppercase;">{E(titulo)}</td></tr>')

    def th(t, al="right"):
        return f'<td align="{al}" style="{FONT}font-size:10px;color:{MUT};text-transform:uppercase;padding:6px 6px;border-bottom:1px solid {LN};">{t}</td>'

    def tabela(k, titulo=None):
        tt, lst = c["g"][k]
        rows = ""
        for i in lst:
            if not i["d"]:
                continue
            cels = ""
            for x in ("dia", "sem", "mes", "ano"):
                s, t = var(i, x)
                peso = "font-weight:700;" if x == "dia" else ""
                cels += f'<td align="right" style="{MONO}font-size:12px;{peso}color:{cor(t)};padding:6px;border-bottom:1px solid {LN};white-space:nowrap;">{s}</td>'
            rows += (f'<tr><td style="{FONT}font-size:13px;color:{TX};padding:6px;border-bottom:1px solid {LN};">{E(i["nome"])}</td>'
                     f'<td align="right" style="{MONO}font-size:12px;font-weight:700;color:{TX};padding:6px;border-bottom:1px solid {LN};white-space:nowrap;">{mv.preco(i)}</td>'
                     f'{cels}</tr>')
        return (sub(titulo or tt) + f'<tr><td><table width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{P}" style="background:{P};">'
                f'<tr>{th("Ativo", "left")}{th("Último")}{th("Dia")}{th("Sem")}{th("Mês")}{th("Ano")}</tr>{rows}</table></td></tr>')

    # cabeçalho + destaques
    hero = ""
    for i in c["hero"]:
        s, t = var(i, "dia")
        hero += (f'<td width="25%" valign="top" bgcolor="{P2}" style="background:{P2};border:1px solid {LN};padding:12px 14px;">'
                 f'<div style="{FONT}font-size:10px;color:{MUT};text-transform:uppercase;letter-spacing:1px;">{E(i["nome"])}</div>'
                 f'<div style="{MONO}font-size:19px;font-weight:700;color:{TX};padding:4px 0 2px;white-space:nowrap;">{mv.preco(i)}</div>'
                 f'<div style="{MONO}font-size:13px;font-weight:700;color:{cor(t)};">{s}</div>'
                 '</td>'
                 '<td width="8" style="font-size:0;">&nbsp;</td>')
    movers = " &nbsp;·&nbsp; ".join(
        f'<span style="color:{TX};">{E(i["nome"])}</span> <b style="{MONO}color:{cor(var(i, "dia")[1])};">{var(i, "dia")[0]}</b>'
        for i in c["movers"])
    macro = "".join(
        f'<td width="25%" valign="top" bgcolor="{P2}" style="background:{P2};border:1px solid {LN};padding:10px 12px;">'
        f'<div style="{FONT}font-size:11px;color:{MUT};">{E(k)}</div>'
        f'<div style="{MONO}font-size:14px;font-weight:700;color:{TX};padding-top:2px;">{E(v.split(" (")[0].split(" · ")[0])}</div>'
        f'<div style="{FONT}font-size:10px;color:{MUT};">{E(v.split(" · ")[1]) if " · " in v else "ref. " + E(ref)}</div></td>'
        '<td width="6" style="font-size:0;">&nbsp;</td>' for k, v, ref in c["juros"])
    cl, d0, d1 = curva_linhas(c["curva"])
    curva = ""
    if cl:
        rows = "".join(
            f'<tr><td style="{FONT}font-size:13px;color:{TX};padding:6px;border-bottom:1px solid {LN};">{n}</td>'
            f'<td align="right" style="{MONO}font-size:12px;font-weight:700;color:{TX};padding:6px;border-bottom:1px solid {LN};">{vm.br(f"{p:.2f}")}%</td>'
            f'<td align="right" style="{MONO}font-size:12px;color:{cor(mv.tom(df))};padding:6px;border-bottom:1px solid {LN};">{"—" if df is None else ("+" if df > 0 else "−" if df < 0 else "") + f"{abs(df):.0f} bps"}</td>'
            f'<td align="right" style="{MONO}font-size:12px;color:{TX};padding:6px;border-bottom:1px solid {LN};">{tx(r)}</td>'
            f'<td align="right" style="{MONO}font-size:12px;color:{TX};padding:6px;border-bottom:1px solid {LN};">{tx(im)}</td></tr>'
            for n, du, p, df, r, im in cl)
        curva = (sub(f"Curva de juros · ANBIMA · {d0:%d/%m}" + (f" (var. vs {d1:%d/%m})" if d1 else ""))
                 + f'<tr><td><table width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{P}" style="background:{P};">'
                 f'<tr>{th("Prazo", "left")}{th("Pré (≈ DI)")}{th("Var. dia")}{th("IPCA+ real")}{th("Infl. implícita")}</tr>{rows}</table></td></tr>')
    ano, frows, fdata = c["focus"]
    focus = (sub(f"Boletim Focus · medianas · {fdata}")
             + f'<tr><td><table width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{P}" style="background:{P};">'
             f'<tr>{th("Indicador", "left")}{th(str(ano))}{th(str(ano + 1))}</tr>'
             + "".join(f'<tr><td style="{FONT}font-size:13px;color:{TX};padding:6px;border-bottom:1px solid {LN};">{k}</td>'
                       f'<td align="right" style="{MONO}font-size:12px;color:{TX};padding:6px;border-bottom:1px solid {LN};">{mv.fnum(x)}</td>'
                       f'<td align="right" style="{MONO}font-size:12px;color:{TX};padding:6px;border-bottom:1px solid {LN};">{mv.fnum(y)}</td></tr>'
                       for k, x, y in frows) + '</table></td></tr>')

    def lista_news(lst, n=4):
        return "".join(
            f'<tr><td style="padding:7px 0;border-bottom:1px solid {LN};"><span style="{FONT}font-size:10px;font-weight:700;color:{AC};text-transform:uppercase;letter-spacing:.5px;">{E(i["fonte"])}</span>'
            f'<span style="{FONT}font-size:10px;color:{MUT};"> &nbsp;{nm.ha_quanto(i["quando"])}</span><br>'
            f'<a href="{E(i["link"])}" style="{FONT}font-size:13px;color:{TX};text-decoration:none;">{E(i["titulo"])}</a>{selo_mail(i)}</td></tr>'
            for i in lst[:n])

    def bloco_news(lado):
        out = ""
        for t, lst in c["news"]:
            if t["lado"] != lado or not lst or t["id"] == "risco":
                continue
            out += sub(t["nome"] + (" · emissores, FIDCs e ações dos nossos fundos" if t["id"] == "carteira" else "")) + f'<tr><td><table width="100%" cellpadding="0" cellspacing="0" border="0">{lista_news(lst, 8 if t["id"] == "carteira" else 4)}</table></td></tr>'
        return out

    def selo_mail(i):
        return "".join(f' <span style="{MONO}font-size:10px;color:#ffd166;">[NA CARTEIRA · {E(h["nome"])} · {len(h["fundos"])} fundo(s)'
                       f'{" · " + cw.mi(h["fin"]) if h["fin"] else ""}]</span>' for h in i.get("carteira", [])[:2])

    risco = radar_itens(c)
    radar = (f'<tr><td style="padding:12px 0 0;"><table width="100%" cellpadding="0" cellspacing="0" border="0"><tr>'
             f'<td bgcolor="#2a0f17" style="background:#2a0f17;border:1px solid {DOWN};padding:10px 14px;">'
             f'<div style="{FONT}font-size:11px;font-weight:700;color:{DOWN};letter-spacing:1px;text-transform:uppercase;padding-bottom:4px;">&#9888; Radar de crédito</div>'
             + "".join(f'<div style="padding:3px 0;"><a href="{E(i["link"])}" style="{FONT}font-size:13px;color:{TX};text-decoration:none;">{E(i["titulo"])}</a>'
                       f'<span style="{FONT}font-size:10px;color:{MUT};"> &nbsp;{E(i["fonte"])} · {nm.ha_quanto(i["quando"])}</span>{selo_mail(i)}</div>' for i in risco)
             + '</td></tr></table></td></tr>') if risco else ""

    botao = (f'<tr><td style="padding:12px 0 0;"><a href="{E(link_tela)}" style="{FONT}font-size:13px;font-weight:700;color:{BG};background:{AC};'
             f'text-decoration:none;padding:8px 16px;display:inline-block;">Abrir tela completa (com gráficos) &rarr;</a></td></tr>') if link_tela else ""
    corpo = f"""
<tr><td style="padding:4px 0 2px;"><table width="100%" cellpadding="0" cellspacing="0" border="0"><tr>
<td style="{FONT}font-size:18px;font-weight:800;color:{TX};letter-spacing:.5px;"><span style="color:{AC};">◆</span> VARREDURA</td>
<td align="right" style="{FONT}font-size:12px;color:{MUT};">{mv.dia_extenso(a).capitalize()} · {a:%H:%M}</td></tr></table></td></tr>
<tr><td style="padding:14px 0 0;"><table width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{hero}</tr></table></td></tr>
{botao}
<tr><td style="padding:14px 12px;{FONT}font-size:12px;color:{MUT};background:{P};border:1px solid {LN};" bgcolor="{P}">
<span style="font-size:10px;text-transform:uppercase;letter-spacing:1px;">Maiores movimentos &nbsp;</span>{movers}</td></tr>
{radar}
{secao("Mercado brasileiro")}
<tr><td><table width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{macro}</tr></table></td></tr>
{curva}{focus}{tabela("br_idx")}{tabela("rf")}{tabela("br_acoes")}
{secao("Mercado lá fora")}{tabela("eua")}{tabela("fut")}{tabela("jeua")}{tabela("tech")}{tabela("eur")}
{secao("Commodities e cripto")}{tabela("com")}{tabela("agro")}{tabela("cripto")}
{secao("Notícias que importam · Brasil")}{bloco_news("br")}
{secao("Notícias que importam · Lá fora")}{bloco_news("fora")}
<tr><td style="padding:22px 0 6px;{FONT}font-size:10px;color:{MUT};" align="center">Fontes: Banco Central · ANBIMA · Yahoo Finance · Valor · InfoMoney · CNBC · Google Notícias. Cotações podem ter atraso.</td></tr>"""

    return (f'<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="color-scheme" content="dark">'
            f'<title>Varredura</title></head><body style="margin:0;padding:0;background:{BG};" bgcolor="{BG}">'
            f'<table width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{BG}" style="background:{BG};"><tr><td align="center" style="padding:20px 10px;">'
            f'<table width="760" cellpadding="0" cellspacing="0" border="0" style="width:760px;max-width:760px;">{corpo}</table>'
            f'</td></tr></table></body></html>')


def assunto(c):
    a = c["agora"]
    parte = []
    for i in c["hero"][:3]:
        if i["d"]:
            parte.append(f'{i["nome"]} {var(i, "dia")[0]}')
    return f"Varredura de mercado — {a:%d/%m} · " + " · ".join(parte)


def salvar_rascunho(html_email, sub, para):
    import win32com.client
    ol = win32com.client.Dispatch("Outlook.Application")
    m = ol.CreateItem(0)
    m.To = para
    m.Subject = sub
    m.HTMLBody = html_email
    m.Save()  # fica em Rascunhos — não envia


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    os.makedirs(SAIDA, exist_ok=True)
    c = coletar()
    hoje = c["agora"].strftime("%Y-%m-%d")
    arq_tela = os.path.join(SAIDA, f"varredura_noite_{hoje}.html")
    arq_mail = os.path.join(SAIDA, f"email_{hoje}.html")
    with open(arq_tela, "w", encoding="utf-8") as f:
        f.write(tela(c))
    from urllib.parse import quote
    cam = quote(arq_tela.replace("\\", "/"), safe="/:")
    html_mail = email(c, ("file:" if cam.startswith("//") else "file:///") + cam)
    with open(arq_mail, "w", encoding="utf-8") as f:
        f.write(html_mail)
    print(arq_tela)
    print(arq_mail)
    if "--rascunho" in sys.argv:
        para = sys.argv[sys.argv.index("--para") + 1] if "--para" in sys.argv else PARA_PADRAO
        salvar_rascunho(html_mail, assunto(c), para)
        print("rascunho salvo para", para, "|", assunto(c))
    if "--nao-abrir" not in sys.argv:
        os.startfile(arq_tela)


if __name__ == "__main__":
    main()
