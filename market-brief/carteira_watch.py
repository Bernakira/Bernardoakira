# -*- coding: utf-8 -*-
"""Nomes que a carteira (FICTÍCIA) carrega: emissores de crédito, ações e cotas de fundos, para cruzar com as notícias.

Nesta versão pública a carteira é inventada: os fundos da casa são fictícios e as exposições (R$) são
geradas de forma determinística. Os emissores e ações são empresas abertas conhecidas, usadas só como
exemplo de nomes que aparecem no noticiário.
"""
import datetime as dt
import json
import os
import random
import re
import unicodedata

PASTA = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(PASTA, "cache")

# Fundos da casa (fictícios)
FUNDOS_CASA = ["Aurora Renda Fixa CP", "Boreal FIDC Multissetorial", "Granito Infra Incentivado",
               "Orla Premium RF CP", "Cedro Ações FIA", "Jade Juro Real IMA-B 5"]


def norm(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper().strip()


# (nome curto, padrão case-sensitive no título, termo de busca)
EMISSORES = [
    ("Sabesp", r"\bSabesp\b", "Sabesp"),
    ("Copel", r"\bCopel\b", "Copel"),
    ("Cemig", r"\bCemig\b", "Cemig"),
    ("Energisa", r"\bEnergisa\b", "Energisa"),
    ("EcoRodovias", r"\bEco[Rr]odovias\b", "EcoRodovias"),
    ("Localiza", r"\bLocaliza\b", "Localiza"),
    ("Rumo", r"\bRumo\b(?! (a|ao|à|às|aos|de|do|da)\b)", "Rumo logística"),
    ("Rede D'Or", r"\bRede D.Or\b", "Rede D'Or"),
    ("Suzano", r"\bSuzano\b", "Suzano"),
    ("Petrobras", r"\bPetrobras\b", "Petrobras"),
]
ACOES = [
    ("Vale", r"\bVale\b(?! (a|do|dos|da|das)\b)", "Vale mineradora"),
    ("Itaú", r"\bItaú\b(?! BBA)", "Itaú Unibanco"),
    ("WEG", r"\bWEG\b", "WEG"),
    ("Ambev", r"\bAmbev\b", "Ambev"),
    ("Embraer", r"\bEmbraer\b", "Embraer"),
    ("Petrobras", r"\bPetrobras\b", "Petrobras"),
]

# nomes de fundos da própria casa: não entram no radar de notícias
PROPRIOS = re.compile(r"^(AURORA|BOREAL|GRANITO|ORLA|CEDRO|JADE)\b")
CONTEXTO_FUNDO = r"FIDC|[Ff]undo|[Cc]otas|[Ss]ecuritiz|[Gg]estora|[Dd]ireitos [Cc]redit|[Cc]edente|[Cc]r[ée]dito|[Rr]eceb[íi]veis"


def _base_fundo(nome):
    return " ".join(norm(nome).split()[:2])


def _ultimas_carteiras():
    """Na versão de produção lê as carteiras aprovadas. Aqui não há carteiras reais."""
    return []


def montar():
    """Lista fictícia de nomes acompanhados, no mesmo formato da produção."""
    r = random.Random(42)
    lista = []
    for tipo, base in (("Emissor (crédito)", EMISSORES), ("Ação/BDR", ACOES)):
        for nome, rx, q in base:
            fundos = sorted(r.sample(FUNDOS_CASA, r.randint(1, 3)))
            lista.append({"nome": nome, "tipo": tipo, "rx": rx, "q": q, "ctx": None,
                          "chave": ("E:" if tipo.startswith("Emissor") else "A:") + nome,
                          "fundos": fundos, "fin": round(r.uniform(2e6, 90e6), 2)})
    lista.sort(key=lambda x: -x["fin"])
    return lista


def carregar(forcar=False):
    os.makedirs(CACHE, exist_ok=True)
    arq = os.path.join(CACHE, f"carteira_{dt.date.today():%Y-%m-%d}.json")
    if os.path.exists(arq) and not forcar:
        with open(arq, encoding="utf-8") as f:
            return json.load(f)
    lista = montar()
    with open(arq, "w", encoding="utf-8") as f:
        json.dump(lista, f, ensure_ascii=False, indent=1)
    return lista


def compilar(lista):
    for w in lista:
        w["_rx"] = re.compile(w["rx"])
        w["_ctx"] = re.compile(w["ctx"]) if w.get("ctx") else None
    return lista


# banco/corretora citado só como analista ("Itaú BBA revisa", "XP vê") não é notícia sobre o emissor
ANALISTA = re.compile(r"\b(Itaú BBA|Bradesco BBI|BTG Pactual|BTG|XP|Santander|Safra|Itaú|Bradesco|Banco do Brasil|Nubank)\b"
                      r"(\s+\w+)?\s+(vê|ve|projeta|estima|recomenda|revisa|eleva|corta|reduz|mantém|mantem|prevê|preve|avalia|"
                      r"diz|aponta|calcula|espera|indica|sugere|elege|inicia cobertura)\b|(segundo|diz|dizem|afirma|aponta|avalia|prevê|projeta|estima|calcula) (o |a )?(Itaú|XP|BTG|Santander|Bradesco|Safra)|Itaú BBA|Bradesco BBI")
BANCOS = ("Itaú", "XP", "BTG Pactual", "Santander", "Bradesco", "Safra", "Banco do Brasil", "Nubank")


def casar(titulo, lista):
    """Nomes da carteira citados no título."""
    achados = []
    for w in lista:
        m = ANALISTA.search(titulo)
        if m and w["nome"] in BANCOS and w["nome"].split()[0] in m.group(0):
            continue
        if w["_rx"].search(titulo) and (w["_ctx"] is None or w["_ctx"].search(titulo)):
            if w["nome"] not in [a["nome"] for a in achados]:
                achados.append(w)
    return achados


def buscas(lista, por_busca=10):
    """Termos para o Google Notícias, em grupos."""
    emis = list(dict.fromkeys(w["q"] for w in lista if w["q"] and w["tipo"] != "Cota de FIDC/fundo"))
    fund = list(dict.fromkeys(w["q"] for w in lista if w["tipo"] == "Cota de FIDC/fundo"))
    out = []
    for i in range(0, len(emis), por_busca):
        out.append(" OR ".join(f'"{t}"' for t in emis[i:i + por_busca]))
    for i in range(0, len(fund), 14):
        out.append("(FIDC OR fundo OR securitizadora) (" + " OR ".join(f'"{t}"' for t in fund[i:i + 14]) + ")")
    return out


def mi(v):
    if not v or abs(v) < 5e4:
        return ""
    return ("R$ " + f"{abs(v) / 1e6:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".") + " mi") if v else ""


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    for w in carregar(forcar=True):
        print(f'  {w["tipo"]:<20} {w["nome"]:<16} {mi(w["fin"]):>14}  {len(w["fundos"])} fundo(s)')
