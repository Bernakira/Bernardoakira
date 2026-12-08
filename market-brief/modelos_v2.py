# -*- coding: utf-8 -*-
"""Modelos visuais v2 da varredura — linha mais tradicional (sem cara de IA).

Usa a coleta do varredura_noite.py (mesmos dados, notícias filtradas e cruzamento com a carteira)
e grava em modelos_v2\\:
  A_classico_escuro.html  — o Noite sem efeitos: fundo chapado, linhas finas, tabelas
  B_relatorio.html        — relatório diário de research, branco, para ler ou imprimir
  C_planilha.html         — cara de Excel: grade, cabeçalho cinza, abas embaixo
  D_newsletter.html       — texto primeiro: resumo escrito, carteira, depois as tabelas
"""
import os
import sys

PASTA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PASTA)
import varredura_mercado as vm  # noqa: E402
import modelos_visuais as mv  # noqa: E402
import noticias as nm  # noqa: E402
import carteira_watch as cw  # noqa: E402
import varredura_noite as vn  # noqa: E402

SAIDA = os.path.join(PASTA, "modelos_v2")
E = mv.E


# ------------------------------------------------------------------ peças comuns
def achar(c, tk):
    for _, lst in c["g"].values():
        for i in lst:
            if i["tk"] == tk:
                return i
    return None


def var_txt(i, k="dia"):
    return vn.var(i, k)


def tabela(c, k, spark=True, titulo=True, cls="t"):
    nome, lst = c["g"][k]
    linhas = ""
    for i in lst:
        if not i["d"]:
            continue
        cel = "".join(f'<td class="n {t}">{s}</td>' for s, t in (vn.var(i, x) for x in ("dia", "sem", "mes", "ano")))
        sp = f'<td class="sp">{mv.spark(i["d"]["spark"], 80, 18, area=False, stroke=1.2)}</td>' if spark else ""
        linhas += f'<tr><td class="nome">{E(i["nome"])}</td><td class="n v">{mv.preco(i)}</td>{cel}{sp}</tr>'
    cab = (f'<thead><tr><th class="nome">{E(nome) if titulo else "Ativo"}</th><th class="n">Último</th><th class="n">Dia</th>'
           f'<th class="n">Semana</th><th class="n">Mês</th><th class="n">Ano</th>{"<th></th>" if spark else ""}</tr></thead>')
    return f'<table class="{cls}">{cab}<tbody>{linhas}</tbody></table>'


def tabela_curva(c, cls="t"):
    linhas, d0, d1 = vn.curva_linhas(c["curva"])
    if not linhas:
        return ""
    rows = "".join(
        f'<tr><td class="nome">{n}</td><td class="n v">{vn.tx(p)}</td>'
        f'<td class="n {mv.tom(df)}">{"—" if df is None else ("+" if df > 0 else "−" if df < 0 else "") + f"{abs(df):.0f} bps"}</td>'
        f'<td class="n">{vn.tx(r)}</td><td class="n">{vn.tx(im)}</td></tr>' for n, du, p, df, r, im in linhas)
    return (f'<table class="{cls}"><thead><tr><th class="nome">Curva ANBIMA {d0:%d/%m}</th><th class="n">Pré</th>'
            f'<th class="n">Var.{f" vs {d1:%d/%m}" if d1 else ""}</th><th class="n">IPCA+</th><th class="n">Implícita</th></tr></thead><tbody>{rows}</tbody></table>')


def tabela_macro(c, cls="t"):
    rows = "".join(f'<tr><td class="nome">{E(k)}</td><td class="n v">{E(v.split(" (")[0])}</td><td class="n mut">{E(ref)}</td></tr>'
                   for k, v, ref in c["juros"])
    ano, frows, fdata = c["focus"]
    rows_f = "".join(f'<tr><td class="nome">{k}</td><td class="n">{mv.fnum(a)}</td><td class="n">{mv.fnum(b)}</td></tr>' for k, a, b in frows)
    return (f'<table class="{cls}"><thead><tr><th class="nome">Indicador</th><th class="n">Valor</th><th class="n">Ref.</th></tr></thead><tbody>{rows}</tbody></table>'
            f'<table class="{cls}"><thead><tr><th class="nome">Focus {fdata} (mediana)</th><th class="n">{ano}</th><th class="n">{ano + 1}</th></tr></thead><tbody>{rows_f}</tbody></table>')


def selo_txt(i):
    return "; ".join(f'{h["nome"]} · {len(h["fundos"])} fundo(s){" · " + cw.mi(h["fin"]) if cw.mi(h["fin"]) else ""}'
                     for h in i.get("carteira", [])[:2])


def lista_noticias(lst, selo_cls="selo", n=None):
    out = ""
    for i in lst[:n] if n else lst:
        s = selo_txt(i)
        out += (f'<li><a href="{E(i["link"])}" target="_blank">{E(i["titulo"])}</a>'
                f'<span class="fonte"> — {E(i["fonte"])}, {nm.ha_quanto(i["quando"])}</span>'
                + (f' <span class="{selo_cls}">na carteira: {E(s)}</span>' if s else "") + '</li>')
    return out


def noticias_por_tema(c, lado, n=5, h="h3"):
    out = ""
    for t, lst in c["news"]:
        if t["lado"] != lado or not lst or t["id"] in ("carteira", "risco"):
            continue
        out += f'<{h}>{E(t["nome"])}</{h}><ul class="news">{lista_noticias(lst, n=n)}</ul>'
    return out


def casa(c, sem_radar=True):
    lst = next((l for t, l in c["news"] if t["id"] == "carteira"), [])
    if sem_radar:
        no_radar = {i["link"] for i in vn.radar_itens(c)}
        lst = [i for i in lst if i["link"] not in no_radar]
    return lst


def resumo(c):
    """Parágrafos curtos, escritos a partir dos números do dia."""
    def mov(i, nome=None, un_pts=False):
        if not i or not i["d"]:
            return None
        s, t = vn.var(i, "dia")
        verbo = "sobe" if t == "up" else "cai" if t == "down" else "fica estável"
        return f'{nome or i["nome"]} {verbo} {s.lstrip("+−")}, a {mv.preco(i)}' + (" pontos" if i["un"] == "pts" else "")

    p = []
    ib, dol = achar(c, "^BVSP"), achar(c, "BRL=X")
    frase = [x for x in (mov(ib, "o Ibovespa"), mov(dol, "o dólar")) if x]
    if frase:
        p.append(("No Brasil, " + " e ".join(frase) + ".").replace(", a 1", ", aos 1", 1))
    linhas, d0, d1 = vn.curva_linhas(c["curva"])
    if linhas and d1:
        difs = [df for *_, df, _, _ in [(l[0], l[1], l[2], l[3], l[4], l[5]) for l in linhas] if df is not None]
        um = next((l for l in linhas if l[1] == 252), linhas[0])
        lon = linhas[-1]
        if difs:
            dirc = "subiram" if sum(difs) > 0 else "caíram"
            p.append(f'Na curva da ANBIMA de {d0:%d/%m}, as taxas pré {dirc} entre {min(abs(x) for x in difs):.0f} e '
                     f'{max(abs(x) for x in difs):.0f} bps em relação a {d1:%d/%m}. O vértice de 1 ano está em {vn.tx(um[2])} '
                     f'e o de {lon[0]} em {vn.tx(lon[2])}; a inflação implícita de {lon[0]} é {vn.tx(lon[5])}.')
    ano, frows, fdata = c["focus"]
    fx = {k: (a, b) for k, a, b in frows}
    if "IPCA" in fx and "Selic" in fx:
        p.append(f'O Focus de {fdata} traz IPCA de {mv.fnum(fx["IPCA"][0])}% em {ano} e Selic de '
                 f'{mv.fnum(fx["Selic"][1])}% no fim de {ano + 1}.')
    spx, ndq, t10 = achar(c, "^GSPC"), achar(c, "^IXIC"), achar(c, "^TNX")
    fora = [x for x in (mov(spx, "o S&P 500"), mov(ndq, "a Nasdaq")) if x]
    if fora:
        s = "Lá fora, " + " e ".join(fora)
        if t10 and t10["d"]:
            s += f'; o Treasury de 10 anos está em {mv.preco(t10)} ({vn.var(t10, "dia")[0]})'
        p.append(s + ".")
    br, ouro, btc = achar(c, "BZ=F"), achar(c, "GC=F"), achar(c, "BTC-USD")
    com = [x for x in (mov(br, "o Brent"), mov(ouro, "o ouro"), mov(btc, "o bitcoin")) if x]
    if com:
        p.append("Nas commodities e cripto, " + "; ".join(com) + ".")
    k = casa(c, sem_radar=False)
    if k:
        risco = [i for i in k if i["risco"]]
        nomes = list(dict.fromkeys(h["nome"] for i in risco for h in i["carteira"]))
        s = f'{len(k)} notícias citam nomes que os nossos fundos carregam'
        if nomes:
            s += f', {len(risco)} com sinal de risco de crédito: {", ".join(nomes)}'
        p.append(s + ".")
    return p


def cabecalho_data(c):
    return f'{mv.dia_extenso(c["agora"])}, {c["agora"]:%H:%M}'


# ================================================================== A — CLÁSSICO ESCURO
def modelo_a(c):
    css = """
body{margin:0;background:#141619;color:#d4d7db;font:13px/1.45 "Segoe UI",Arial,sans-serif}
.w{max-width:1400px;margin:0 auto;padding:18px 24px 40px}
.top{display:flex;justify-content:space-between;align-items:baseline;border-bottom:1px solid #2b2f34;padding-bottom:8px}
.top h1{font-size:17px;margin:0;font-weight:600;color:#eceef0}.top span{color:#8b9097}
.up{color:#58b368}.down{color:#e0605a}.mut{color:#8b9097}
.idx{display:grid;grid-template-columns:repeat(6,1fr);border-bottom:1px solid #2b2f34}
.idx div{padding:10px 12px;border-right:1px solid #2b2f34}.idx div:last-child{border-right:0}
.idx b{display:block;color:#8b9097;font-weight:400;font-size:12px}.idx big{font-size:18px;color:#eceef0;font-variant-numeric:tabular-nums}.idx small{margin-left:6px;font-variant-numeric:tabular-nums}
.radar{margin:14px 0;border-left:3px solid #e0605a;padding:4px 0 4px 12px}.radar h2{margin:0 0 4px;color:#e0605a}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:28px;margin-top:10px}
h2{font-size:13px;font-weight:600;color:#eceef0;margin:22px 0 6px;padding-bottom:4px;border-bottom:1px solid #2b2f34}
h3{font-size:12px;font-weight:600;color:#a9aeb5;margin:16px 0 4px}
table.t{width:100%;border-collapse:collapse;margin-bottom:10px}
.t th{font-weight:600;color:#8b9097;font-size:11.5px;text-align:left;padding:4px 6px;border-bottom:1px solid #2b2f34}
.t td{padding:4px 6px;border-bottom:1px solid #1f2226}.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.v{color:#eceef0}
.sp{width:84px}.spark{width:80px;height:18px;display:block}.spark.up{color:#58b368}.spark.down{color:#e0605a}
ul.news{margin:0 0 8px;padding-left:16px}ul.news li{margin:3px 0}a{color:#d4d7db;text-decoration:none}a:hover{text-decoration:underline}
.fonte{color:#8b9097;font-size:12px}.selo{color:#d9b25c;font-size:12px}
.foot{color:#6c7178;font-size:11px;border-top:1px solid #2b2f34;margin-top:24px;padding-top:6px}
"""
    idx = ""
    for tk in ("^BVSP", "BRL=X", "^GSPC", "^TNX", "BZ=F", "BTC-USD"):
        i = achar(c, tk)
        if i and i["d"]:
            s, t = vn.var(i, "dia")
            idx += f'<div><b>{E(i["nome"])}</b><big>{mv.preco(i)}</big><small class="{t}">{s}</small></div>'
    risco = vn.radar_itens(c)
    radar = (f'<div class="radar"><h2>Radar de crédito</h2><ul class="news">{lista_noticias(risco)}</ul></div>') if risco else ""
    k = casa(c)
    casa_html = f'<h2>Notícias sobre nomes da carteira</h2><ul class="news">{lista_noticias(k)}</ul>' if k else ""
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>Varredura de mercado</title><style>{css}</style></head><body><div class="w">
<div class="top"><h1>Varredura de mercado</h1><span>{cabecalho_data(c)}</span></div>
<div class="idx">{idx}</div>{radar}
<div class="cols"><div>
<h2>Brasil</h2>{tabela_macro(c)}{tabela_curva(c)}{tabela(c, "br_idx")}{tabela(c, "rf")}{tabela(c, "br_acoes")}
</div><div>
<h2>Exterior</h2>{tabela(c, "eua")}{tabela(c, "fut")}{tabela(c, "jeua")}{tabela(c, "tech")}{tabela(c, "eur")}
<h2>Commodities e cripto</h2>{tabela(c, "com")}{tabela(c, "agro")}{tabela(c, "cripto")}
</div></div>
<div class="cols"><div>{casa_html}<h2>Notícias · Brasil</h2>{noticias_por_tema(c, "br")}</div>
<div><h2>Notícias · Exterior</h2>{noticias_por_tema(c, "fora")}</div></div>
<div class="foot">Fontes: Banco Central, ANBIMA, Yahoo Finance, Google Notícias, Valor, InfoMoney, NeoFeed, Brazil Journal, CNBC. Cotações com atraso.</div>
</div></body></html>"""


# ================================================================== B — RELATÓRIO
def modelo_b(c):
    css = """
body{margin:0;background:#e9e9e9;color:#1a1a1a;font:13px/1.5 Arial,Helvetica,sans-serif}
.pg{width:980px;margin:24px auto;background:#fff;padding:40px 52px 50px;box-shadow:0 0 0 1px #d0d0d0}
.hd{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:3px solid #1f3a5f;padding-bottom:10px}
.hd h1{font:700 26px Georgia,"Times New Roman",serif;margin:0;color:#1f3a5f}.hd .meta{text-align:right;font-size:12px;color:#555}
.sub{font-size:11px;color:#555;border-bottom:1px solid #1f3a5f;padding:4px 0 6px;margin-bottom:18px;text-transform:uppercase;letter-spacing:.5px}
h2{font:700 16px Georgia,serif;color:#1f3a5f;margin:26px 0 8px;border-bottom:1px solid #c9c9c9;padding-bottom:3px}
h3{font-size:12px;font-weight:700;margin:14px 0 4px;color:#333}
.resumo p{margin:0 0 8px;font:14px/1.6 Georgia,serif}
.box{border:1px solid #b8b8b8;border-left:4px solid #9b1c1c;padding:8px 14px;margin:14px 0;background:#fbf7f7}.box h3{color:#9b1c1c;margin-top:4px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:26px}
table.t{width:100%;border-collapse:collapse;margin:4px 0 12px;font-size:12px}
.t th{background:#1f3a5f;color:#fff;font-weight:700;text-align:left;padding:4px 6px}.t th.n{text-align:right}
.t td{padding:3px 6px;border-bottom:1px solid #e2e2e2}.t tbody tr:nth-child(even) td{background:#f5f7fa}
.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.v{font-weight:700}.mut{color:#777}
.up{color:#1d6b35}.down{color:#b3261e}.sp{display:none}
ul.news{margin:0 0 6px;padding-left:16px}ul.news li{margin:3px 0}a{color:#1a1a1a;text-decoration:none}a:hover{color:#1f3a5f;text-decoration:underline}
.fonte{color:#666;font-size:11px}.selo{font-size:11px;font-weight:700;color:#8a5a00}
.disc{margin-top:30px;border-top:1px solid #c9c9c9;padding-top:6px;font-size:10px;color:#666}
@media print{body{background:#fff}.pg{box-shadow:none;margin:0;width:auto;padding:0}}
"""
    risco = vn.radar_itens(c)
    k = casa(c)
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>Relatório diário de mercado</title><style>{css}</style></head><body><div class="pg">
<div class="hd"><h1>Relatório diário de mercado</h1><div class="meta">{cabecalho_data(c).capitalize()}<br>Uso interno · Backoffice</div></div>
<div class="sub">Brasil · Exterior · Crédito privado · Notícias</div>
<h2>Resumo</h2><div class="resumo">{"".join(f"<p>{E(x)}</p>" for x in resumo(c))}</div>
{f'<div class="box"><h3>Radar de crédito</h3><ul class="news">{lista_noticias(risco)}</ul></div>' if risco else ""}
<h2>Brasil</h2><div class="two"><div>{tabela_macro(c)}</div><div>{tabela_curva(c)}</div></div>
<div class="two"><div>{tabela(c, "br_idx", spark=False)}</div><div>{tabela(c, "rf", spark=False)}</div></div>
{tabela(c, "br_acoes", spark=False)}
<h2>Exterior</h2><div class="two"><div>{tabela(c, "eua", spark=False)}{tabela(c, "fut", spark=False)}</div><div>{tabela(c, "jeua", spark=False)}{tabela(c, "eur", spark=False)}</div></div>
{tabela(c, "tech", spark=False)}
<h2>Commodities e cripto</h2><div class="two"><div>{tabela(c, "com", spark=False)}</div><div>{tabela(c, "agro", spark=False)}{tabela(c, "cripto", spark=False)}</div></div>
<h2>Notícias</h2>{f'<h3>Nomes da carteira</h3><ul class="news">{lista_noticias(k)}</ul>' if k else ""}
<div class="two"><div>{noticias_por_tema(c, "br", n=4)}</div><div>{noticias_por_tema(c, "fora", n=4)}</div></div>
<div class="disc">Relatório gerado automaticamente a partir de fontes públicas (Banco Central, ANBIMA, Yahoo Finance, Google Notícias e veículos citados). Cotações podem ter atraso. Uso interno.</div>
</div></body></html>"""


# ================================================================== C — PLANILHA
def modelo_c(c):
    css = """
body{margin:0;background:#fff;color:#000;font:12px/1.35 Calibri,"Segoe UI",Arial,sans-serif}
.bar{background:#217346;color:#fff;padding:6px 12px;font-size:13px;display:flex;justify-content:space-between}
.fx{border-bottom:1px solid #d4d4d4;padding:3px 12px;color:#444;background:#f3f3f3;font-family:Consolas,monospace;font-size:12px}
.sheet{padding:10px 12px 60px}
input[name=aba]{display:none}.pane{display:none}
#a1:checked~.sheet .p1,#a2:checked~.sheet .p2,#a3:checked~.sheet .p3,#a4:checked~.sheet .p4,#a5:checked~.sheet .p5{display:block}
.tabs{position:fixed;bottom:0;left:0;right:0;background:#f3f3f3;border-top:1px solid #c6c6c6;padding:0 12px;display:flex}
.tabs label{padding:5px 16px;border-right:1px solid #c6c6c6;cursor:pointer;color:#333}
#a1:checked~.tabs label[for=a1],#a2:checked~.tabs label[for=a2],#a3:checked~.tabs label[for=a3],#a4:checked~.tabs label[for=a4],#a5:checked~.tabs label[for=a5]{background:#fff;color:#217346;font-weight:700;border-bottom:2px solid #217346}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(520px,1fr));gap:14px;align-items:start}
table.t{border-collapse:collapse;width:100%}
.t th,.t td{border:1px solid #d4d4d4;padding:2px 6px}.t th{background:#f2f2f2;font-weight:700;text-align:left}.t th.n{text-align:right}
.t thead th.nome{background:#ddebf7}
.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.up{color:#007a33}.down{color:#c00000}.mut{color:#777}
.sp{width:84px}.spark{width:80px;height:16px;display:block}.spark.up{color:#007a33}.spark.down{color:#c00000}
ul.news{margin:0 0 6px;padding-left:18px}ul.news li{margin:2px 0}a{color:#0563c1}.fonte{color:#666}.selo{background:#fff2cc;border:1px solid #e6c34d;padding:0 4px}
h3{font-size:12px;margin:10px 0 3px;background:#ddebf7;padding:2px 6px;border:1px solid #d4d4d4}
.risco h3{background:#f8cbad}
"""
    risco = vn.radar_itens(c)
    k = casa(c)
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>Varredura.xlsx</title><style>{css}</style></head><body>
<div class="bar"><span>Varredura_mercado_{c["agora"]:%Y-%m-%d}.xlsx</span><span>{cabecalho_data(c)}</span></div>
<div class="fx">fx &nbsp; Fontes: BCB · ANBIMA · Yahoo Finance · notícias filtradas para crédito privado</div>
<input type="radio" name="aba" id="a1" checked><input type="radio" name="aba" id="a2"><input type="radio" name="aba" id="a3"><input type="radio" name="aba" id="a4"><input type="radio" name="aba" id="a5">
<div class="sheet">
<div class="pane p1"><div class="grid"><div>{tabela_macro(c)}{tabela_curva(c)}</div><div>{tabela(c, "br_idx")}{tabela(c, "rf")}</div><div>{tabela(c, "br_acoes")}</div></div></div>
<div class="pane p2"><div class="grid"><div>{tabela(c, "eua")}{tabela(c, "fut")}{tabela(c, "jeua")}</div><div>{tabela(c, "tech")}{tabela(c, "eur")}</div></div></div>
<div class="pane p3"><div class="grid"><div>{tabela(c, "com")}</div><div>{tabela(c, "agro")}{tabela(c, "cripto")}</div></div></div>
<div class="pane p4"><div class="risco">{f'<h3>Radar de crédito</h3><ul class="news">{lista_noticias(risco)}</ul>' if risco else ""}</div>
<h3>Nomes da carteira citados</h3><ul class="news">{lista_noticias(k)}</ul></div>
<div class="pane p5"><div class="grid"><div>{noticias_por_tema(c, "br")}</div><div>{noticias_por_tema(c, "fora")}</div></div></div>
</div>
<div class="tabs"><label for="a1">Brasil</label><label for="a2">Exterior</label><label for="a3">Commodities_Cripto</label><label for="a4">Carteira_Risco</label><label for="a5">Notícias</label></div>
</body></html>"""


# ================================================================== D — NEWSLETTER
def modelo_d(c):
    css = """
body{margin:0;background:#f7f6f2;color:#222;font:16px/1.65 Georgia,"Times New Roman",serif}
.col{max-width:720px;margin:0 auto;padding:36px 24px 60px}
.data{font:13px Arial,sans-serif;color:#777;border-bottom:1px solid #ccc;padding-bottom:8px}
h1{font-size:30px;font-weight:normal;margin:14px 0 18px}
h2{font:700 13px Arial,sans-serif;text-transform:uppercase;letter-spacing:1px;color:#555;margin:34px 0 8px;border-top:1px solid #ccc;padding-top:12px}
h3{font:700 14px Arial,sans-serif;margin:16px 0 4px}
p{margin:0 0 12px}.alerta{color:#9b1c1c}
ul.news{padding-left:18px;margin:0 0 6px}ul.news li{margin:6px 0;font-size:15px}a{color:#222;text-decoration:underline;text-decoration-color:#bbb}a:hover{text-decoration-color:#222}
.fonte{font:12px Arial,sans-serif;color:#777}.selo{font:12px Arial,sans-serif;color:#8a5a00}
table.t{width:100%;border-collapse:collapse;font:13px Arial,sans-serif;margin:6px 0 16px}
.t th{text-align:left;font-weight:700;color:#555;border-bottom:1px solid #999;padding:3px 4px}.t th.n{text-align:right}
.t td{padding:3px 4px;border-bottom:1px solid #e3e1da}.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.v{font-weight:700}
.up{color:#1d6b35}.down{color:#b3261e}.mut{color:#888}.sp{display:none}
.fim{font:12px Arial,sans-serif;color:#888;margin-top:30px}
"""
    hora = c["agora"].hour
    saud = "Bom dia" if hora < 12 else "Boa tarde" if hora < 18 else "Boa noite"
    risco = vn.radar_itens(c)
    k = casa(c)
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>Varredura</title><style>{css}</style></head><body><div class="col">
<div class="data">{cabecalho_data(c).capitalize()}</div>
<h1>{saud}.</h1>
{"".join(f"<p>{E(x)}</p>" for x in resumo(c))}
{f'<h2 class="alerta">Atenção: crédito</h2><ul class="news">{lista_noticias(risco)}</ul>' if risco else ""}
{f'<h2>O que saiu sobre nomes da carteira</h2><ul class="news">{lista_noticias(k)}</ul>' if k else ""}
<h2>Notícias do nosso mundo</h2>{noticias_por_tema(c, "br", n=3)}
<h2>Lá fora</h2>{noticias_por_tema(c, "fora", n=3)}
<h2>Os números</h2>{tabela_macro(c)}{tabela_curva(c)}{tabela(c, "br_idx", spark=False)}{tabela(c, "rf", spark=False)}
{tabela(c, "eua", spark=False)}{tabela(c, "jeua", spark=False)}{tabela(c, "com", spark=False)}{tabela(c, "cripto", spark=False)}
<h3>Ações</h3>{tabela(c, "br_acoes", spark=False)}{tabela(c, "tech", spark=False)}
<div class="fim">Dados: Banco Central, ANBIMA, Yahoo Finance. Notícias: Google Notícias e veículos citados. Cotações com atraso.</div>
</div></body></html>"""


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    os.makedirs(SAIDA, exist_ok=True)
    c = vn.coletar()
    arqs = []
    for nome, fn in [("A_classico_escuro", modelo_a), ("B_relatorio", modelo_b), ("C_planilha", modelo_c), ("D_newsletter", modelo_d)]:
        arq = os.path.join(SAIDA, nome + ".html")
        with open(arq, "w", encoding="utf-8") as f:
            f.write(fn(c))
        arqs.append(arq)
        print(arq)
    if "--nao-abrir" not in sys.argv:
        for a in arqs:
            os.startfile(a)


if __name__ == "__main__":
    main()
