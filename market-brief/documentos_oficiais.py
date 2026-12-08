# -*- coding: utf-8 -*-
"""Documentos oficiais dos nomes da carteira, publicados desde o último pregão.

Fontes (públicas, só leitura):
  - Fundos.Net (B3/CVM): fatos relevantes, assembleias, regulamentos, relatórios de rating e comunicados dos FIDCs/fundos
    investidos, consultados pelo CNPJ que está na própria carteira aprovada;
  - CVM Dados Abertos (IPE): fatos relevantes e comunicados ao mercado das companhias abertas que temos
    (emissores de debêntures/LF e ações).
Informes periódicos (mensal, trimestral) ficam de fora: são rotina, não notícia.
"""
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

import requests

PASTA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PASTA)
import carteira_watch as cw  # noqa: E402

CACHE = os.path.join(PASTA, "cache")
UA = {"User-Agent": "Mozilla/5.0"}
FNET = "https://fnet.bmfbovespa.com.br/fnet/publico"
IPE = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{ano}.zip"
FORA_FNET = {"Informes Periódicos"}
CATEG_IPE = {"Fato Relevante", "Comunicado ao Mercado", "Aviso aos Acionistas"}


# ------------------------------------------------------------------ FIDCs/fundos investidos (Fundos.Net)
def fundos_investidos():
    """CNPJ -> {nome, classes, fundos}. Na produção vem das carteiras aprovadas; aqui, de dados/fundos_investidos.json
    (vazio por padrão: a carteira é fictícia). Formato: {"<cnpj 14 dígitos>": {"nome": .., "classes": [..], "fundos": [..], "fin": 0}}."""
    arq = os.path.join(PASTA, "dados", "fundos_investidos.json")
    if not os.path.exists(arq):
        return {}
    with open(arq, encoding="utf-8") as f:
        return json.load(f)


def _fnet(sessao, cnpj, n=15):
    r = sessao.get(f"{FNET}/pesquisarGerenciadorDocumentosDados", timeout=30,
                   params={"d": 0, "s": 0, "l": n, "o[0][dataEntrega]": "desc", "cnpjFundo": cnpj})
    r.raise_for_status()
    return r.json().get("data") or []


def docs_fundos(desde, log=print):
    fundos = fundos_investidos()
    s = requests.Session()
    s.headers.update(UA)
    s.get(f"{FNET}/abrirGerenciadorDocumentosCVM", timeout=30)
    out, falhas = [], 0
    with ThreadPoolExecutor(8) as ex:
        res = {cnpj: ex.submit(_fnet, s, cnpj) for cnpj in fundos}
    for cnpj, fut in res.items():
        try:
            docs = fut.result()
        except Exception:  # noqa: BLE001
            falhas += 1
            continue
        for d in docs:
            quando = dt.datetime.strptime(d["dataEntrega"], "%d/%m/%Y %H:%M")
            if quando < desde or d.get("categoriaDocumento") in FORA_FNET:
                continue
            partes = [d.get("categoriaDocumento"), d.get("tipoDocumento"), d.get("especieDocumento")]
            tipo = " · ".join(dict.fromkeys(p.strip() for p in partes if p and p.strip()))
            nome, ent = fundos[cnpj]["nome"], (d.get("descricaoFundo") or "").strip()
            if len(nome) < 5 and ent:  # nome curto/ambíguo na carteira (ex.: "Cr", "Fgts"): usa o nome oficial resumido
                curto = re.sub(r"FUNDO DE INVESTIMENTO EM DIREITOS CREDIT[OÓ]RIOS|(DE\s+)?RESPONSABILIDADE\s+(I?LIMITADA)|"
                               r"\bDE\s*$|\s+", " ", ent.upper())
                curto = re.sub(r"\s+", " ", re.sub(r"\bDE\s*$", "", curto.strip())).strip()
                nome = "FIDC " + curto.title() if curto else ent.title()[:40]
            out.append({"fonte": "Fundos.Net", "nome": nome, "entidade": ent,
                        "tipo": tipo, "categoria": d.get("categoriaDocumento") or "", "quando": quando,
                        "link": f"{FNET}/exibirDocumento?id={d['id']}", "fundos": fundos[cnpj]["fundos"]})
    if falhas:
        log(f"Fundos.Net: {falhas} consulta(s) falharam de {len(fundos)}.")
    return out


# ------------------------------------------------------------------ companhias abertas (CVM IPE)
def _chave(nome):
    return re.sub(r"\s*\(.*?\)", "", cw.norm(nome)).strip()


def docs_companhias(desde, log=print):
    nomes = {}
    for h in cw.carregar():
        if h["tipo"] in ("Emissor (crédito)", "Ação/BDR"):
            k = _chave(h["nome"])
            if len(k) >= 3:
                nomes.setdefault(k, h)
    try:
        r = requests.get(IPE.format(ano=dt.date.today().year), headers=UA, timeout=120)
        r.raise_for_status()
        z = zipfile.ZipFile(io.BytesIO(r.content))
        texto = z.read(z.namelist()[0]).decode("latin-1")
    except Exception as e:  # noqa: BLE001
        log(f"CVM IPE indisponível ({e}).")
        return []
    out = []
    for row in csv.DictReader(io.StringIO(texto), delimiter=";"):
        if row.get("Categoria") not in CATEG_IPE:
            continue
        try:
            quando = dt.datetime.strptime(row["Data_Entrega"][:10], "%Y-%m-%d")
        except (KeyError, ValueError):
            continue
        if quando.date() < desde.date():
            continue
        emp = cw.norm(row.get("Nome_Companhia", ""))
        h = next((h for k, h in nomes.items() if emp == k or emp.startswith(k + " ")), None)
        if not h:
            continue
        assunto = (row.get("Assunto") or "").strip()
        out.append({"fonte": "CVM", "nome": h["nome"], "entidade": row.get("Nome_Companhia", "").strip(),
                    "tipo": row["Categoria"] + (f" · {assunto}" if assunto else ""), "categoria": row["Categoria"],
                    "quando": quando, "link": row.get("Link_Download", ""), "fundos": h.get("fundos", [])})
    return out


# ------------------------------------------------------------------ junta tudo
PESO = {"Fato Relevante": 0, "Comunicado ao Mercado": 1, "Assembleia": 2, "Relatórios": 3, "Aviso aos Acionistas": 3, "Regulamento": 4}


def coletar(desde, log=print):
    with ThreadPoolExecutor(2) as ex:
        f1, f2 = ex.submit(docs_fundos, desde, log), ex.submit(docs_companhias, desde, log)
        docs = f1.result() + f2.result()
    vistos, out = set(), []
    for d in sorted(docs, key=lambda d: (PESO.get(d["categoria"], 5), -d["quando"].timestamp())):
        if d["link"] not in vistos:
            vistos.add(d["link"])
            out.append(d)
    return out


def ultimo_pregao(hoje=None):
    """Início (00:00) do último dia útil antes de hoje — calendário da B3 via more_news.dia_sem_pregao."""
    import market_brief as mn
    d = (hoje or dt.date.today()) - dt.timedelta(days=1)
    while mn.dia_sem_pregao(d):
        d -= dt.timedelta(days=1)
    return dt.datetime.combine(d, dt.time())


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    desde = ultimo_pregao()
    for d in coletar(desde):
        print(f'{d["quando"]:%d/%m %H:%M} | {d["fonte"]} | {d["nome"]} | {d["tipo"]} | {len(d["fundos"])} fundo(s)')
