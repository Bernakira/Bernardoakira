# -*- coding: utf-8 -*-
"""Notícias filtradas para o mundo da Gestora Alfa.

Foco: crédito privado (FIDC, debêntures/infra, CRI/CRA), juros e inflação, fiscal/câmbio,
regulação (CVM/ANBIMA/BC) e risco de crédito (RJ, falência, liquidação, default).
Lá fora: Fed/Treasuries, private credit global, emergentes/Brasil, China e commodities.

Cada notícia é classificada por palavras-chave num tema; o que não cai em nenhum tema
(esporte, política sem impacto econômico etc.) é descartado.
"""
import datetime as dt
import email.utils
import re
import unicodedata
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import requests

import carteira_watch as cw

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
POR_TEMA = 5


def norm(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def gn(q, en=False):
    dias = 3 if dt.date.today().weekday() == 0 else 2
    q = quote(f"{q} when:{dias}d")
    if en:
        return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
    return f"https://news.google.com/rss/search?q={q}&hl=pt-BR&gl=BR&ceid=BR:pt-419"


TEMAS = [
    {"id": "carteira", "nome": "Na carteira da casa", "lado": "br", "q": [], "kw": [],
     "desc": "emissores, cotas de FIDC e ações que os fundos carregam"},
    {"id": "risco", "nome": "Radar de crédito", "lado": "br", "alerta": True,
     "desc": "recuperação judicial, falência, liquidação, inadimplência, rating",
     "q": ['"recuperação judicial" OR "pedido de falência" OR "liquidação extrajudicial" OR inadimplência OR calote',
           '"vencimento antecipado" OR "rebaixa rating" OR "rating rebaixado" OR default debêntures OR FGC'],
     "kw": [r"recuperacao judicial", r"\bfalencia", r"liquidacao extrajudicial", r"\bliquidacao do\b|decidiu pela liquidacao|decreta liquidacao",
            r"inadimplen", r"calote", r"\bdefault\b", r"rebaix\w*.{0,25}rating|rating.{0,25}rebaix|downgrade",
            r"vencimento antecipado", r"\bfgc\b", r"credores", r"reestrutura\w* (de|da) divida"]},
    {"id": "fidc", "nome": "FIDCs e securitização", "lado": "br",
     "q": ['FIDC OR FIDCs OR "direitos creditórios"', 'securitização OR "antecipação de recebíveis" OR "cessão de crédito"'],
     "kw": [r"\bfidcs?\b", r"direitos creditorios", r"securitiz", r"recebiveis", r"cessao de credito", r"\bfic ?fidc"]},
    {"id": "deb", "nome": "Crédito privado, debêntures e infra", "lado": "br",
     "q": ['debêntures OR "debêntures incentivadas" OR "crédito privado"',
           '"FI-Infra" OR "fundos de infraestrutura" OR "Lei 12.431" OR "spread de crédito" OR "emissão de dívida"'],
     "kw": [r"debentures?", r"credito privado", r"fi-?infra", r"12\.431", r"spreads? de credito", r"emissao de divida|emissoes de divida",
            r"incentivad", r"\bida\b", r"renda fixa", r"notas comerciais", r"mercado de capitais", r"\bltn\b"]},
    {"id": "imob", "nome": "CRI, CRA e imobiliário", "lado": "br",
     "q": ['CRI OR CRA OR securitizadora', '"fundos imobiliários" OR Fiagro OR IFIX'],
     "kw": [r"\bcris?\b", r"\bcras?\b", r"securitizadora", r"fundos? imobiliarios?", r"\bfiis?\b", r"fiagro", r"\bifix\b", r"\blci\b|\blca\b"]},
    {"id": "juros", "nome": "Juros, inflação e Copom", "lado": "br",
     "q": ['Copom OR Selic OR "juros futuros" OR "curva de juros"', '"Tesouro Direto" OR "NTN-B" OR IPCA OR "Boletim Focus" OR "Tesouro IPCA"'],
     "kw": [r"copom", r"\bselic\b", r"juros futuros", r"curva de juros", r"\bdi\b|\bdis\b", r"tesouro (direto|nacional|ipca|prefixado|selic)",
            r"ntn-?b", r"\bipca\b", r"inflacao", r"\bfocus\b", r"taxas? de juros", r"banco central", r"galipolo", r"\bjuros\b"]},
    {"id": "fiscal", "nome": "Fiscal e câmbio", "lado": "br",
     "q": ['"arcabouço fiscal" OR "dívida pública" OR "meta fiscal" OR "pacote fiscal" OR "ajuste fiscal"',
           '"dólar hoje" OR câmbio real OR "rating soberano" OR "risco fiscal"'],
     "kw": [r"fiscal", r"divida publica", r"arcabouco", r"ministro da fazenda|ministerio da fazenda", r"\bdolar\b", r"cambio",
            r"rating soberano", r"orcamento", r"\bpib\b", r"tesouro nacional", r"gastos? publicos?", r"\bibovespa\b"]},
    {"id": "reg", "nome": "Regulação: CVM, ANBIMA, BC e tributação", "lado": "br",
     "q": ['CVM fundos OR "Resolução 175" OR Anbima OR "Resolução CVM"',
           '"tributação de fundos" OR "come-cotas" OR "previdência privada" OR "Conselho Monetário Nacional"'],
     "kw": [r"\bcvm\b", r"resolucao (cvm )?175", r"anbima", r"tributacao", r"come-?cotas", r"imposto de renda.{0,30}(fundos|investiment|aplica)",
            r"previdencia (privada|complementar)", r"\bpgbl\b|\bvgbl\b", r"\bcmn\b|conselho monetario", r"regra|norma|regulament", r"\bb3\b",
            r"gestoras?", r"administrador(a|es)? fiduciari", r"fundos de investimento"]},
    # ------------------------------------------------ lá fora
    {"id": "fed", "nome": "Fed, Treasuries e economia dos EUA", "lado": "fora",
     "q": ['"Federal Reserve" OR FOMC OR Powell OR Warsh OR "rate hike" OR "rate cut"', '"Treasury yields" OR "bond market" OR payrolls OR "US inflation"'],
     "kw": [r"federal reserve", r"\bfed\b", r"fomc", r"powell", r"warsh", r"treasur", r"\byields?\b", r"\bbonds?\b", r"inflation", r"\bcpi\b",
            r"payroll|jobs report|labor market|jobless", r"rate (cut|hike)s?", r"recession", r"wall st|stocks?\b"]},
    {"id": "pcg", "nome": "Private credit global", "lado": "fora",
     "q": ['"private credit" OR "direct lending" OR "credit spreads" OR "high yield" OR "leveraged loans"'],
     "kw": [r"private credit", r"direct lending", r"credit spreads?", r"high.yield", r"junk bonds?", r"leveraged loans?", r"\bdefaults?\b",
            r"\bbdcs?\b", r"redemptions?|withdrawals?", r"credit fund"]},
    {"id": "em", "nome": "Emergentes e Brasil lá fora", "lado": "fora",
     "q": ['Brazil (bonds OR "Brazilian real" OR economy OR markets OR "central bank" OR fiscal)', '"emerging markets" (bonds OR currencies OR debt OR selloff OR rally)'],
     "kw": [r"emerging market", r"\bbrazil", r"latin america|latam", r"\bbrl\b", r"lula"]},
    {"id": "china", "nome": "China, petróleo e commodities", "lado": "fora",
     "q": ['"China economy" OR "China stimulus" OR OPEC OR "oil prices" OR "iron ore"'],
     "kw": [r"\bchina|chinese|beijing", r"\bopec", r"\boil\b|crude|brent", r"iron ore", r"commodit", r"copper", r"\bgold\b"]},
]

# feeds gerais (classificados pelas mesmas palavras-chave)
GERAIS = [
    ("Valor Econômico", "https://valor.globo.com/rss/valor", False),
    ("InfoMoney", "https://www.infomoney.com.br/feed/", False),
    ("NeoFeed", "https://neofeed.com.br/feed/", False),
    ("Brazil Journal", "https://braziljournal.com/feed/", False),
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html", True),
]

# fontes de mais peso no desempate
BOAS = ["valor", "pipeline", "neofeed", "brazil journal", "capital aberto", "infomoney", "estadao", "folha", "exame",
        "bloomberg", "reuters", "wsj", "wall street journal", "financial times", "cnbc", "investnews", "money times",
        "broadcast", "finsiders", "bora investir", "e-investidor", "seu dinheiro", "barron"]

FORA = [r"futebol", r"\bcopa do mundo\b", r"novela", r"\bbbb\b", r"horoscopo", r"receita de", r"bolsas? de estudo", r"\bcr[ai]-[a-z]{2}\b",
        r"concurso", r"celebridade", r"\bshow\b", r"netflix", r"\bfilme\b", r"brasileirao", r"libertadores", r"\bvideo:", r"watch live",
        r"premio .{0,20}direitos humanos", r"loteria|mega-sena", r"stock price", r"\bquote\b", r"seasonal returns", r"price chart",
        r"savings (rate|account)", r"\bwhy [a-z]{3,5}\b \|", r"cd rates", r"mortgage rates", r"\bwhy [a-z]{3,5}\b", r"amendments to", r"declaration of trust", r"articles of incorporation",
        r"\betfs?\b", r"equity fund", r"driblaram"]
RX_RASO = re.compile(r"vale a pena|como (investir|transformar|ganhar|escolher)|veja (a )?lista|elegem|quer ganhar|mais rentaveis|passo a passo|"
                     r"\bguia\b|o que e\b|aprenda|dicas?\b|educacao|relatorio mensal")
RX_FORA = re.compile("|".join(FORA))


RX_RISCO = re.compile(r"recuperacao judicial|falencia|liquidacao extrajudicial|inadimplen|calote|\bdefault|rebaix|downgrade|"
                      r"vencimento antecipado|reestrutura|credores")


def ler_rss(url, n=25):
    r = requests.get(url, headers=UA, timeout=20)
    r.raise_for_status()
    out = []
    for it in ET.fromstring(r.content).iter("item"):
        t = (it.findtext("title") or "").strip()
        l = (it.findtext("link") or "").strip()
        src = it.findtext("source")
        quando = None
        try:
            quando = email.utils.parsedate_to_datetime(it.findtext("pubDate")).astimezone().replace(tzinfo=None)
        except Exception:
            pass
        if t:
            out.append((t, l, src, quando))
        if len(out) >= n:
            break
    return out


def _compilar():
    for t in TEMAS:
        t["rx"] = [re.compile(k) for k in t["kw"]]


def classificar(titulo, lado, tema_origem=None):
    n = norm(titulo)
    if RX_FORA.search(n):
        return None, 0
    melhor, pts = None, 0
    for t in TEMAS:
        if t["lado"] != lado:
            continue
        s = sum(1 for rx in t["rx"] if rx.search(n))
        if t["id"] == tema_origem and s:
            s += 1  # a busca do próprio tema confirma
        if t["id"] == "risco" and s:
            s += 1  # risco de crédito tem prioridade
        if s > pts:
            melhor, pts = t["id"], s
    return melhor, pts


def coletar():
    """Lista de notícias: dict(titulo, link, fonte, quando, tema, pontos)."""
    _compilar()
    jobs = []
    for t in TEMAS:
        for q in t["q"]:
            jobs.append((gn(q, en=t["lado"] == "fora"), t["lado"], t["id"], None))
    for nome, url, en in GERAIS:
        jobs.append((url, "fora" if en else "br", None, nome))
    watch = cw.compilar(cw.carregar())
    for q in cw.buscas(watch):
        jobs.append((gn(q), "br", "carteira", None))

    def baixar(j):
        try:
            return j, ler_rss(j[0])
        except Exception:
            return j, []

    with ThreadPoolExecutor(12) as ex:
        resultados = list(ex.map(baixar, jobs))

    limite = dt.datetime.now() - dt.timedelta(days=3 if dt.date.today().weekday() == 0 else 2)
    vistos, itens = set(), []
    for (url, lado, tema_origem, nome_feed), lst in resultados:
        for t, l, src, quando in lst:
            fonte = nome_feed or src or ""
            if "instagram" in norm(t) or "youtube" in norm(t):
                continue
            titulo = t
            if " - " in t and not nome_feed:
                titulo, fonte = t.rsplit(" - ", 1)
            chave = re.sub(r"[^a-z0-9]", "", norm(titulo))[:70]
            if chave in vistos or (quando and quando < limite):
                continue
            tema, pts = classificar(titulo, lado, tema_origem)
            hits = cw.casar(titulo, watch) if lado == "br" else []
            if not tema and not hits:
                continue
            if not tema:
                tema = "carteira"
            if hits:
                pts += 3
            vistos.add(chave)
            if any(b in norm(fonte) for b in BOAS):
                pts += 1
            if RX_RASO.search(norm(titulo)):
                pts -= 2  # conteúdo educativo/listas: só entra se faltar coisa melhor
            if titulo.isupper():
                pts -= 3  # cadastro de fundo/ativo, não é notícia
            itens.append({"titulo": titulo.strip(), "link": l, "fonte": fonte.strip(), "quando": quando,
                          "tema": tema, "pontos": pts, "risco": tema == "risco" or bool(RX_RISCO.search(norm(titulo))),
                          "carteira": [{"nome": h["nome"], "tipo": h["tipo"], "fundos": h["fundos"], "fin": h["fin"]} for h in hits]})
    return itens


def _palavras(t):
    return {w for w in re.findall(r"[a-z0-9]{4,}", norm(t))}


def _parecido(a, b):
    """Mesma história contada por veículos diferentes (Jaccard das palavras)."""
    wa, wb = _palavras(a), _palavras(b)
    return len(wa & wb) / max(1, len(wa | wb))


def por_tema(itens, n=POR_TEMA):
    """[(tema_dict, [itens])] na ordem de TEMAS, os melhores de cada tema."""
    agora = dt.datetime.now()
    out = []
    for t in TEMAS:
        if t["id"] == "carteira":
            lst = [i for i in itens if i["carteira"]]
            lst.sort(key=lambda i: (i["risco"], i["pontos"], i["quando"] or agora - dt.timedelta(days=5)), reverse=True)
            lim = 8
        else:
            lst = [i for i in itens if i["tema"] == t["id"]]
            lst.sort(key=lambda i: (i["pontos"], i["quando"] or agora - dt.timedelta(days=5)), reverse=True)
            lim = n
        escolhidos = []
        for i in lst:
            if all(_parecido(i["titulo"], e["titulo"]) < 0.25 for e in escolhidos):
                escolhidos.append(i)
            if len(escolhidos) >= lim:
                break
        out.append((t, escolhidos))
    return out


def ha_quanto(q):
    if not q:
        return ""
    m = int((dt.datetime.now() - q).total_seconds() // 60)
    if m < 60:
        return f"há {max(m, 1)} min"
    if m < 24 * 60:
        return f"há {m // 60} h"
    return f"há {m // 1440} d"


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    its = coletar()
    for t, lst in por_tema(its):
        print(f"\n== {t['nome']} ({len([i for i in its if i['tema'] == t['id']])})")
        for i in lst:
            print(f"  [{i['pontos']}] {i['titulo'][:95]} — {i['fonte']} {ha_quanto(i['quando'])}")
