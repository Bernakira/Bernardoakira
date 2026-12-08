# -*- coding: utf-8 -*-
"""Market Brief — e-mail diário de mercado para uma gestora de crédito privado (FICTÍCIA).

Junta cotações, juros, curva, notícias filtradas pelos nomes da carteira e documentos oficiais (CVM/B3)
num e-mail HTML com gráficos. A carteira usada para filtrar as notícias é fictícia (carteira_watch.py).

Opções de layout:
  A  Grafite e verde-água — faixa escura com logo, corpo claro em cartões
  B  Editorial            — sem cartões, notícias antes das tabelas
  C  Noite                — tudo escuro, números em destaque (padrão)
  D  Compacto             — 600 px, só o essencial

Uso: python market_brief.py [--opcoes A,B,C,D] [--pdf] [--rascunho --para email] [--nao-abrir]
Saída: saida\\market_brief_<opção>_AAAA-MM-DD.html. --rascunho salva no Outlook (NÃO envia).
"""
import os
import shutil
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402

PASTA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PASTA)
sys.dont_write_bytecode = True  # pasta limpa: sem __pycache__
import varredura_mercado as vm  # noqa: E402
import modelos_visuais as mv  # noqa: E402
import noticias as nm  # noqa: E402
import carteira_watch as cw  # noqa: E402
import varredura_noite as vn  # noqa: E402
import modelos_v2 as m2  # noqa: E402

SAIDA = os.path.join(PASTA, "saida")      # só as prévias do dia
ANTIGOS = os.path.join(PASTA, "old")      # versões e prévias anteriores


def arquivar_saida():
    """Pasta limpa: move para old\\saida tudo em saida\\ que não seja de hoje."""
    hoje = dt_hoje()
    if not os.path.isdir(SAIDA):
        return
    destino = os.path.join(ANTIGOS, "saida")
    for nome in os.listdir(SAIDA):
        if hoje not in nome:
            os.makedirs(destino, exist_ok=True)
            alvo = os.path.join(destino, nome)
            if os.path.exists(alvo):
                shutil.rmtree(alvo, ignore_errors=True) if os.path.isdir(alvo) else os.remove(alvo)
            shutil.move(os.path.join(SAIDA, nome), alvo)


def dt_hoje():
    import datetime as _dt
    return f"{_dt.date.today():%Y-%m-%d}"
MARCA = os.path.join(PASTA, "assets")
PARA_PADRAO = "voce@exemplo.com"
E = mv.E
F = "font-family:'Open Sans',Arial,Helvetica,sans-serif;"
plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "axes.unicode_minus": False})

GRAFITE, GRAF2, ACO, CINZA, NEVOA, OURO, OURO3 = "#1C2430", "#2F343C", "#60646B", "#E4E6EA", "#F4F5F7", "#5FA89A", "#BFDDD6"

CLARO = dict(page=NEVOA, card="#FBFBFC", borda=CINZA, ink=GRAFITE, ink2=ACO, grid=CINZA, ouro=OURO, num=GRAFITE,
             up="#2E7D4F", dn="#B8322A", upf="#2E7D4F", dnf="#B8322A", crit="#B8322A", wash="#FBEFED", wash_b="#EBC9C4",
             badge="#E2F0EC", badge_ink=GRAFITE, chart_bg="#FBFBFC", linha=GRAFITE, prev="#B9BCC2", dark=False)
ESCURO = dict(page=GRAFITE, card=GRAF2, borda="#40454D", ink=CINZA, ink2="#9A9EA6", grid="#40454D", ouro=OURO, num=OURO,
              up="#6FCF97", dn="#FF8A7A", upf="#6FCF97", dnf="#FF8A7A", crit="#FF8A7A", wash="#3A2E31", wash_b="#6B3F3F",
              badge="#2C3B38", badge_ink=OURO3, chart_bg=GRAF2, linha=OURO, prev="#6B7079", dark=True)

OPCOES = {
    "A": dict(nome="Grafite e destaque", t=CLARO, W=680, topo="banda", cartoes=True, ordem="dados", tabelas="todas"),
    "B": dict(nome="Editorial", t=CLARO, W=680, topo="logo", cartoes=False, ordem="noticias", tabelas="todas"),
    "C": dict(nome="Noite", t=ESCURO, W=1040, topo="banda", cartoes=True, ordem="dados", tabelas="todas", lado=True),
    "C1": dict(nome="Noite vertical", t=ESCURO, W=680, topo="banda", cartoes=True, ordem="dados", tabelas="todas"),
    "D": dict(nome="Compacto", t=CLARO, W=600, topo="banda", cartoes=True, ordem="noticias", tabelas="essenciais"),
}


# ------------------------------------------------------------------ foco do Market Brief 
# Só o que tem relação com as carteiras + alguns de referência (Bitcoin, big techs). Sem Europa/Ásia, agrícolas, futuros etc.
# Ações da carteira: nome (como em carteira_watch) -> (rótulo, ticker Yahoo). Entra só o que estiver na última carteira aprovada.
ACOES_CARTEIRA = {  # ações da carteira FICTÍCIA (ver carteira_watch.ACOES)
    "Vale": ("Vale ON", "VALE3.SA"), "Itaú": ("Itaú PN", "ITUB4.SA"), "WEG": ("WEG ON", "WEGE3.SA"),
    "Ambev": ("Ambev ON", "ABEV3.SA"), "Embraer": ("Embraer ON", "EMBJ3.SA"), "Petrobras": ("Petrobras PN", "PETR4.SA"),
}

TEMA_BIGTECH = {"id": "bigtech", "nome": "Big techs e IA", "lado": "fora",
                "q": ['(Nvidia OR Microsoft OR Apple OR Alphabet OR Google OR Meta OR Amazon OR Oracle) (earnings OR guidance OR "AI spending" OR capex OR antitrust OR debt)'],
                "kw": [r"\bnvidia\b", r"\bmicrosoft\b", r"\bapple\b", r"\balphabet\b|\bgoogle\b", r"\bmeta\b", r"\bamazon\b", r"\boracle\b",
                       r"\bai\b|artificial intelligence", r"data cent(er|re)s?", r"\bcapex\b", r"\bchips?\b|semiconductor"]}


def aplicar_foco():
    """Troca, só nesta execução, a lista de ativos e de temas pelos do Market Brief (os scripts antigos ficam como estão)."""
    G = vn.G
    pega = lambda k, *nomes: [x for x in G[k][1] if x[0] in nomes]  # noqa: E731
    try:
        held = {h["nome"] for h in cw.carregar() if h["tipo"] == "Ação/BDR"}
    except Exception:  # noqa: BLE001
        held = set()
    acoes = [(r, tk, "R$") for n, (r, tk) in ACOES_CARTEIRA.items() if n in held] or G["br_acoes"][1]
    vn.G = {
        "br_idx": ("Brasil", pega("br_idx", "Ibovespa", "Dólar (USD/BRL)", "FIIs (XFIX11)")),
        "rf": G["rf"],
        "acoes_cart": ("Ações da carteira", acoes),
        "eua": ("EUA", pega("eua", "S&P 500", "Nasdaq", "DXY (dólar global)")),
        "jeua": G["jeua"],
        "tech": ("Big techs", pega("tech", "Apple", "Microsoft", "Nvidia", "Amazon", "Alphabet", "Meta") + [("Oracle", "ORCL", "US$")]),
        "com": ("Commodities e Bitcoin", pega("com", "Petróleo Brent", "Ouro", "Minério de ferro") + pega("cripto", "Bitcoin")),
    }
    nm.TEMAS[:] = [t for t in nm.TEMAS if t["id"] not in ("em", "china")] + [TEMA_BIGTECH]


# ------------------------------------------------------------------ imagens
class Imagens:
    def __init__(self, pasta):
        self.pasta, self.lista = pasta, []
        os.makedirs(pasta, exist_ok=True)

    def add(self, nome, arq):
        dest = os.path.join(self.pasta, nome + ".png")
        if os.path.abspath(arq) != os.path.abspath(dest):
            shutil.copyfile(arq, dest)
        self.lista.append((nome, dest))
        return nome

    def salvar(self, fig, nome, bg):
        arq = os.path.join(self.pasta, nome + ".png")
        fig.savefig(arq, dpi=200, facecolor=bg)
        plt.close(fig)
        return self.add(nome, arq)


def img_spark(im, t, nome, vals, wpx, hpx, bg=None):
    bg = bg or t["card"]
    fig = plt.figure(figsize=(wpx / 100, hpx / 100))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor(bg)
    x = list(range(len(vals)))
    ax.plot(x, vals, color=t["prev"] if not t["dark"] else "#8C9098", lw=1.5, solid_capstyle="round", solid_joinstyle="round")
    ax.plot([x[-1]], [vals[-1]], "o", ms=5.5, color=t["ouro"], mec=bg, mew=1.5)
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.12 or 1
    ax.set_ylim(lo - pad, hi + pad)
    ax.set_xlim(-0.5, len(vals) - 0.3)
    ax.axis("off")
    return im.salvar(fig, nome, bg)


def img_movers(im, t, c, larg, n=12):
    todos = {i["tk"]: i for _, l in c["g"].values() for i in l if i["d"] and i["un"] != "%" and i["tk"] != "^VIX"}
    lst = sorted(todos.values(), key=lambda i: abs(i["d"]["dia"]), reverse=True)[:n]
    lst.sort(key=lambda i: i["d"]["dia"])
    if not lst:
        return None, 0
    h = len(lst) * 24 + 16
    fig = plt.figure(figsize=(larg / 100, h / 100))
    esq = 0.27 if larg >= 560 else 0.34
    ax = fig.add_axes([esq, 0.02, 0.87 - esq, 0.96])
    ax.set_facecolor(t["card"])
    vals = [i["d"]["dia"] for i in lst]
    ax.barh(range(len(lst)), vals, height=0.55, color=[t["upf"] if v >= 0 else t["dnf"] for v in vals])
    m = max(abs(v) for v in vals)
    ax.set_xlim(-m * 1.25 if min(vals) < 0 else 0, m * 1.25 if max(vals) > 0 else m * 0.05)
    ax.axvline(0, color=t["ink2"], lw=0.8)
    ax.set_yticks(range(len(lst)))
    ax.set_yticklabels([i["nome"] for i in lst], color=t["ink"], fontsize=9)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.set_xticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    for k, v in enumerate(vals):
        ax.text(v + (m * 0.03 if v >= 0 else -m * 0.03), k, vn.var(lst[k], "dia")[0], va="center",
                ha="left" if v >= 0 else "right", color=t["ink2"], fontsize=8.5)
    return im.salvar(fig, "movimentos", t["card"]), h


def img_curva(im, t, c, larg):
    if not c["curva"]:
        return None
    hoje = c["curva"][0][1]
    ant = c["curva"][1][1] if len(c["curva"]) > 1 else {}
    dus = sorted(hoje)
    fig = plt.figure(figsize=(larg / 100, 2.2))
    ax = fig.add_axes([0.1, 0.14, 0.8, 0.82])
    ax.set_facecolor(t["card"])
    if ant:
        ax.plot([k / 252 for k in dus if k in ant], [ant[k][0] for k in dus if k in ant], color=t["prev"], lw=1.5)
    cor = t["ouro"] if t["dark"] else GRAFITE
    ax.plot([k / 252 for k in dus], [hoje[k][0] for k in dus], color=cor, lw=1.8)
    k = dus[-1]
    ax.plot([k / 252], [hoje[k][0]], "o", ms=5.5, color=t["ouro"], mec=t["card"], mew=1.5)
    ax.text(k / 252 + 0.25, hoje[k][0], vm.br(f"{hoje[k][0]:.2f}") + "%", va="center", color=t["ink2"], fontsize=8.5)
    ax.grid(axis="y", color=t["grid"], lw=0.7)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(t["ink2"])
    ax.tick_params(colors=t["ink2"], length=0, labelsize=8.5)
    tk = [0.5, 1, 2, 3, 5, 10] if dus[-1] / 252 >= 10 else [0.5, 1, 2, 3, 5]
    ax.set_xticks(tk)
    ax.set_xticklabels(["6m", "1a", "2a", "3a", "5a", "10a"][:len(tk)])
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: vm.br(f"{v:.2f}") + "%"))
    ax.set_xlim(dus[0] / 252 - 0.1, dus[-1] / 252 + 1.2)
    return im.salvar(fig, "curva", t["card"])


# ------------------------------------------------------------------ HTML
class Email:
    def __init__(self, c, op, im, usar_cid):
        self.c, self.op, self.t, self.im = c, op, op["t"], im
        self.W = op["W"]
        self.src = (lambda n: f"cid:{n}") if usar_cid else (lambda n: f"{os.path.basename(im.pasta)}/{n}.png")

    # peças --------------------------------------------------------
    def seta(self, i, k="dia"):
        s, tom = vn.var(i, k)
        if s == "—":
            return f'<span style="color:{self.t["ink2"]};">—</span>'
        cor = self.t["up"] if tom == "up" else self.t["dn"] if tom == "down" else self.t["ink2"]
        ic = "▲ " if tom == "up" else "▼ " if tom == "down" else ""
        return f'<span style="color:{cor};font-weight:700;white-space:nowrap;">{ic}{E(s.lstrip("+−"))}</span>'

    def bloco(self, conteudo, pad="18px 20px", bg=None, borda=None):
        t = self.t
        if not self.op["cartoes"]:
            return f'<div style="padding:4px 0 8px;">{conteudo}</div>'
        bg, borda = bg or t["card"], borda or t["borda"]
        return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border-collapse:separate;">'
                f'<tr><td bgcolor="{bg}" style="background:{bg};border:1px solid {borda};border-radius:8px;padding:{pad};">{conteudo}</td></tr></table>')

    def tag(self, texto):
        """Tag de seção do manual: bold, caixa-alta espaçada, marcador destaque."""
        t = self.t
        return (f'<tr><td style="padding:28px 0 10px;"><div style="{F}font-size:12px;font-weight:700;letter-spacing:1.6px;color:{t["ink"]};'
                f'text-transform:uppercase;padding-bottom:8px;border-bottom:1px solid {t["ouro"]};">'
                f'<span style="color:{t["ouro"]};font-size:15px;">›</span>&nbsp; {E(texto)}</div></td></tr>')

    def titulo(self, texto, sub=""):
        t = self.t
        return (f'<div style="{F}font-size:15px;font-weight:800;color:{t["ink"]};margin:0 0 10px;">{E(texto)}'
                + (f'<span style="font-weight:400;color:{t["ink2"]};font-size:12.5px;">&nbsp;&nbsp;{E(sub)}</span>' if sub else "") + '</div>')

    def img(self, nome, w, h, alt):
        return f'<img src="{self.src(nome)}" width="{w}" height="{h}" alt="{E(alt)}" style="display:block;border:0;width:{w}px;height:{h}px;">'

    def badge(self, i):
        t, out = self.t, ""
        for h in i.get("carteira", [])[:2]:
            val = cw.mi(h["fin"])
            fundos = f'{len(h["fundos"])} fundo{"s" if len(h["fundos"]) > 1 else ""}'
            out += (f' <span style="background:{t["badge"]};color:{t["badge_ink"]};{F}font-size:11px;font-weight:600;padding:1px 6px;'
                    f'border-radius:4px;white-space:nowrap;">NA CARTEIRA · {E(h["nome"])} · {fundos}{" · " + val if val else ""}</span>')
        return out

    def noticias(self, lst):
        t, out = self.t, ""
        for k, i in enumerate(lst):
            borda = f"border-top:1px solid {t['grid']};" if k else ""
            out += (f'<tr><td style="padding:9px 0;{borda}"><a href="{E(i["link"])}" style="{F}font-size:14px;font-weight:600;'
                    f'color:{t["ink"]};text-decoration:none;line-height:1.4;">{E(i["titulo"])}</a>'
                    f'<div style="{F}font-size:12px;color:{t["ink2"]};padding-top:3px;">{E(i["fonte"])} · {nm.ha_quanto(i["quando"])}{self.badge(i)}</div></td></tr>')
        return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{out}</table>'

    def th(self, txt, al="right"):
        t = self.t
        return (f'<td align="{al}" style="{F}font-size:10.5px;font-weight:700;letter-spacing:.8px;text-transform:uppercase;color:{t["ink2"]};'
                f'padding:6px 8px;border-bottom:1px solid {t["ouro"]};">{txt}</td>')

    def td(self, txt, al="left", peso=400, cor=None):
        t = self.t
        return (f'<td align="{al}" style="{F}font-size:13px;font-weight:{peso};color:{cor or t["ink"]};padding:7px 8px;'
                f'border-bottom:1px solid {t["grid"]};white-space:nowrap;">{txt}</td>')

    def tabela_ativos(self, k, colunas=("dia", "mes", "ano")):
        nome, lst = self.c["g"][k]
        rows = ""
        for i in lst:
            if not i["d"]:
                continue
            rows += ("<tr>" + self.td(E(i["nome"])) + self.td(mv.preco(i), "right", 700)
                     + "".join(f'<td align="right" style="{F}font-size:12.5px;padding:7px 8px;border-bottom:1px solid {self.t["grid"]};">{self.seta(i, x)}</td>' for x in colunas) + "</tr>")
        cab = self.th("Ativo", "left") + self.th("Último") + "".join(self.th({"dia": "Dia", "sem": "Semana", "mes": "Mês", "ano": "Ano"}[x]) for x in colunas)
        return self.bloco(self.titulo(nome) + f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{cab}</tr>{rows}</table>', pad="16px 12px 8px")

    def tabela_curva(self):
        linhas, d0, d1 = vn.curva_linhas(self.c["curva"])
        rows = ""
        for n, du, p, df, r, imp in linhas:
            cor = self.t["up"] if (df or 0) > 0 else self.t["dn"] if (df or 0) < 0 else self.t["ink2"]
            dtx = "—" if df is None else ("▲ " if df > 0 else "▼ " if df < 0 else "") + f"{abs(df):.0f} bps"
            rows += "<tr>" + self.td(n) + self.td(vn.tx(p), "right", 700) + self.td(dtx, "right", 700, cor) + self.td(vn.tx(r), "right") + self.td(vn.tx(imp), "right") + "</tr>"
        return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{self.th("Prazo", "left")}{self.th("Pré")}'
                f'{self.th("Var. dia")}{self.th("IPCA+")}{self.th("Implícita")}</tr>{rows}</table>')

    # seções -------------------------------------------------------
    def topo(self):
        t, a = self.t, self.c["agora"]
        data = f'{mv.dia_extenso(a).capitalize()} · {a:%H:%M}'
        if self.op["topo"] == "banda":
            self.im.add("logo_neg", os.path.join(MARCA, "logo_negativo.png"))
            return (f'<tr><td bgcolor="{GRAFITE}" style="background:{GRAFITE};padding:22px 26px;border-radius:{8 if self.op["cartoes"] else 0}px;'
                    f'border-bottom:3px solid {OURO};"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>'
                    f'<td valign="middle" width="130">{self.img("logo_neg", 118, 42, "Gestora Alfa")}</td>'
                    f'<td valign="middle" style="border-left:1px solid {OURO};padding-left:18px;">'
                    f'<div style="{F}font-size:24px;font-weight:800;color:#FFFFFF;letter-spacing:-.3px;line-height:1.1;">Market Brief</div>'
                    f'<div style="{F}font-size:12px;color:#9A9EA6;padding-top:3px;">{data}</div></td></tr></table></td></tr><tr><td height="16"></td></tr>')
        self.im.add("logo_pos", os.path.join(MARCA, "logo_positivo.png"))
        return (f'<tr><td style="padding:6px 0 0;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>'
                f'<td valign="middle" width="130">{self.img("logo_pos", 118, 42, "Gestora Alfa")}</td>'
                f'<td valign="middle" style="border-left:1px solid {OURO};padding-left:18px;"><div style="{F}font-size:30px;font-weight:800;'
                f'color:{GRAFITE};letter-spacing:-.5px;line-height:1.1;">Market Brief</div>'
                f'<div style="{F}font-size:12px;color:{ACO};padding-top:3px;text-transform:uppercase;letter-spacing:1.4px;font-weight:700;">'
                f'Mercado e crédito · {data}</div></td></tr></table>'
                f'<div style="border-top:2px solid {OURO};border-bottom:1px solid {OURO};height:3px;margin-top:16px;font-size:0;">&nbsp;</div></td></tr>')

    def destaque(self):
        t, c = self.t, self.c
        ib = m2.achar(c, "^BVSP")
        if not ib or not ib["d"]:
            return ""
        larg = self.W - (42 if self.op["cartoes"] else 0)
        sp = img_spark(self.im, t, "ibov", ib["d"]["spark"], larg, 60, t["card"] if self.op["cartoes"] else t["page"])
        texto = m2.resumo(c)
        if self.op["tabelas"] == "essenciais":
            texto = texto[:2]
        conteudo = (f'<div style="{F}font-size:11px;font-weight:700;letter-spacing:1.4px;text-transform:uppercase;color:{t["ink2"]};">Ibovespa</div>'
                    f'<div style="{F}font-size:44px;font-weight:800;color:{t["num"]};line-height:1.15;letter-spacing:-1px;">{mv.preco(ib)}'
                    f'<span style="font-size:15px;color:{t["ink2"]};font-weight:400;letter-spacing:0;">&nbsp;pts</span></div>'
                    f'<div style="{F}font-size:13px;padding:2px 0 12px;color:{t["ink2"]};">{self.seta(ib)} no dia&nbsp;&nbsp;&nbsp;'
                    f'{self.seta(ib, "mes")} no mês&nbsp;&nbsp;&nbsp;{self.seta(ib, "ano")} no ano</div>'
                    f'{self.img(sp, larg, 60, "Ibovespa, últimos 30 pregões")}'
                    + "".join(f'<p style="{F}font-size:13.5px;line-height:1.6;color:{t["ink"]};margin:12px 0 0;">{E(x)}</p>' for x in texto))
        return f'<tr><td>{self.bloco(conteudo)}</td></tr><tr><td height="12"></td></tr>'

    def cartoes(self, larg=None, so_tabela=False):
        t, c = self.t, self.c
        cols = 3
        larg = larg or (self.W - 8 * cols) // cols

        def cel(tk, rotulo, n):
            i = m2.achar(c, tk)
            if not i or not i["d"]:
                return f'<td width="{100 // cols}%"></td>'
            sp = img_spark(self.im, t, f"t{n}", i["d"]["spark"], larg - 30, 28)
            return (f'<td width="{100 // cols}%" valign="top" style="padding:0 4px;">' + self.bloco(
                f'<div style="{F}font-size:10.5px;font-weight:700;letter-spacing:1.2px;text-transform:uppercase;color:{t["ink2"]};">{E(rotulo)}</div>'
                f'<div style="{F}font-size:19px;font-weight:800;color:{t["num"]};padding:3px 0 1px;white-space:nowrap;">{mv.preco(i)}</div>'
                f'<div style="{F}font-size:12.5px;padding-bottom:6px;">{self.seta(i)}</div>{self.img(sp, larg - 30, 28, rotulo)}', pad="12px 14px") + '</td>')

        um = next((l for l in vn.curva_linhas(c["curva"])[0] if l[1] == 252), None)
        di = f'<td width="{100 // cols}%"></td>'
        if um:
            cor = t["up"] if (um[3] or 0) > 0 else t["dn"]
            di = (f'<td width="{100 // cols}%" valign="top" style="padding:0 4px;">' + self.bloco(
                f'<div style="{F}font-size:10.5px;font-weight:700;letter-spacing:1.2px;text-transform:uppercase;color:{t["ink2"]};">DI 1 ano</div>'
                f'<div style="{F}font-size:19px;font-weight:800;color:{t["num"]};padding:3px 0 1px;">{vn.tx(um[2])}</div>'
                f'<div style="{F}font-size:12.5px;color:{cor};font-weight:700;padding-bottom:6px;">{"▲" if (um[3] or 0) > 0 else "▼"} {abs(um[3] or 0):.0f} bps</div>'
                f'<div style="{F}font-size:11px;color:{t["ink2"]};line-height:14px;">IPCA+ {vn.tx(um[4])} · impl. {vn.tx(um[5])}</div>', pad="12px 14px") + '</td>')
        l1 = cel("BRL=X", "Dólar", 1) + di + cel("^GSPC", "S&P 500", 2)
        l2 = cel("^TNX", "Treasury 10a", 3) + cel("BZ=F", "Brent", 4) + cel("BTC-USD", "Bitcoin", 5)
        if so_tabela:
            return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">'
                    f'<tr>{l1}</tr><tr><td colspan="3" height="8"></td></tr><tr>{l2}</tr></table>')
        return (f'<tr><td><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">'
                f'<tr>{l1}</tr><tr><td colspan="3" height="8"></td></tr><tr>{l2}</tr></table></td></tr>')

    def credito(self):
        t, c = self.t, self.c
        out = self.tag("Crédito e carteira")
        radar = vn.radar_itens(c, 6)
        if radar:
            n_casa = len([i for i in radar if i.get("carteira")])
            conteudo = (f'<div style="{F}font-size:15px;font-weight:800;color:{t["crit"]};margin-bottom:4px;">⚠ Risco de crédito'
                        f'<span style="font-weight:400;color:{t["ink2"]};font-size:12.5px;">&nbsp;&nbsp;{n_casa} com nome da carteira</span></div>{self.noticias(radar)}')
            if self.op["cartoes"]:
                out += f'<tr><td>{self.bloco(conteudo, bg=t["wash"], borda=t["wash_b"])}</td></tr>'
            else:
                out += f'<tr><td style="border-left:3px solid {t["crit"]};padding:2px 0 2px 16px;">{conteudo}</td></tr>'
        casa = m2.casa(c)
        if casa:
            n = 4 if self.op["tabelas"] == "essenciais" else 6
            out += f'<tr><td height="12"></td></tr><tr><td>{self.bloco(self.titulo("Nomes da carteira no noticiário") + self.noticias(casa[:n]))}</td></tr>'
        expo = {}
        for i in next((l for tt, l in c["news"] if tt["id"] == "carteira"), []):
            for h in i["carteira"]:
                expo.setdefault(h["nome"], h)
        if expo:
            rows = "".join("<tr>" + self.td(E(h["nome"])) + self.td(E(h["tipo"]), cor=t["ink2"]) + self.td(str(len(h["fundos"])), "right")
                           + self.td(cw.mi(h["fin"]) or "—", "right", 700) + "</tr>" for h in sorted(expo.values(), key=lambda h: -abs(h["fin"])))
            tab = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{self.th("Nome", "left")}'
                   f'{self.th("Tipo", "left")}{self.th("Fundos")}{self.th("Exposição")}</tr>{rows}</table>')
            out += f'<tr><td height="12"></td></tr><tr><td>{self.bloco(self.titulo("Exposição dos nomes citados", "última carteira aprovada") + tab, pad="16px 12px 8px")}</td></tr>'
        return out

    def mercado(self):
        t, c = self.t, self.c
        larg = self.W - (82 if self.op["cartoes"] else 40)
        out = self.tag("Mercado")
        mov, h = img_movers(self.im, t, c, larg)
        if mov:
            out += f'<tr><td>{self.bloco(self.titulo("Maiores movimentos do dia") + self.img(mov, larg, h, "Maiores movimentos do dia"))}</td></tr><tr><td height="12"></td></tr>'
        cv = img_curva(self.im, t, c, larg)
        if cv:
            _, d0, d1 = vn.curva_linhas(c["curva"])
            cor = t["ouro"] if t["dark"] else GRAFITE
            leg = (f'<div style="{F}font-size:12px;color:{t["ink2"]};padding-bottom:6px;"><span style="color:{cor};">━━</span> Pré {d0:%d/%m}'
                   + (f'&nbsp;&nbsp;&nbsp;<span style="color:{t["prev"]};">━━</span> Pré {d1:%d/%m}' if d1 else "") + '</div>')
            out += (f'<tr><td>{self.bloco(self.titulo("Curva de juros", "pré ANBIMA, por prazo") + leg + self.img(cv, larg, 220, "Curva de juros") + "<div style=height:8px></div>" + self.tabela_curva())}</td></tr>'
                    f'<tr><td height="12"></td></tr>')
        macro = "".join(f'<td width="25%" valign="top" style="padding:0 4px;">' + self.bloco(
            f'<div style="{F}font-size:10.5px;font-weight:700;letter-spacing:1px;text-transform:uppercase;color:{t["ink2"]};">{E(k)}</div>'
            f'<div style="{F}font-size:15px;font-weight:800;color:{t["num"]};padding-top:2px;white-space:nowrap;">{E(v.split(" (")[0].split(" · ")[0])}</div>'
            f'<div style="{F}font-size:11px;color:{t["ink2"]};">{E(v.split(" · ")[1]) if " · " in v else "ref. " + E(ref)}</div>', pad="10px 12px") + '</td>'
            for k, v, ref in c["juros"])
        out += f'<tr><td><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{macro}</tr></table></td></tr><tr><td height="12"></td></tr>'
        ano, frows, fdata = c["focus"]
        frow = "".join("<tr>" + self.td(k) + self.td(mv.fnum(x), "right") + self.td(mv.fnum(y), "right") + "</tr>" for k, x, y in frows)
        tab = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{self.th("Indicador", "left")}'
               f'{self.th(str(ano))}{self.th(str(ano + 1))}</tr>{frow}</table>')
        out += f'<tr><td>{self.bloco(self.titulo("Boletim Focus", "medianas de " + fdata) + tab, pad="16px 12px 8px")}</td></tr>'
        grupos_br = ("br_idx", "rf", "br_acoes") if self.op["tabelas"] == "todas" else ("br_idx", "rf")
        for k in grupos_br:
            out += f'<tr><td height="12"></td></tr><tr><td>{self.tabela_ativos(k)}</td></tr>'
        out += self.tag("Exterior")
        grupos_ex = ("eua", "fut", "jeua", "tech", "eur", "com", "agro", "cripto") if self.op["tabelas"] == "todas" else ("eua", "jeua", "com", "cripto")
        for n, k in enumerate(grupos_ex):
            out += (f'<tr><td height="12"></td></tr>' if n else "") + f'<tr><td>{self.tabela_ativos(k)}</td></tr>'
        return out

    def noticias_secao(self):
        c = self.c
        out = self.tag("Notícias do nosso mundo")
        n = 2 if self.op["tabelas"] == "essenciais" else 3
        blocos = [self.bloco(self.titulo(tt["nome"] + (" · exterior" if tt["lado"] == "fora" else "")) + self.noticias(l[:n]))
                  for tt, l in c["news"] if l and tt["id"] not in ("carteira", "risco")]
        return out + "<tr><td height='12'></td></tr>".join(f"<tr><td>{b}</td></tr>" for b in blocos)

    def html(self):
        t = self.t
        partes = [self.topo(), self.destaque(), self.cartoes(), self.credito()]
        if self.op["ordem"] == "noticias":
            partes += [self.noticias_secao(), self.mercado()]
        else:
            partes += [self.mercado(), self.noticias_secao()]
        partes.append(f'<tr><td style="padding:26px 2px 0;{F}font-size:11px;color:{t["ink2"]};line-height:1.6;border-top:1px solid {t["ouro"]};">'
                      f'<b style="color:{t["ink"]};">Market Brief</b> · projeto de portfólio · carteira fictícia. Dados: Banco Central, ANBIMA e Yahoo Finance (cotações com atraso). '
                      f'Notícias: Google Notícias e veículos citados, filtradas por tema. Carteira: última carteira aprovada de cada fundo.</td></tr>')
        W = self.W
        return (f'<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                f'<meta name="color-scheme" content="{"dark" if t["dark"] else "light"} only"><title>Market Brief</title></head>'
                f'<body style="margin:0;padding:0;background:{t["page"]};" bgcolor="{t["page"]}">'
                f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{t["page"]}" style="background:{t["page"]};">'
                f'<tr><td align="center" style="padding:24px 12px;">'
                f'<table role="presentation" width="{W}" cellpadding="0" cellspacing="0" border="0" style="width:{W}px;max-width:{W}px;">{"".join(partes)}</table>'
                f'</td></tr></table></body></html>')


class EmailLado(Email):
    """Layout em colunas (largo): a informação fica lado a lado e o e-mail fica curto."""
    GAP = 16

    def inner(self, p):
        """Largura útil (px) dentro de um cartão numa coluna de fração p."""
        return int(self.W * p) - self.GAP // 2 - 42

    def lado(self, cols, pesos=None):
        n = len(cols)
        pesos = pesos or [1 / n] * n
        tds = ""
        for k, (c, p) in enumerate(zip(cols, pesos)):
            st = (f"padding-left:{self.GAP // 2}px;" if k else "") + (f"padding-right:{self.GAP // 2}px;" if k < n - 1 else "")
            tds += f'<td width="{round(100 * p)}%" valign="top" style="{st}">{c}</td>'
        return (f'<tr><td><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{tds}</tr></table></td></tr>'
                f'<tr><td height="{self.GAP}"></td></tr>')

    def grade(self, blocos, n):
        out = ""
        for k in range(0, len(blocos), n):
            fatia = blocos[k:k + n]
            out += self.lado(fatia + [""] * (n - len(fatia)))
        return out

    def tag(self, texto):
        return super().tag(texto).replace("padding:28px 0 10px;", "padding:6px 0 12px;")

    # peças compactas ------------------------------------------------
    def hero(self, p):
        t, c = self.t, self.c
        ib = m2.achar(c, "^BVSP")
        if not ib or not ib["d"]:
            return ""
        larg = self.inner(p)
        sp = img_spark(self.im, t, "ibov", ib["d"]["spark"], larg, 56)
        tx = m2.resumo(c)
        tx = tx[:2] + ([tx[-1]] if len(tx) > 2 else [])
        return self.bloco(
            f'<div style="{F}font-size:11px;font-weight:700;letter-spacing:1.4px;text-transform:uppercase;color:{t["ink2"]};">Ibovespa</div>'
            f'<div style="{F}font-size:40px;font-weight:800;color:{t["num"]};line-height:1.15;letter-spacing:-1px;">{mv.preco(ib)}'
            f'<span style="font-size:14px;color:{t["ink2"]};font-weight:400;letter-spacing:0;">&nbsp;pts</span></div>'
            f'<div style="{F}font-size:12.5px;padding:2px 0 10px;color:{t["ink2"]};">{self.seta(ib)} dia&nbsp;&nbsp;&nbsp;'
            f'{self.seta(ib, "mes")} mês&nbsp;&nbsp;&nbsp;{self.seta(ib, "ano")} ano</div>'
            f'{self.img(sp, larg, 56, "Ibovespa, últimos 30 pregões")}'
            + "".join(f'<p style="{F}font-size:12.5px;line-height:1.55;color:{t["ink"]};margin:10px 0 0;">{E(x)}</p>' for x in tx))

    def cel(self, txt, al="left", peso=400, cor=None, quebra=False):
        t = self.t
        ws = "" if quebra else "white-space:nowrap;"
        return (f'<td align="{al}" style="{F}font-size:12px;font-weight:{peso};color:{cor or t["ink"]};padding:5px 5px;'
                f'border-bottom:1px solid {t["grid"]};{ws}">{txt}</td>')

    def cab(self, txt, al="right"):
        return self.th(txt, al).replace("padding:6px 8px", "padding:5px 5px")

    def tab_ativos(self, k, colunas=("dia", "ano")):
        nome, lst = self.c["g"][k]
        rows = ""
        for i in lst:
            if i["d"]:
                rows += ("<tr>" + self.cel(E(i["nome"]), quebra=True) + self.cel(mv.preco(i), "right", 700)
                         + "".join(self.cel(self.seta(i, x), "right") for x in colunas) + "</tr>")
        cab = self.cab("Ativo", "left") + self.cab("Último") + "".join(self.cab({"dia": "Dia", "mes": "Mês", "ano": "Ano"}[x]) for x in colunas)
        return self.bloco(self.titulo(nome) + f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{cab}</tr>{rows}</table>',
                          pad="14px 12px 8px")

    def risco(self):
        t, c = self.t, self.c
        radar = vn.radar_itens(c, 6)
        if not radar:
            return self.bloco(self.titulo("Risco de crédito") + f'<div style="{F}font-size:13px;color:{t["ink2"]};">Nenhum sinal hoje.</div>')
        n_casa = len([i for i in radar if i.get("carteira")])
        return self.bloco(f'<div style="{F}font-size:15px;font-weight:800;color:{t["crit"]};margin-bottom:4px;">⚠ Risco de crédito'
                          f'<span style="font-weight:400;color:{t["ink2"]};font-size:12.5px;">&nbsp;&nbsp;{n_casa} com nome da carteira</span></div>'
                          f'{self.noticias(radar)}', bg=t["wash"], borda=t["wash_b"])

    def nomes_expo(self):
        t, c = self.t, self.c
        out = ""
        casa = m2.casa(c)
        if casa:
            out += self.bloco(self.titulo("Nomes da carteira no noticiário") + self.noticias(casa[:4]))
        expo = {}
        for i in next((l for tt, l in c["news"] if tt["id"] == "carteira"), []):
            for h in i["carteira"]:
                expo.setdefault(h["nome"], h)
        if expo:
            rows = "".join("<tr>" + self.cel(E(h["nome"])) + self.cel(E(h["tipo"]), cor=t["ink2"]) + self.cel(str(len(h["fundos"])), "right")
                           + self.cel(cw.mi(h["fin"]) or "—", "right", 700) + "</tr>" for h in sorted(expo.values(), key=lambda h: -abs(h["fin"])))
            tab = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{self.cab("Nome", "left")}'
                   f'{self.cab("Tipo", "left")}{self.cab("Fundos")}{self.cab("Exposição")}</tr>{rows}</table>')
            out += f'<div style="height:{self.GAP}px;line-height:{self.GAP}px;font-size:0;">&nbsp;</div>' if out else ""
            out += self.bloco(self.titulo("Exposição dos nomes citados", "última carteira aprovada") + tab, pad="14px 12px 8px")
        return out

    def curva(self, p):
        t, c = self.t, self.c
        larg = self.inner(p)
        cv = img_curva(self.im, t, c, larg)
        if not cv:
            return ""
        _, d0, d1 = vn.curva_linhas(c["curva"])
        cor = t["ouro"] if t["dark"] else GRAFITE
        leg = (f'<div style="{F}font-size:12px;color:{t["ink2"]};padding-bottom:6px;"><span style="color:{cor};">━━</span> Pré {d0:%d/%m}'
               + (f'&nbsp;&nbsp;&nbsp;<span style="color:{t["prev"]};">━━</span> Pré {d1:%d/%m}' if d1 else "") + '</div>')
        linhas, _, _ = vn.curva_linhas(c["curva"])
        rows = ""
        for n, du, pr, df, r, imp in linhas:
            cr = t["up"] if (df or 0) > 0 else t["dn"] if (df or 0) < 0 else t["ink2"]
            dtx = "—" if df is None else ("▲ " if df > 0 else "▼ " if df < 0 else "") + f"{abs(df):.0f} bps"
            rows += "<tr>" + self.cel(n) + self.cel(vn.tx(pr), "right", 700) + self.cel(dtx, "right", 700, cr) + self.cel(vn.tx(r), "right") + self.cel(vn.tx(imp), "right") + "</tr>"
        tab = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{self.cab("Prazo", "left")}{self.cab("Pré")}'
               f'{self.cab("Var. dia")}{self.cab("IPCA+")}{self.cab("Implícita")}</tr>{rows}</table>')
        return self.bloco(self.titulo("Curva de juros", "pré ANBIMA") + leg + self.img(cv, larg, 220, "Curva de juros")
                          + '<div style="height:8px;font-size:0;">&nbsp;</div>' + tab)

    def macro_focus(self):
        t, c = self.t, self.c

        def tile(k, v, ref):
            return self.bloco(
                f'<div style="{F}font-size:10.5px;font-weight:700;letter-spacing:1px;text-transform:uppercase;color:{t["ink2"]};">{E(k)}</div>'
                f'<div style="{F}font-size:16px;font-weight:800;color:{t["num"]};padding-top:2px;white-space:nowrap;">{E(v.split(" (")[0].split(" · ")[0])}</div>'
                f'<div style="{F}font-size:11px;color:{t["ink2"]};">{E(v.split(" · ")[1]) if " · " in v else "ref. " + E(ref)}</div>', pad="10px 12px")
        js = list(c["juros"])
        n = len(js)
        macro = ('<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>'
                 + "".join(f'<td width="{100 // n}%" valign="top" style="padding:8px 4px 0;">{tile(*x)}</td>' for x in js)
                 + '</tr></table>')
        return macro

    def focus(self):
        ano, frows, fdata = self.c["focus"]
        frow = "".join("<tr>" + self.cel(k) + self.cel(mv.fnum(x), "right") + self.cel(mv.fnum(y), "right") + "</tr>" for k, x, y in frows)
        tab = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{self.cab("Indicador", "left")}'
               f'{self.cab(str(ano))}{self.cab(str(ano + 1))}</tr>{frow}</table>')
        return self.bloco(self.titulo("Boletim Focus", "medianas de " + fdata) + tab, pad="14px 12px 8px")

    def docs_bloco(self):
        """Documentos oficiais (Fundos.Net/CVM) dos nomes da carteira desde o último pregão."""
        t, docs = self.t, self.c.get("docs")
        if docs is None:
            return ""
        desde = self.c.get("docs_desde")
        sub = f"Fundos.Net e CVM, publicados desde {desde:%d/%m}" if desde else "Fundos.Net e CVM"
        if not docs:
            corpo = f'<div style="{F}font-size:13px;color:{t["ink2"]};">Nenhum fato relevante, assembleia ou comunicado novo dos nomes da carteira.</div>'
        else:
            rows = ""
            for d in docs[:14]:
                destaque = d["categoria"] == "Fato Relevante"
                cor = t["crit"] if destaque else t["ink"]
                n_f = len(d["fundos"])
                rows += ("<tr>" + self.cel(f'{d["quando"]:%d/%m}' + ("" if d["quando"].hour == 0 and d["quando"].minute == 0 else f' {d["quando"]:%H:%M}'), cor=t["ink2"])
                         + self.cel(f'<b>{E(d["nome"])}</b>', quebra=True)
                         + self.cel(f'<a href="{E(d["link"])}" style="color:{cor};text-decoration:underline;{"font-weight:700;" if destaque else ""}">{E(d["tipo"][:90])}</a>', quebra=True)
                         + self.cel(E(d["fonte"]), cor=t["ink2"])
                         + self.cel(f'{n_f} fundo{"s" if n_f != 1 else ""}' if n_f else "—", "right", cor=t["ink2"]) + "</tr>")
            corpo = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{self.cab("Data", "left")}'
                     f'{self.cab("Nome", "left")}{self.cab("Documento", "left")}{self.cab("Fonte", "left")}{self.cab("Nossos fundos")}</tr>{rows}</table>')
            if len(docs) > 14:
                corpo += f'<div style="{F}font-size:11.5px;color:{t["ink2"]};padding-top:6px;">+ {len(docs) - 14} documento(s) não listados.</div>'
        return (f'<tr><td>{self.bloco(self.titulo("Documentos oficiais da carteira", sub) + corpo, pad="14px 12px 8px")}</td></tr>'
                f'<tr><td height="{self.GAP}"></td></tr>')

    def movers(self, p):
        larg = self.inner(p)
        mov, h = img_movers(self.im, self.t, self.c, larg, n=10)
        return self.bloco(self.titulo("Maiores movimentos do dia") + self.img(mov, larg, h, "Maiores movimentos do dia")) if mov else ""

    def html(self):
        t, c = self.t, self.c
        partes = [self.topo()]
        partes.append(self.lado([self.hero(0.4), self.cartoes(larg=int((self.W * 0.6 - 8) / 3) - 8, so_tabela=True) + self.macro_focus()],
                                [0.4, 0.6]))
        partes.append(self.tag("Crédito e carteira"))
        partes.append(self.lado([self.risco(), self.nomes_expo()]))
        partes.append(self.docs_bloco())
        partes.append(self.tag("Mercado"))
        espaco = f'<div style="height:{self.GAP}px;line-height:{self.GAP}px;font-size:0;">&nbsp;</div>'
        partes.append(self.lado([self.curva(0.5), self.focus() + espaco + self.movers(0.5)]))
        partes.append(self.tag("Notícias do nosso mundo"))
        blocos = [self.bloco(self.titulo(tt["nome"] + (" · exterior" if tt["lado"] == "fora" else "")) + self.noticias(l[:3]))
                  for tt, l in c["news"] if l and tt["id"] not in ("carteira", "risco")]
        partes.append(self.grade(blocos, 2))
        partes.append(self.tag("Cotações"))
        g = c["g"]
        if "acoes_cart" in g:  # ações da carteira: largura toda, em duas colunas
            nome, lst = g["acoes_cart"]
            lst = [i for i in lst if i["d"]]
            meio = (len(lst) + 1) // 2
            metades = []
            for parte in (lst[:meio], lst[meio:]):
                rows = "".join("<tr>" + self.cel(E(i["nome"])) + self.cel(mv.preco(i), "right", 700)
                               + "".join(self.cel(self.seta(i, x), "right") for x in ("dia", "mes", "ano")) + "</tr>" for i in parte)
                cab = self.cab("Ativo", "left") + self.cab("Último") + self.cab("Dia") + self.cab("Mês") + self.cab("Ano")
                metades.append(f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{cab}</tr>{rows}</table>')
            dentro = self.lado(metades).replace(f'<tr><td height="{self.GAP}"></td></tr>', "")
            partes.append(f'<tr><td>{self.bloco(self.titulo(nome, f"{len(lst)} ações e BDRs da última carteira aprovada") + "<table role=presentation width=100% cellpadding=0 cellspacing=0 border=0>" + dentro + "</table>", pad="14px 12px 8px")}</td></tr>'
                          f'<tr><td height="{self.GAP}"></td></tr>')
        grupos = [k for k in g if k != "acoes_cart"]
        partes.append(self.grade([self.tab_ativos(k) for k in grupos], 3))
        partes.append(f'<tr><td style="padding:10px 2px 0;{F}font-size:11px;color:{t["ink2"]};line-height:1.6;border-top:1px solid {t["ouro"]};">'
                      f'<b style="color:{t["ink"]};">Market Brief</b> · projeto de portfólio · carteira fictícia. Dados: Banco Central, ANBIMA e Yahoo Finance (cotações com atraso). '
                      f'Notícias: Google Notícias e veículos citados, filtradas por tema. Carteira: última carteira aprovada de cada fundo.</td></tr>')
        W = self.W
        return (f'<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                f'<meta name="color-scheme" content="{"dark" if t["dark"] else "light"} only"><title>Market Brief</title></head>'
                f'<body style="margin:0;padding:0;background:{t["page"]};" bgcolor="{t["page"]}">'
                f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{t["page"]}" style="background:{t["page"]};">'
                f'<tr><td align="center" style="padding:20px 12px;">'
                f'<table role="presentation" width="{W}" cellpadding="0" cellspacing="0" border="0" style="width:{W}px;max-width:{W}px;">{"".join(partes)}</table>'
                f'</td></tr></table></body></html>')


def assunto(c, letra=None):
    p = []
    for tk, nome in (("^BVSP", "Ibovespa"), ("BRL=X", "Dólar"), ("^GSPC", "S&P")):
        i = m2.achar(c, tk)
        if i and i["d"]:
            p.append(f'{nome} {vn.var(i, "dia")[0]}')
    alerta = len([i for i in vn.radar_itens(c) if i.get("carteira")])
    pre = f"[Opção {letra} – {OPCOES[letra]['nome']}] " if letra else ""
    return pre + f"Market Brief · {c['agora']:%d/%m} · " + " · ".join(p) + (f" · ⚠ {alerta} alerta(s) na carteira" if alerta else "")


def salvar_rascunho(html, imagens, sub, para, enviar=False):
    import win32com.client
    ol = win32com.client.Dispatch("Outlook.Application")
    m = ol.CreateItem(0)
    m.To = para
    m.Subject = sub
    for nome, arq in imagens:
        at = m.Attachments.Add(arq)
        pa = at.PropertyAccessor
        pa.SetProperty("http://schemas.microsoft.com/mapi/proptag/0x3712001F", nome)
        pa.SetProperty("http://schemas.microsoft.com/mapi/proptag/0x7FFE000B", True)
    m.HTMLBody = html
    if enviar:
        m.Send()  # só com --enviar (agendamento diário)
    else:
        m.Save()  # Rascunhos — não envia


def gerar(c, letra, rascunho=False, para=PARA_PADRAO, rotular=True, enviar=False):
    op = OPCOES[letra]
    base = f"market_brief_{letra}_{c['agora']:%Y-%m-%d}"
    pasta_img = os.path.join(SAIDA, base + "_img")
    shutil.rmtree(pasta_img, ignore_errors=True)
    im = Imagens(pasta_img)
    cls = EmailLado if op.get("lado") else Email
    previa = cls(c, op, im, usar_cid=False).html()
    arq = os.path.join(SAIDA, base + ".html")
    with open(arq, "w", encoding="utf-8") as f:
        f.write(previa)
    if rascunho or enviar:
        im2 = Imagens(pasta_img)
        html = cls(c, op, im2, usar_cid=True).html()
        salvar_rascunho(html, im2.lista, assunto(c, letra if rotular else None), para, enviar)
    return arq


ARQ_FERIADOS = os.path.join(PASTA, "dados", "feriados_b3.txt")  # feriados nacionais da B3


def dia_sem_pregao(d):
    """True em fim de semana, feriado do calendário da B3 ou 24/12 e 31/12 (B3 fechada)."""
    if d.weekday() >= 5 or (d.month == 12 and d.day in (24, 31)):
        return True
    try:
        with open(ARQ_FERIADOS, encoding="utf-8-sig") as f:
            return d.isoformat() in {x.strip() for x in f}
    except OSError:
        return False  # sem acesso ao arquivo: segue com o envio


PRINT_CSS = ("<style>@page{size:1100px 1556px;margin:0}"  # proporção A4, largura do e-mail
             "html,body{-webkit-print-color-adjust:exact;print-color-adjust:exact}"
             "table table{break-inside:avoid;page-break-inside:avoid}"
             # título de seção não fica sozinho no pé da página: vai junto com o bloco seguinte
             "tr:has(> td > div[style*='letter-spacing:1.6px']){break-after:avoid;page-break-after:avoid}"
             "tr:has(> td > div[style*='letter-spacing:1.6px']) + tr{break-before:avoid}</style>")


def salvar_pdf(arq_html, log=print):
    """Gera um PDF da prévia (mesmo nome, .pdf) com o Edge em modo headless. Mantém as cores do e-mail."""
    import glob
    import subprocess
    edge = next((p for p in [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                             r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"] + glob.glob(r"C:\Program Files*\Google\Chrome\Application\chrome.exe")
                 if os.path.exists(p)), None)
    if not edge:
        log("PDF: Edge/Chrome não encontrado.")
        return None
    with open(arq_html, encoding="utf-8") as f:
        html = f.read().replace("</head>", PRINT_CSS + "</head>", 1)
    tmp = arq_html[:-5] + "_print.html"  # mesma pasta, para achar as imagens
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(html)
    import pathlib
    import tempfile
    pdf = os.path.abspath(arq_html[:-5] + ".pdf")
    url = pathlib.Path(os.path.abspath(tmp)).as_uri()  # funciona também em caminho de rede (\\servidor\...)
    pdf_tmp = os.path.join(tempfile.gettempdir(), os.path.basename(pdf))  # Edge grava no disco local; depois movemos
    try:
        subprocess.run([edge, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf_tmp}", url],
                       capture_output=True, timeout=120, cwd=tempfile.gettempdir())
        if os.path.exists(pdf_tmp):
            shutil.move(pdf_tmp, pdf)
    finally:
        os.remove(tmp)
    if os.path.exists(pdf):
        log(f"PDF -> {pdf}")
        return pdf
    log("PDF: o Edge não gerou o arquivo.")
    return None


def anexar_documentos(c, log=print):
    """Coloca em c['docs'] os documentos oficiais desde o último pregão (falha não derruba o e-mail)."""
    try:
        import documentos_oficiais as do
        c["docs_desde"] = do.ultimo_pregao()
        c["docs"] = do.coletar(c["docs_desde"], log)
    except Exception as e:  # noqa: BLE001
        log(f"Documentos oficiais indisponíveis hoje ({e}).")
        c["docs"] = None


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    import datetime as _dt
    hoje = _dt.date.today()
    if "--enviar" in sys.argv and "--forcar" not in sys.argv and dia_sem_pregao(hoje):
        print(f"{hoje:%d/%m/%Y}: sem pregão na B3 (feriado/fim de semana) — Market Brief não enviado.")
        return
    os.makedirs(SAIDA, exist_ok=True)
    arquivar_saida()
    letras = sys.argv[sys.argv.index("--opcoes") + 1].split(",") if "--opcoes" in sys.argv else ["C"]
    para = sys.argv[sys.argv.index("--para") + 1] if "--para" in sys.argv else PARA_PADRAO
    if letras == ["C"]:
        aplicar_foco()
    c = vn.coletar()
    anexar_documentos(c)
    for l in letras:
        arq = gerar(c, l, "--rascunho" in sys.argv, para, rotular=len(letras) > 1, enviar="--enviar" in sys.argv)
        print(l, OPCOES[l]["nome"], "->", arq)
        if "--pdf" in sys.argv:
            salvar_pdf(arq)
        if "--nao-abrir" not in sys.argv:
            os.startfile(arq)
    if "--rascunho" in sys.argv:
        print("rascunhos salvos para", para)


if __name__ == "__main__":
    main()
