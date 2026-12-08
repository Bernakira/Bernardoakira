# -*- coding: utf-8 -*-
"""Gera 3 modelos visuais da varredura de mercado para escolher.

Usa a coleta do varredura_mercado.py (sem alterá-lo) e grava em modelos\\:
  modelo_1_noite.html   — escuro, estilo terminal moderno, faixa de cotações rolando
  modelo_2_jornal.html  — editorial, cara de jornal financeiro
  modelo_3_cards.html   — cards modernos com abas e gradiente (claro/escuro automático)
"""
import datetime as dt
import html
import itertools
import os
import sys
import webbrowser
from concurrent.futures import ThreadPoolExecutor

PASTA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PASTA)
import varredura_mercado as vm  # noqa: E402

SAIDA = os.path.join(PASTA, "modelos")
E = html.escape
DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]
HERO = [("Ibovespa", "^BVSP", "pts"), ("Dólar", "BRL=X", "R$"),
        ("S&P 500", "^GSPC", "pts"), ("Treasury 10a", "^TNX", "%")]


# ------------------------------------------------------------ coleta
def ipca_por_periodo():
    """IPCA pelo endpoint de período (o 'ultimos/N' do BCB às vezes volta vazio)."""
    import requests
    ini = (dt.date.today() - dt.timedelta(days=430)).strftime("%d/%m/%Y")
    rr = requests.get("https://api.bcb.gov.br/dados/serie/bcdata.sgs.433/dados",
                      params={"formato": "json", "dataInicial": ini}, headers=vm.UA, timeout=vm.TIMEOUT)
    rr.raise_for_status()
    ult = rr.json()[-12:]
    acum = 1.0
    for x in ult:
        acum *= 1 + float(x["valor"]) / 100
    return (vm.br(f"{float(ult[-1]['valor']):.2f}") + "% no mês · " + vm.br(f"{(acum - 1) * 100:.2f}") + "% em 12 meses",
            ult[-1]["data"][3:])


def coletar():
    todos = vm.BRASIL + [x for g in vm.EXTERIOR.values() for x in g]
    with ThreadPoolExecutor(12) as ex:
        fy = {tk: ex.submit(vm.yahoo, tk) for _, tk, _ in todos}
        fj = ex.submit(vm.juros_brasil)
        ff = ex.submit(vm.focus)
        fn = {g: [(n, ex.submit(vm.rss, u)) for n, u in fs] for g, fs in vm.NOTICIAS.items()}

        def r(f):
            try:
                return f.result()
            except Exception:
                return None

        dados = {tk: r(f) for tk, f in fy.items()}
        juros = r(fj) or {}
        if juros.get("IPCA", ("—",))[0] == "—":
            ipca = r(ex.submit(ipca_por_periodo))
            if ipca:
                juros["IPCA"] = ipca
        foc = r(ff)
        news = {g: [(n, r(f) or []) for n, f in lst] for g, lst in fn.items()}

    def item(nome, tk, un):
        return {"nome": nome, "tk": tk, "un": un, "d": dados.get(tk)}

    focus_rows, focus_data, ano = [], "", dt.date.today().year
    if foc:
        ano, linhas = foc
        focus_rows = [(k, a, b) for k, (a, b, _) in linhas.items()]
        focus_data = next((d for _, _, d in linhas.values() if d), "")
        if focus_data:
            focus_data = dt.date.fromisoformat(focus_data).strftime("%d/%m")

    todos_it = [item(*x) for x in todos]
    movers = sorted([i for i in todos_it if i["d"]], key=lambda i: abs(i["d"]["dia"]), reverse=True)[:6]
    return {
        "agora": dt.datetime.now(),
        "brasil": [item(*x) for x in vm.BRASIL],
        "exterior": {g: [item(*x) for x in lst] for g, lst in vm.EXTERIOR.items()},
        "hero": [item(*x) for x in HERO],
        "todos": todos_it,
        "juros": [(k, v, ref) for k, (v, ref) in juros.items()],
        "focus": (ano, focus_rows, focus_data),
        "movers": movers,
        "news": news,
    }


# ------------------------------------------------------------ helpers
def preco(it):
    return vm.br(vm.valor_fmt(it["d"]["valor"], it["un"])) if it["d"] else "—"


def pct(v):
    if v is None:
        return "—"
    return ("+" if v > 0 else "−" if v < 0 else "") + vm.br(f"{abs(v):.2f}") + "%"


def tom(v):
    return "" if v is None else "up" if v > 0 else "down" if v < 0 else ""


def fnum(v):
    return vm.br(f"{v:.2f}") if isinstance(v, (int, float)) else "—"


def dia_extenso(d):
    return f"{DIAS[d.weekday()]}, {d.day} de {MESES[d.month - 1]} de {d.year}"


_ids = itertools.count()


def spark(vals, w=120, h=36, area=True, stroke=1.8, cls=""):
    if not vals or len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    rng = (hi - lo) or 1
    pts = [(i * w / (len(vals) - 1), h - 3 - (v - lo) / rng * (h - 6)) for i, v in enumerate(vals)]
    linha = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    t = "up" if vals[-1] >= vals[0] else "down"
    gid = f"g{next(_ids)}"
    a = (f'<path d="M0,{h} L{linha.replace(" ", " L")} L{w},{h} Z" fill="url(#{gid})"/>' if area else "")
    return (f'<svg class="spark {t} {cls}" viewBox="0 0 {w} {h}" preserveAspectRatio="none">'
            f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="currentColor" stop-opacity=".30"/>'
            f'<stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>{a}'
            f'<polyline points="{linha}" fill="none" stroke="currentColor" stroke-width="{stroke}" '
            f'stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>')


def news_items(ctx, grupo):
    """[(titulo, link, quando, fonte_feed)] sem duplicados."""
    vistos, out = set(), []
    for fonte, itens in ctx["news"][grupo]:
        for t, l, q, _ in itens:
            chave = t.lower()[:60]
            if chave in vistos:
                continue
            vistos.add(chave)
            titulo, origem = t, fonte
            if " - " in t and fonte.startswith("Google"):
                titulo, origem = t.rsplit(" - ", 1)
            out.append((titulo, l, q, origem))
    return out


FONTES = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
          '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
          '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800'
          '&family=JetBrains+Mono:wght@400;600&family=Fraunces:opsz,wght@9..144,500;9..144,700;9..144,900'
          '&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&display=swap" rel="stylesheet">')


# ============================================================ MODELO 1 — NOITE
def modelo_noite(c):
    tape = "".join(
        f'<span class="ti"><b>{E(i["nome"])}</b> {preco(i)} <em class="{tom(i["d"]["dia"])}">{pct(i["d"]["dia"])}</em></span>'
        for i in c["todos"] if i["d"])

    hero = "".join(
        f'<div class="tile"><div class="tl">{E(i["nome"])}</div>'
        f'<div class="tv">{preco(i)}</div>'
        f'<div class="tc {tom(i["d"]["dia"] if i["d"] else None)}">{pct(i["d"]["dia"]) if i["d"] else "—"}'
        f'<span>hoje</span></div>{spark(i["d"]["spark"], 300, 60) if i["d"] else ""}</div>'
        for i in c["hero"])

    movers = "".join(f'<span class="mv {tom(i["d"]["dia"])}">{E(i["nome"])} <b>{pct(i["d"]["dia"])}</b></span>'
                     for i in c["movers"])

    def tabela(lst):
        rows = ""
        for i in lst:
            d = i["d"]
            if not d:
                rows += f'<tr><td>{E(i["nome"])}</td><td colspan="6" class="mut">sem dados</td></tr>'
                continue
            rows += (f'<tr><td>{E(i["nome"])}</td><td class="n b">{preco(i)}</td>'
                     + "".join(f'<td class="n {tom(d[k])}">{pct(d[k])}</td>' for k in ("dia", "sem", "mes", "ano"))
                     + f'<td class="sp">{spark(d["spark"], 90, 22, area=False, stroke=1.4)}</td></tr>')
        return ('<table><thead><tr><th>Ativo</th><th class="n">Último</th><th class="n">Dia</th><th class="n">Sem</th>'
                f'<th class="n">Mês</th><th class="n">Ano</th><th></th></tr></thead><tbody>{rows}</tbody></table>')

    macro = "".join(f'<div class="mk"><span>{E(k)}</span><b>{E(v)}</b><small>{E(ref)}</small></div>'
                    for k, v, ref in c["juros"])
    ano, frows, fdata = c["focus"]
    focus = "".join(f'<tr><td>{k}</td><td class="n">{fnum(a)}</td><td class="n">{fnum(b)}</td></tr>' for k, a, b in frows)
    fora = "".join(f'<h4>{E(g)}</h4>{tabela(l)}' for g, l in c["exterior"].items())

    def news(g):
        return "".join(f'<a class="nw" href="{E(l)}" target="_blank"><span class="src">{E(o)}</span>'
                       f'<span class="tt">{E(t)}</span></a>' for t, l, q, o in news_items(c, g)[:12])

    css = """
:root{--bg:#07090e;--p:#0e121a;--p2:#121826;--ln:#1d2433;--tx:#e8ebf1;--mut:#7e889c;--up:#2ee59d;--down:#ff5c7a;--ac:#7cc4ff}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(1200px 600px at 10% -10%,#13203a 0,transparent 60%),var(--bg);color:var(--tx);font:14px/1.5 Inter,system-ui,sans-serif}
.n,.tv,.ti,.mk b,.tc{font-family:"JetBrains Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums}
.up{color:var(--up)}.down{color:var(--down)}.mut{color:var(--mut)}
header{display:flex;align-items:center;justify-content:space-between;padding:18px 32px}
.brand{font-weight:800;letter-spacing:.02em;font-size:18px}.brand i{color:var(--ac);font-style:normal}
.when{color:var(--mut);font-size:13px}.live{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--up);margin-right:8px;box-shadow:0 0 10px var(--up);animation:pulse 2s infinite}
@keyframes pulse{50%{opacity:.35}}
.tape{overflow:hidden;border-block:1px solid var(--ln);background:#0a0d14;white-space:nowrap}
.track{display:inline-block;padding:9px 0;animation:roll 90s linear infinite}.tape:hover .track{animation-play-state:paused}
@keyframes roll{to{transform:translateX(-50%)}}
.ti{margin:0 22px;font-size:12.5px;color:#c7cdd9}.ti b{font-family:Inter;font-weight:600;color:var(--tx);margin-right:4px}.ti em{font-style:normal;margin-left:4px}
main{padding:22px 32px 48px;max-width:1500px;margin:auto}
.hero{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.tile{background:linear-gradient(180deg,var(--p2),var(--p));border:1px solid var(--ln);border-radius:14px;padding:16px 18px 0;overflow:hidden}
.tl{color:var(--mut);font-size:12px;text-transform:uppercase;letter-spacing:.08em}.tv{font-size:28px;font-weight:600;margin:4px 0 2px}
.tc{font-size:14px}.tc span{color:var(--mut);font-family:Inter;font-size:12px;margin-left:6px}
.tile .spark{display:block;width:calc(100% + 36px);margin:8px -18px 0;height:60px}
.movers{margin:18px 0 6px;display:flex;gap:8px;flex-wrap:wrap;align-items:center}.movers>span:first-child{color:var(--mut);font-size:12px;text-transform:uppercase;letter-spacing:.08em;margin-right:6px}
.mv{border:1px solid var(--ln);background:var(--p);border-radius:999px;padding:5px 12px;font-size:13px;color:var(--tx)}.mv b{font-family:"JetBrains Mono";margin-left:4px}.mv.up b{color:var(--up)}.mv.down b{color:var(--down)}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:18px}
.panel{background:var(--p);border:1px solid var(--ln);border-radius:14px;padding:18px 20px}
h2{margin:0 0 14px;font-size:15px;letter-spacing:.06em;text-transform:uppercase;display:flex;align-items:center;gap:10px}h2:before{content:"";width:4px;height:16px;border-radius:2px;background:var(--ac)}
h4{margin:18px 0 6px;font-size:12px;color:var(--mut);text-transform:uppercase;letter-spacing:.08em;font-weight:600}
.macro{display:grid;grid-template-columns:repeat(2,1fr);gap:10px}
.mk{background:var(--p2);border:1px solid var(--ln);border-radius:10px;padding:10px 12px;display:flex;flex-direction:column}.mk span{color:var(--mut);font-size:12px}.mk b{font-size:15px;margin:2px 0}.mk small{color:var(--mut);font-size:11px}
table{width:100%;border-collapse:collapse;font-size:13px}th{color:var(--mut);font-weight:500;font-size:11px;text-transform:uppercase;letter-spacing:.06em;text-align:left;padding:6px 6px;border-bottom:1px solid var(--ln)}
td{padding:7px 6px;border-bottom:1px solid #151b27}tr:hover td{background:#121a29}.n{text-align:right;white-space:nowrap}.b{font-weight:600}
.sp{width:96px}.sp .spark{width:90px;height:22px;display:block}
.news{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:18px}
.nw{display:flex;gap:12px;padding:10px 4px;border-bottom:1px solid var(--ln);color:var(--tx);text-decoration:none}.nw:hover .tt{color:var(--ac)}
.src{flex:0 0 135px;color:var(--ac);font-size:11px;text-transform:uppercase;letter-spacing:.05em;padding-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
@media(max-width:1100px){.hero{grid-template-columns:repeat(2,1fr)}.cols,.news{grid-template-columns:1fr}}
"""
    a = c["agora"]
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Varredura — Noite</title>{FONTES}<style>{css}</style></head><body>
<header><div class="brand"><i>◆</i> VARREDURA</div><div class="when"><span class="live"></span>{dia_extenso(a).capitalize()} · atualizado às {a:%H:%M}</div></header>
<div class="tape"><div class="track">{tape}{tape}</div></div>
<main>
<div class="hero">{hero}</div>
<div class="movers"><span>Maiores movimentos</span>{movers}</div>
<div class="cols">
<section class="panel"><h2>Mercado brasileiro</h2><div class="macro">{macro}</div>
<h4>Boletim Focus · medianas · {fdata}</h4><table><thead><tr><th>Indicador</th><th class="n">{ano}</th><th class="n">{ano + 1}</th></tr></thead><tbody>{focus}</tbody></table>
<h4>Bolsa e câmbio</h4>{tabela(c["brasil"])}</section>
<section class="panel"><h2>Mercado lá fora</h2>{fora}</section>
</div>
<div class="news"><section class="panel"><h2>Notícias · Brasil</h2>{news("Brasil")}</section>
<section class="panel"><h2>Notícias · Lá fora</h2>{news("Lá fora")}</section></div>
</main></body></html>"""


# ============================================================ MODELO 2 — JORNAL
def modelo_jornal(c):
    def lista(lst):
        out = ""
        for i in lst:
            d = i["d"]
            if not d:
                out += f'<div class="row"><span class="nm">{E(i["nome"])}</span><span class="lead"></span><span class="mut">s/ dados</span></div>'
                continue
            out += (f'<div class="row"><span class="nm">{E(i["nome"])}</span><span class="lead"></span>'
                    f'<span class="px">{preco(i)}</span><span class="ch {tom(d["dia"])}">{pct(d["dia"])}</span></div>'
                    f'<div class="sub">sem {pct(d["sem"])} · mês {pct(d["mes"])} · ano {pct(d["ano"])}</div>')
        return out

    macro = "".join(f'<div class="row"><span class="nm">{E(k)}</span><span class="lead"></span><span class="px">{E(v.split(" (")[0])}</span></div>'
                    for k, v, _ in c["juros"])
    ano, frows, fdata = c["focus"]
    focus = "".join(f'<tr><td>{k}</td><td>{fnum(a)}</td><td>{fnum(b)}</td></tr>' for k, a, b in frows)

    def manchetes(g, n):
        its = news_items(c, g)[:n]
        if not its:
            return ""
        t, l, q, o = its[0]
        out = (f'<a class="lead-story" href="{E(l)}" target="_blank"><span class="kicker">{E(o)}</span>'
               f'<span class="hl">{E(t)}</span></a>')
        out += "".join(f'<a class="story" href="{E(l)}" target="_blank"><span class="kicker">{E(o)}</span>{E(t)}</a>'
                       for t, l, q, o in its[1:])
        return out

    destaque = " <span class='dot'>·</span> ".join(
        f'{E(i["nome"])} <b class="{tom(i["d"]["dia"])}">{pct(i["d"]["dia"])}</b>' for i in c["movers"])
    hero = "".join(
        f'<div class="big"><span class="kicker">{E(i["nome"])}</span><span class="bv">{preco(i)}</span>'
        f'<span class="ch {tom(i["d"]["dia"] if i["d"] else None)}">{pct(i["d"]["dia"]) if i["d"] else "—"}</span>'
        f'{spark(i["d"]["spark"], 200, 34, area=False, stroke=1.3) if i["d"] else ""}</div>'
        for i in c["hero"])
    fora = "".join(f'<h3>{E(g)}</h3>{lista(l)}' for g, l in c["exterior"].items())

    css = """
:root{--paper:#f6f1e7;--ink:#17150f;--mut:#6f6757;--rule:#d8cfbd;--up:#16704a;--down:#b0322a;--ac:#8a1c1c}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.5 "Source Serif 4",Georgia,serif}
.wrap{max-width:1380px;margin:auto;padding:26px 36px 50px}
.top{display:flex;justify-content:space-between;font:600 11px Inter,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--mut);border-bottom:1px solid var(--ink);padding-bottom:8px}
.mast{text-align:center;padding:14px 0 10px;border-bottom:4px double var(--ink)}
.mast h1{font:900 76px/1 Fraunces,Georgia,serif;letter-spacing:-.02em;margin:0}.mast p{margin:6px 0 0;font-style:italic;color:var(--mut)}
.strip{padding:10px 0;border-bottom:1px solid var(--rule);font:500 13px Inter,sans-serif;text-align:center}.strip .lbl{font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--ac);margin-right:10px}.dot{color:var(--rule);margin:0 6px}
.up{color:var(--up)}.down{color:var(--down)}.mut{color:var(--mut)}
.bigs{display:grid;grid-template-columns:repeat(4,1fr);border-bottom:1px solid var(--ink)}
.big{padding:16px 18px;border-right:1px solid var(--rule);display:flex;flex-direction:column}.big:last-child{border-right:0}
.bv{font:700 34px/1.1 Fraunces,serif;font-variant-numeric:tabular-nums;margin:4px 0}.big .ch{font:600 14px Inter,sans-serif}
.big .spark{width:100%;height:34px;margin-top:8px;color:var(--ink)!important;opacity:.55}
.kicker{display:block;font:700 10.5px Inter,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--ac)}
.grid{display:grid;grid-template-columns:1fr 1.45fr 1fr;margin-top:8px}
.col{padding:14px 22px}.col+.col{border-left:1px solid var(--rule)}
h2{font:900 24px Fraunces,serif;margin:0 0 4px;border-bottom:2px solid var(--ink);padding-bottom:4px}
h3{font:700 11px Inter,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--mut);margin:18px 0 6px}
.row{display:flex;align-items:baseline;gap:8px;padding:5px 0 0}.nm{white-space:nowrap}.lead{flex:1;border-bottom:1px dotted var(--rule);transform:translateY(-4px)}
.px{font:600 14px Inter,sans-serif;font-variant-numeric:tabular-nums;white-space:nowrap}.ch{font:600 13px Inter,sans-serif;font-variant-numeric:tabular-nums;min-width:62px;text-align:right}
.sub{font:12px Inter,sans-serif;color:var(--mut);text-align:right;padding-bottom:4px;border-bottom:1px solid #ebe4d6}
table{width:100%;border-collapse:collapse;font:13px Inter,sans-serif}td,th{padding:5px 4px;border-bottom:1px solid #ebe4d6;text-align:right}td:first-child,th:first-child{text-align:left}th{color:var(--mut);font-weight:600}
a{color:inherit;text-decoration:none}
.lead-story{display:block;padding:6px 0 14px;border-bottom:1px solid var(--rule)}.hl{display:block;font:700 30px/1.15 Fraunces,serif;margin-top:6px}.lead-story:hover .hl,.story:hover{color:var(--ac)}
.story{display:block;padding:10px 0;border-bottom:1px solid #ebe4d6;font-size:16.5px;line-height:1.35}.story .kicker{margin-bottom:3px;font-size:9.5px}
footer{margin-top:26px;border-top:1px solid var(--ink);padding-top:8px;font:11px Inter,sans-serif;color:var(--mut);text-align:center;letter-spacing:.06em}
@media(max-width:1100px){.grid{grid-template-columns:1fr}.col+.col{border-left:0;border-top:1px solid var(--rule)}.bigs{grid-template-columns:repeat(2,1fr)}.mast h1{font-size:52px}}
"""
    a = c["agora"]
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Varredura — Jornal</title>{FONTES}<style>{css}</style></head><body><div class="wrap">
<div class="top"><span>{dia_extenso(a)}</span><span>Edição das {a:%H:%M}</span></div>
<div class="mast"><h1>A Varredura</h1><p>O mercado brasileiro e o mundo, num só lugar</p></div>
<div class="strip"><span class="lbl">Em destaque</span>{destaque}</div>
<div class="bigs">{hero}</div>
<div class="grid">
<div class="col"><h2>Brasil</h2><h3>Juros, câmbio e inflação</h3>{macro}
<h3>Focus · medianas ({fdata})</h3><table><tr><th>Indicador</th><th>{ano}</th><th>{ano + 1}</th></tr>{focus}</table>
<h3>Bolsa e câmbio</h3>{lista(c["brasil"])}</div>
<div class="col"><h2>Manchetes</h2><h3>Brasil</h3>{manchetes("Brasil", 9)}<h3>Lá fora</h3>{manchetes("Lá fora", 8)}</div>
<div class="col"><h2>Lá fora</h2>{fora}</div>
</div>
<footer>Fontes: Banco Central do Brasil · Yahoo Finance · Valor · InfoMoney · CNBC · Google Notícias</footer>
</div></body></html>"""


# ============================================================ MODELO 3 — CARDS
def modelo_cards(c):
    def card(i):
        d = i["d"]
        if not d:
            return f'<div class="card"><div class="cn">{E(i["nome"])}</div><div class="mut">sem dados</div></div>'
        return (f'<div class="card"><div class="ch"><div><div class="cn">{E(i["nome"])}</div><div class="tk">{E(i["tk"])}</div></div>'
                f'<span class="pill {tom(d["dia"])}">{pct(d["dia"])}</span></div>'
                f'<div class="cv">{preco(i)}</div>{spark(d["spark"], 260, 54)}'
                f'<div class="cf"><span>Sem <b class="{tom(d["sem"])}">{pct(d["sem"])}</b></span>'
                f'<span>Mês <b class="{tom(d["mes"])}">{pct(d["mes"])}</b></span>'
                f'<span>Ano <b class="{tom(d["ano"])}">{pct(d["ano"])}</b></span></div></div>')

    hero = "".join(
        f'<div class="glass"><div class="gl">{E(i["nome"])}</div><div class="gv">{preco(i)}</div>'
        f'<div class="gc">{pct(i["d"]["dia"]) if i["d"] else "—"}</div></div>' for i in c["hero"])
    movers = "".join(f'<span class="mvr"><i class="{tom(i["d"]["dia"])}"></i>{E(i["nome"])} <b class="{tom(i["d"]["dia"])}">{pct(i["d"]["dia"])}</b></span>'
                     for i in c["movers"])
    macro = "".join(f'<div class="kpi"><div class="kl">{E(k)}</div><div class="kv">{E(v.split(" (")[0])}</div><div class="kr">ref. {E(ref)}</div></div>'
                    for k, v, ref in c["juros"])
    ano, frows, fdata = c["focus"]
    focus = "".join(f'<tr><td>{k}</td><td>{fnum(a)}</td><td>{fnum(b)}</td></tr>' for k, a, b in frows)
    fora = "".join(f'<h3>{E(g)}</h3><div class="cards">{"".join(card(i) for i in l)}</div>' for g, l in c["exterior"].items())

    def news(g):
        return "".join(f'<a class="ni" href="{E(l)}" target="_blank"><span class="badge">{E(o)}</span>'
                       f'<span class="nt">{E(t)}</span><span class="arr">→</span></a>' for t, l, q, o in news_items(c, g)[:14])

    a = c["agora"]
    saud = "Bom dia" if a.hour < 12 else "Boa tarde" if a.hour < 18 else "Boa noite"
    css = """
:root{--bg:#f3f5fb;--card:#fff;--tx:#0f172a;--mut:#64748b;--ln:#e6e9f2;--up:#059669;--down:#e11d48;--upbg:#ecfdf5;--downbg:#fff1f2;--ac:#6366f1;--sh:0 1px 2px rgba(15,23,42,.04),0 8px 24px rgba(15,23,42,.06)}
@media(prefers-color-scheme:dark){:root{--bg:#0b0f1a;--card:#131a2a;--tx:#e8ecf5;--mut:#94a3b8;--ln:#222b3f;--up:#34d399;--down:#fb7185;--upbg:rgba(52,211,153,.12);--downbg:rgba(251,113,133,.12);--sh:none}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:14px/1.5 Inter,system-ui,sans-serif}
.up{color:var(--up)}.down{color:var(--down)}.mut{color:var(--mut)}
.hero{background:linear-gradient(125deg,#312e81 0%,#4f46e5 35%,#7c3aed 65%,#c026d3 100%);color:#fff;padding:30px 40px 70px;position:relative;overflow:hidden}
.hero:after{content:"";position:absolute;inset:auto -10% -60% 40%;height:300px;background:radial-gradient(closest-side,rgba(255,255,255,.18),transparent);pointer-events:none}
.hi{max-width:1400px;margin:auto}.hello{font-size:30px;font-weight:800;letter-spacing:-.02em}.date{opacity:.8;margin-top:2px}
.glasses{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-top:22px}
.glass{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.22);backdrop-filter:blur(10px);border-radius:16px;padding:14px 18px}
.gl{font-size:12px;opacity:.8;text-transform:uppercase;letter-spacing:.08em}.gv{font-size:26px;font-weight:700;font-variant-numeric:tabular-nums}.gc{font-weight:600;font-variant-numeric:tabular-nums;opacity:.95}
main{max-width:1400px;margin:-44px auto 0;padding:0 40px 50px;position:relative;z-index:1}
.bar{background:var(--card);border-radius:16px;box-shadow:var(--sh);border:1px solid var(--ln);padding:12px 16px;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.bar .t{font-weight:700;font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--mut);margin-right:6px}
.mvr{display:inline-flex;align-items:center;gap:6px;padding:5px 12px;border-radius:999px;background:var(--bg);font-weight:500;font-size:13px}.mvr b{font-variant-numeric:tabular-nums}.mvr i{width:7px;height:7px;border-radius:50%;background:currentColor}
.tabs{margin:22px 0 14px;display:inline-flex;background:var(--card);border:1px solid var(--ln);border-radius:12px;padding:4px;box-shadow:var(--sh)}
.tabs label{padding:8px 18px;border-radius:9px;cursor:pointer;font-weight:600;color:var(--mut);user-select:none}
input[name=tab]{display:none}
#t1:checked~.tabs label[for=t1],#t2:checked~.tabs label[for=t2],#t3:checked~.tabs label[for=t3]{background:var(--ac);color:#fff}
.pane{display:none}#t1:checked~.p1,#t2:checked~.p2,#t3:checked~.p3{display:block;animation:fade .25s}
@keyframes fade{from{opacity:0;transform:translateY(4px)}}
h3{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--mut);margin:22px 0 10px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.kpi,.card,.box{background:var(--card);border:1px solid var(--ln);border-radius:16px;box-shadow:var(--sh)}
.kpi{padding:14px 18px}.kl{color:var(--mut);font-size:12px}.kv{font-size:20px;font-weight:700;margin:2px 0}.kr{color:var(--mut);font-size:11px}
.split{display:grid;grid-template-columns:1fr 2fr;gap:14px;align-items:start}
.box{padding:16px 18px}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{padding:7px 4px;text-align:right;border-bottom:1px solid var(--ln)}td:first-child,th:first-child{text-align:left}th{color:var(--mut);font-weight:500;font-size:12px}tr:last-child td{border:0}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px}
.card{padding:14px 16px 12px;overflow:hidden;transition:transform .15s,box-shadow .15s}.card:hover{transform:translateY(-2px);box-shadow:0 12px 30px rgba(15,23,42,.10)}
.ch{display:flex;justify-content:space-between;align-items:flex-start}.cn{font-weight:600}.tk{color:var(--mut);font-size:11px}
.pill{font-weight:700;font-size:12px;padding:3px 9px;border-radius:999px;font-variant-numeric:tabular-nums}.pill.up{background:var(--upbg)}.pill.down{background:var(--downbg)}
.cv{font-size:22px;font-weight:700;margin:6px 0 2px;font-variant-numeric:tabular-nums}
.card .spark{display:block;width:calc(100% + 32px);height:54px;margin:0 -16px}
.cf{display:flex;justify-content:space-between;font-size:11.5px;color:var(--mut);border-top:1px solid var(--ln);padding-top:8px;margin-top:4px}.cf b{font-variant-numeric:tabular-nums}
.ncols{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.ni{display:flex;align-items:center;gap:12px;padding:11px 6px;border-bottom:1px solid var(--ln);color:var(--tx);text-decoration:none;border-radius:8px}.ni:hover{background:var(--bg)}.ni:hover .arr{opacity:1;transform:none}
.badge{flex:0 0 auto;font-size:10.5px;font-weight:700;padding:3px 8px;border-radius:6px;background:rgba(99,102,241,.12);color:var(--ac);max-width:120px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.nt{flex:1}.arr{opacity:0;transform:translateX(-4px);transition:.15s;color:var(--ac)}
@media(max-width:1000px){.glasses,.kpis{grid-template-columns:repeat(2,1fr)}.split,.ncols{grid-template-columns:1fr}}
"""
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Varredura — Cards</title>{FONTES}<style>{css}</style></head><body>
<div class="hero"><div class="hi"><div class="hello">{saud} 👋</div><div class="date">{dia_extenso(a).capitalize()} · atualizado às {a:%H:%M}</div>
<div class="glasses">{hero}</div></div></div>
<main>
<div class="bar"><span class="t">Maiores movimentos</span>{movers}</div>
<input type="radio" name="tab" id="t1" checked><input type="radio" name="tab" id="t2"><input type="radio" name="tab" id="t3">
<div class="tabs"><label for="t1">Mercado brasileiro</label><label for="t2">Mercado lá fora</label><label for="t3">📰 Notícias</label></div>
<div class="pane p1"><div class="kpis">{macro}</div>
<div class="split" style="margin-top:14px"><div class="box"><h3 style="margin-top:0">Boletim Focus · {fdata}</h3><table><tr><th>Mediana</th><th>{ano}</th><th>{ano + 1}</th></tr>{focus}</table></div>
<div><div class="cards">{"".join(card(i) for i in c["brasil"])}</div></div></div></div>
<div class="pane p2">{fora}</div>
<div class="pane p3"><div class="ncols"><div class="box"><h3 style="margin-top:0">Brasil</h3>{news("Brasil")}</div>
<div class="box"><h3 style="margin-top:0">Lá fora</h3>{news("Lá fora")}</div></div></div>
</main></body></html>"""


def main():
    os.makedirs(SAIDA, exist_ok=True)
    c = coletar()
    arqs = []
    for nome, fn in [("modelo_1_noite", modelo_noite), ("modelo_2_jornal", modelo_jornal), ("modelo_3_cards", modelo_cards)]:
        arq = os.path.join(SAIDA, nome + ".html")
        with open(arq, "w", encoding="utf-8") as f:
            f.write(fn(c))
        arqs.append(arq)
        print(arq)
    if "--nao-abrir" not in sys.argv:
        for arq in arqs:
            webbrowser.open("file:///" + arq.replace("\\", "/"))


if __name__ == "__main__":
    main()
