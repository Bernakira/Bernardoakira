# -*- coding: utf-8 -*-
"""
Fonte de dados FICTÍCIA do BackAPP.

Gera, de forma determinística para cada data, o mesmo formato que a versão de produção lê das
ferramentas da rotina (estado do envio, carteiras aprovadas, batimento e verificador).
Todos os fundos, marcas e números são inventados.
"""
from __future__ import annotations

import random
from datetime import date, datetime, timedelta

# (nome, marca, perfil): perfil define a rentabilidade típica
FUNDOS = [
    ("Aurora Renda Fixa CP FIM", "ALFA", "credito"),
    ("Boreal FIDC Multissetorial", "ALFA", "fidc"),
    ("Cedro Ações FIA", "ALFA", "acoes"),
    ("Duna FIC FIM", "ALFA", "multi"),
    ("Estuário Previdência RF", "BETA", "prev"),
    ("Farol Multimercado", "BETA", "multi"),
    ("Granito Infra Incentivado", "ALFA", "infra"),
    ("Horizonte FIDC Sênior", "BETA", "fidc"),
    ("Ipê Crédito Estruturado", "BETA", "fidc"),
    ("Jade Juro Real IMA-B 5", "ALFA", "juro_real"),
    ("Lagoa CDI Infra", "ALFA", "infra"),
    ("Monte Crédito Imobiliário FII", "BETA", "credito"),
    ("Nascente FIDC Mezanino", "BETA", "fidc_mez"),
    ("Orla Premium RF CP", "ALFA", "credito"),
    ("Pampa Previdência CP", "BETA", "prev"),
    ("Quartzo Total Return", "ALFA", "multi"),
]

CDI_DIA = 0.0505   # % ao dia (≈ 13,5% a.a.)
PERFIL = {  # (média em múltiplos do CDI, desvio diário em %)
    "credito": (1.10, 0.01), "fidc": (1.20, 0.008), "fidc_mez": (1.45, 0.02), "prev": (0.98, 0.01),
    "multi": (1.00, 0.25), "acoes": (1.0, 1.2), "infra": (0.85, 0.12), "juro_real": (0.9, 0.18),
}


def _rng(*chave) -> random.Random:
    return random.Random("|".join(map(str, chave)))


def dia_util_anterior(d: date) -> date:
    d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _ret_dia(perfil: str, d: date, nome: str) -> float:
    m, s = PERFIL[perfil]
    return CDI_DIA * m + _rng(nome, d).gauss(0, s)


def _acum(perfil: str, nome: str, ini: date, fim: date) -> float:
    """Rentabilidade acumulada (%) entre ini (exclusive) e fim (inclusive), dias úteis."""
    f, d = 1.0, ini
    while d < fim:
        d += timedelta(days=1)
        if d.weekday() < 5:
            f *= 1 + _ret_dia(perfil, d, nome) / 100
    return (f - 1) * 100


def _rentab(nome: str, perfil: str, d: date) -> dict:
    r = _rng("pl", nome)
    dia = _ret_dia(perfil, d, nome)
    mes = _acum(perfil, nome, d.replace(day=1) - timedelta(days=1), d)
    sem_ini = date(d.year, 1 if d.month <= 6 else 7, 1) - timedelta(days=1)
    semestre = _acum(perfil, nome, sem_ini, d)
    ano = _acum(perfil, nome, date(d.year - 1, 12, 31), d)
    semana = _acum(perfil, nome, d - timedelta(days=7), d)
    du_mes = max(1, sum(1 for i in range((d - d.replace(day=1)).days + 1) if (d.replace(day=1) + timedelta(i)).weekday() < 5))
    du_ano = max(1, sum(1 for i in range(d.timetuple().tm_yday) if (date(d.year, 1, 1) + timedelta(i)).weekday() < 5))
    cdi = lambda n: ((1 + CDI_DIA / 100) ** n - 1) * 100  # noqa: E731
    return {"pl": r.uniform(15e6, 1.2e9), "cota": r.uniform(1.0, 6.0) * (1 + ano / 100),
            "dia": dia, "semana": semana, "mes": mes, "semestre": semestre, "ano": ano,
            "cdi_dia": dia / CDI_DIA * 100, "cdi_mes": mes / cdi(du_mes) * 100, "cdi_ano": ano / cdi(du_ano) * 100}


def _etapa(nome: str, d: date) -> str:
    """Datas passadas: quase tudo enviado. Última data útil: avança com a hora do dia."""
    r = _rng("etapa", nome, d)
    if d < dia_util_anterior(date.today()):
        return "divergente" if r.random() < 0.03 else "enviada"
    hora = datetime.now().hour + datetime.now().minute / 60
    progresso = min(1.0, max(0.0, (hora - 8) / 6))     # 8h → 14h
    x = r.random()
    progresso = max(progresso, 0.55)                    # a demonstração sempre mostra todas as etapas
    if x < progresso * 0.62:
        return "enviada"
    if x < progresso * 0.78:
        return "aprovada"
    if x < progresso * 0.92:
        return "chegou"
    if x < progresso:
        return "divergente"
    return "aguardando"


def _quando(nome: str, d: date) -> str:
    r = _rng("hora", nome, d)
    base = datetime.combine(d + timedelta(days=1 if d.weekday() < 4 else 3), datetime.min.time())
    return (base + timedelta(hours=8, minutes=r.randint(10, 360))).isoformat(timespec="seconds")


# ---------------------------------------------------------------- mesmas funções da versão de produção
def painel_dia(d: date) -> dict:
    linhas = []
    for nome, marca, perfil in FUNDOS:
        et = _etapa(nome, d)
        salva = et in ("aprovada", "enviada")
        envio = {"principal": {"estado": "enviado", "quando": _quando(nome, d), "detalhe": ""}} if et == "enviada" else (
            {"principal": {"estado": "carteira_divergente", "quando": _quando(nome, d), "detalhe": "cota zerada no arquivo"}}
            if et == "divergente" else {})
        linhas.append({"fundo": nome, "conta": marca, "origem": "ADMIN", "salva": salva, "chegou": et != "aguardando",
                       "etapa": et, "envio": envio, "rentab": _rentab(nome, perfil, d) if salva else None})
    cont: dict = {}
    for l in linhas:
        cont[l["etapa"]] = cont.get(l["etapa"], 0) + 1
    return {"data": d.isoformat(), "fundos": linhas, "contagem": cont, "total": len(linhas),
            "batimento": relatorios_batimento()[:1], "modo": "demo"}


def painel_fundos(d: date) -> dict:
    return {"data": d.isoformat(), "fundos": [{"fundo": n, "conta": m, **_rentab(n, p, d)} for n, m, p in FUNDOS]}


def monitor_envio() -> dict:
    agora = datetime.now()
    ev = []
    d = dia_util_anterior(date.today())
    for nome, _, _ in FUNDOS:
        et = _etapa(nome, d)
        if et in ("enviada", "divergente"):
            q = _quando(nome, d)
            if q <= agora.isoformat():
                ev.append({"quando": q, "fundo": nome, "data": d.isoformat(), "tipo": "principal",
                           "estado": "enviado" if et == "enviada" else "carteira_divergente",
                           "detalhe": "e-mail confirmado nos Enviados" if et == "enviada" else "cota zerada no arquivo"})
    ev.sort(key=lambda e: e["quando"], reverse=True)
    return {"ciclo": {"modo": "envio", "fundos": len(FUNDOS), "dias": [d.isoformat()] * 5,
                      "quando": (agora - timedelta(seconds=20)).isoformat(timespec="seconds")},
            "idade_s": 20, "eventos": ev}


def relatorios_batimento() -> list[dict]:
    agora = datetime.now()
    return [{"nome": f"batimento_pre_aprovacao_{agora:%Y%m%d}_{i}.html", "caminho": f"demo:batimento:{i}",
             "quando": (agora - timedelta(hours=i)).strftime("%d/%m %H:%M")} for i in range(3)]


def verificador() -> dict:
    agora = datetime.now()
    return {"resumo": {"hora": "07:15:00", "falha": 1, "atencao": 1, "conhecida": 2, "ok": 9, "log": "demo"},
            "relatorios": [{"nome": f"verificacao_{agora:%Y%m%d}_0715.html", "caminho": "demo:verificador:0",
                            "quando": agora.strftime("%d/%m 07:15")}]}


# ---------------------------------------------------------------- relatórios de exemplo (HTML)
_CSS = ("body{font:14px Segoe UI,system-ui,sans-serif;margin:28px;color:#14202c}h1{font-size:20px}"
        "table{border-collapse:collapse;width:100%}td,th{padding:8px 10px;border-bottom:1px solid #e4e8ee;text-align:left}"
        ".ok{color:#16a06a}.wa{color:#d98a14}.er{color:#e04b3c}.mut{color:#6c7a89}")


def relatorio_html(chave: str) -> str:
    if chave.startswith("demo:verificador"):
        itens = [("er", "Falhou", "Abertura dos fundos", "Rodando há 1h05: provavelmente travada."),
                 ("wa", "Atenção", "Relatório de caixa", "Terminou, mas 2 fundos sem saldo."),
                 ("mut", "Falha conhecida", "Limpeza de pasta", "Script removido; decisão de não mexer."),
                 ("mut", "Falha conhecida", "Caixa (segunda base)", "Erro conhecido, em correção."),
                 *[("ok", "OK", n, "Rodou hoje e terminou sem erro.") for n in
                   ("Iniciar dia", "Consolidador", "Envio de carteiras", "Coleta", "Batimento", "Cotas", "Verificador 13h",
                    "Backup", "Monitor de API")]]
        linhas = "".join(f"<tr><td class='{c}'><b>{s}</b></td><td>{n}</td><td class='mut'>{d}</td></tr>" for c, s, n, d in itens)
        return f"<html><head><meta charset='utf-8'><style>{_CSS}</style></head><body><h1>Verificação da rotina — 07:15</h1><p class='mut'>Somente leitura · dados fictícios</p><table>{linhas}</table></body></html>"
    d = dia_util_anterior(date.today())
    linhas = ""
    for nome, _, _ in FUNDOS:
        et = _etapa(nome, d)
        if et == "aguardando":
            continue
        st = ("er", "Divergente", "Cota zerada no arquivo do administrador") if et == "divergente" else (
            ("wa", "Atenção", "Preço de debênture 0,6% fora da referência") if _rng("at", nome, d).random() < 0.2 else
            ("ok", "OK", "PL fecha; posições e preços conferidos"))
        linhas += f"<tr><td>{nome}</td><td class='{st[0]}'><b>{st[1]}</b></td><td class='mut'>{st[2]}</td></tr>"
    return (f"<html><head><meta charset='utf-8'><style>{_CSS}</style></head><body><h1>Batimento de carteiras — {d:%d/%m/%Y}</h1>"
            f"<p class='mut'>5 checagens: fechamento do PL, posição, preços, provisões e passivo · dados fictícios</p>"
            f"<table><tr><th>Fundo</th><th>Status</th><th>Detalhe</th></tr>{linhas}</table></body></html>")
