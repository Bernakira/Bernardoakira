# -*- coding: utf-8 -*-
"""Market Brief com IA (PROTÓTIPO) — passa os dados coletados pelo Claude Code do próprio usuário.

O que a IA faz (e só isso):
  1. Validar carteira: para cada notícia que citou um nome da carteira, diz se é mesmo sobre o emissor
     (confirmado / falso positivo / incerto), a gravidade para crédito e uma nota curta.
     Falso positivo -> o selo NA CARTEIRA sai do e-mail e o nome sai da tabela de exposição.
  2. Leitura do dia: 3 a 5 tópicos curtos, usando só os dados enviados, cada um citando as notícias de origem.

Garantias do script (não dependem da IA):
  - o Claude roda sem ferramentas (--tools ""), não acessa arquivos nem internet; só lê o que enviamos;
  - a resposta tem formato fixo (JSON Schema); tópico com número que não está nos dados é descartado;
  - se o Claude falhar ou demorar, o e-mail sai igual à versão sem IA;
  - entrada e resposta ficam salvas em ia\\ para auditoria.

Uso: python market_brief_ia.py [--rascunho] [--para email] [--nao-abrir]
"""
import datetime as dt
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

PASTA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PASTA)
sys.dont_write_bytecode = True  # pasta limpa: sem __pycache__
import market_brief as mn  # noqa: E402
import varredura_noite as vn  # noqa: E402
import modelos_visuais as mv  # noqa: E402
import modelos_v2 as m2  # noqa: E402
import carteira_watch as cw  # noqa: E402
import noticias as nm  # noqa: E402

E, F = mn.E, mn.F
PASTA_IA = os.path.join(PASTA, "ia")
TIMEOUT_IA = 300

SISTEMA = """Você é analista de crédito da Gestora Alfa (fictícia), gestora focada em crédito privado (FIDCs, debêntures, CRI/CRA, fundos de infraestrutura).
Recebe em JSON os dados de mercado do dia, notícias já filtradas e as notícias que o sistema associou a nomes das carteiras dos fundos.

Tarefa 1 — validar_carteira: para CADA item de "noticias_carteira", decida se a notícia é de fato sobre aquele emissor/empresa
(ou sobre um ativo dele) e não uma coincidência de nome, uma menção ao banco só como analista/fonte de projeção, ou outra empresa homônima.
  veredito: "confirmado", "falso_positivo" ou "incerto";
  gravidade (para o risco de crédito do nome): "alta" (default, RJ, vencimento antecipado, rebaixamento, liquidação),
  "media" (piora relevante, reestruturação negociada, litígio material), "baixa" (fato neutro com algum risco), "nenhuma" (notícia neutra/positiva);
  nota: no máximo 20 palavras, em português, dizendo o porquê.

Tarefa 3 — revisar_noticias: para CADA item de "noticias_por_tema", responda:
  relevante: true se a notícia importa para uma gestora de crédito privado (crédito, juros, regulação, emissores, setores dos devedores,
  macro relevante); false se for ruído (varejo/consumo pessoal, conteúdo educativo, propaganda, assunto sem efeito em crédito ou juros,
  ou repetição de outra notícia da lista com outro título). Exceção pedida pela casa: no tema "Big techs e IA", notícia material sobre
  resultados, investimento em IA/capex, dívida ou regulação das big techs É relevante; só é ruído agenda/data de divulgação,
  movimentação de carteira de terceiros ou repetição;
  motivo: até 12 palavras;
  possivel_relacao: nomes EXATOS da lista "nomes_da_carteira" com os quais a notícia tem relação indireta plausível (mesmo grupo
  econômico, setor do emissor, ativo do mesmo tipo afetado por regra nova). Lista vazia se não houver. Não repita relação óbvia por nome
  citado no título; seja conservador — só relações que um analista de crédito consideraria;
  relacao_nota: até 20 palavras explicando a relação (vazio se não houver).

Tarefa 2 — leitura_do_dia: de 3 a 5 tópicos curtos (até 35 palavras cada) sobre o que importa hoje para crédito privado e para os fundos.
Priorize alertas confirmados da carteira e fatos relevantes/assembleias de "documentos_oficiais" (fonte oficial, mais confiável que
notícia; ids começam com "d"), depois juros/curva, depois o resto. Cada tópico lista em "fontes" os ids das notícias usadas
(pode ser vazio se usar só dados de mercado).

Regras: use APENAS os dados recebidos; não traga fatos, números ou datas de fora. Copie os números exatamente como aparecem nos dados
(formato brasileiro, ex.: 13,60%). Não dê recomendação de investimento. Escreva em português, tom objetivo de relatório interno."""

ESQUEMA = {
    "type": "object",
    "properties": {
        "validar_carteira": {"type": "array", "items": {"type": "object", "properties": {
            "id": {"type": "string"},
            "veredito": {"type": "string", "enum": ["confirmado", "falso_positivo", "incerto"]},
            "gravidade": {"type": "string", "enum": ["alta", "media", "baixa", "nenhuma"]},
            "nota": {"type": "string"}}, "required": ["id", "veredito", "gravidade", "nota"]}},
        "revisar_noticias": {"type": "array", "items": {"type": "object", "properties": {
            "id": {"type": "string"},
            "relevante": {"type": "boolean"},
            "motivo": {"type": "string"},
            "possivel_relacao": {"type": "array", "items": {"type": "string"}},
            "relacao_nota": {"type": "string"}}, "required": ["id", "relevante", "motivo", "possivel_relacao", "relacao_nota"]}},
        "leitura_do_dia": {"type": "array", "items": {"type": "object", "properties": {
            "texto": {"type": "string"},
            "fontes": {"type": "array", "items": {"type": "string"}}}, "required": ["texto", "fontes"]}},
    },
    "required": ["validar_carteira", "revisar_noticias", "leitura_do_dia"],
}


# ------------------------------------------------------------------ entrada para a IA
def indexar(c):
    """Dá um id estável (n1, n2...) a cada notícia, sem repetir a mesma notícia de temas diferentes."""
    ids, k = {}, 0
    for _, lst in c["news"]:
        for i in lst:
            if i["link"] not in ids:
                k += 1
                ids[i["link"]] = f"n{k}"
            i["_id"] = ids[i["link"]]
    for k, d in enumerate(c.get("docs") or [], 1):
        d["_id"] = f"d{k}"
    return ids


def entrada(c):
    mercado = {}
    for k, (nome, lst) in c["g"].items():
        mercado[nome] = [{"ativo": i["nome"], "ultimo": mv.preco(i), "dia": vn.var(i, "dia")[0], "mes": vn.var(i, "mes")[0], "ano": vn.var(i, "ano")[0]}
                         for i in lst if i["d"]]
    linhas, d0, d1 = vn.curva_linhas(c["curva"])
    curva = {"data": f"{d0:%d/%m/%Y}" if d0 else None, "comparada_com": f"{d1:%d/%m/%Y}" if d1 else None,
             "vertices": [{"prazo": n, "pre": vn.tx(p), "var_dia": "—" if df is None else f"{df:+.0f} bps".replace("+", "+").replace("-", "−"),
                           "ipca_mais": vn.tx(r), "implicita": vn.tx(imp)} for n, du, p, df, r, imp in linhas]}
    ano, frows, fdata = c["focus"]
    focus = {"data": fdata, "anos": [ano, ano + 1], "medianas": [{"indicador": k, str(ano): mv.fnum(x), str(ano + 1): mv.fnum(y)} for k, x, y in frows]}
    juros = [{"indicador": k, "valor": v, "ref": ref} for k, v, ref in c["juros"]]

    def nota(i):
        return {"id": i["_id"], "titulo": i["titulo"], "fonte": i["fonte"], "ha": nm.ha_quanto(i["quando"]), "risco_por_palavra_chave": bool(i.get("risco"))}

    vistos, cart = set(), []
    for _, lst in c["news"]:
        for i in lst:
            if i.get("carteira") and i["_id"] not in vistos:
                vistos.add(i["_id"])
                cart.append(dict(nota(i), nomes_associados=[{"nome": h["nome"], "tipo": h["tipo"], "qtd_fundos": len(h["fundos"]),
                                                             "exposicao": cw.mi(h["fin"]) or "abaixo de R$ 0,05 mi"} for h in i["carteira"]]))
    temas = {tt["nome"]: [nota(i) for i in lst[:5]] for tt, lst in c["news"] if lst and tt["id"] != "carteira"}
    # nomes da carteira: só nome e tipo, em ordem alfabética (sem valores, sem fundos, sem ordem de tamanho)
    nomes = sorted({(h["nome"], h["tipo"]) for h in cw.carregar()})
    docs = [{"id": d["_id"], "nome": d["nome"], "entidade": d["entidade"], "documento": d["tipo"], "fonte": d["fonte"],
             "data": f'{d["quando"]:%d/%m/%Y}', "qtd_fundos": len(d["fundos"])} for d in (c.get("docs") or [])]
    return {"data": f"{c['agora']:%d/%m/%Y %H:%M}", "resumo_automatico": m2.resumo(c), "mercado": mercado, "curva_anbima_pre": curva,
            "focus": focus, "juros_brasil": juros, "noticias_carteira": cart, "noticias_por_tema": temas,
            "documentos_oficiais": docs, "nomes_da_carteira": [{"nome": n, "tipo": t} for n, t in nomes]}


# ------------------------------------------------------------------ chamada ao Claude
def achar_claude():
    exe = shutil.which("claude")
    if exe:
        return exe
    cands = glob.glob(os.path.expanduser(r"~\.vscode\extensions\anthropic.claude-code-*\resources\native-binary\claude.exe"))

    def versao(p):
        m = re.search(r"claude-code-(\d+)\.(\d+)\.(\d+)", p)
        return tuple(int(x) for x in m.groups()) if m else (0,)
    return max(cands, key=versao) if cands else None


def perguntar_claude(dados, log):
    exe = achar_claude()
    if not exe:
        log("Claude Code não encontrado — seguindo sem IA.")
        return None
    cmd = [exe, "-p", "--tools", "", "--output-format", "json", "--json-schema", json.dumps(ESQUEMA),
           "--no-session-persistence", "--system-prompt", SISTEMA]
    texto = "Dados do dia (JSON):\n" + json.dumps(dados, ensure_ascii=False, indent=1)
    try:
        r = subprocess.run(cmd, input=texto, capture_output=True, text=True, encoding="utf-8", timeout=TIMEOUT_IA,
                           cwd=tempfile.gettempdir())  # pasta neutra: sem CLAUDE.md/memórias de projeto
    except subprocess.TimeoutExpired:
        log(f"Claude passou de {TIMEOUT_IA}s — seguindo sem IA.")
        return None
    bruto = r.stdout.strip()
    if r.returncode != 0 or not bruto:
        log(f"Claude retornou erro {r.returncode}: {(r.stderr or bruto)[:400]}")
        return None
    try:
        env = json.loads(bruto)
        if env.get("is_error"):
            log("Claude retornou erro: " + str(env.get("result"))[:400])
            return None
        out = env.get("structured_output")
        if out is None:
            res = env.get("result", "")
            m = re.search(r"\{.*\}", res, re.S)
            out = json.loads(m.group(0)) if m else None
        return {"resposta": out, "custo_usd": env.get("total_cost_usd"), "duracao_ms": env.get("duration_ms"), "modelo": env.get("modelUsage") and list(env["modelUsage"])}
    except Exception as e:  # noqa: BLE001
        log(f"Resposta do Claude ilegível ({e}) — seguindo sem IA.")
        return None


# ------------------------------------------------------------------ checagens do script sobre a resposta
RX_NUM = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+,\d+")


def numeros_ok(texto, base):
    """Todo número com casa decimal/milhar citado pela IA tem de existir nos dados enviados."""
    faltam = [n for n in RX_NUM.findall(texto) if n not in base]
    return not faltam, faltam


def aplicar(c, ia, dados, log):
    """Aplica a validação nas notícias (in-place) e devolve os tópicos da leitura já checados."""
    resp = (ia or {}).get("resposta") or {}
    links = {i["_id"]: i for _, lst in c["news"] for i in lst}  # antes dos filtros: a Leitura pode citar qualquer uma
    links.update({d["_id"]: d for d in (c.get("docs") or [])})  # e os documentos oficiais (fonte = Fundos.Net/CVM)
    ids_validos = {i["id"] for i in dados["noticias_carteira"]}
    por_id = {v["id"]: v for v in resp.get("validar_carteira", []) if v.get("id") in ids_validos}
    faltou = ids_validos - set(por_id)
    if faltou:
        log(f"IA não validou {len(faltou)} notícia(s) da carteira: {sorted(faltou)} (ficam como estão).")
    descartes = []
    for _, lst in c["news"]:
        for i in lst:
            v = por_id.get(i.get("_id"))
            if not v:
                continue
            i["ia"] = v
            if v["veredito"] == "falso_positivo" and i.get("carteira"):
                descartes.append((i["titulo"], [h["nome"] for h in i["carteira"]], v["nota"]))
                i["ia_descartado"] = i["carteira"]
                i["carteira"] = []
    # o mesmo item pode aparecer em vários temas: deduplica descartes pelo título
    descartes = list({t: (t, n, nt) for t, n, nt in descartes}.values())
    for tt, lst in c["news"]:
        if tt["id"] == "carteira":  # falso positivo sai da lista da carteira (e do resumo automático)
            lst[:] = [i for i in lst if i.get("carteira")]

    # revisão das notícias por tema
    ids_tema = {i["id"] for v in dados["noticias_por_tema"].values() for i in v}
    nomes_ok = {n["nome"] for n in dados["nomes_da_carteira"]}
    rev = {r["id"]: r for r in resp.get("revisar_noticias", []) if r.get("id") in ids_tema}
    if ids_tema - set(rev):
        log(f"IA não revisou {len(ids_tema - set(rev))} notícia(s) por tema (ficam como estão).")
    irrelevantes, relacoes = {}, 0
    for tt, lst in c["news"]:
        if tt["id"] == "carteira":
            continue
        mantem = []
        for k, i in enumerate(lst):
            r = rev.get(i.get("_id"))
            if r and not r["relevante"] and not i.get("carteira") and k < 5:
                irrelevantes[i["_id"]] = (i["titulo"], r["motivo"])
                continue
            if r:
                ja = {h["nome"] for h in i.get("carteira", [])}
                rel = [n for n in r.get("possivel_relacao", []) if n in nomes_ok and n not in ja]  # só nomes que existem de fato
                inventados = [n for n in r.get("possivel_relacao", []) if n not in nomes_ok]
                if inventados:
                    log(f"Relação ignorada (nome fora da carteira): {inventados} em {i['_id']}")
                if rel:
                    i["ia_rel"] = {"nomes": rel, "nota": r.get("relacao_nota", "")}
                    relacoes += 1
            mantem.append(i)
        lst[:] = mantem
    log(f"Revisão: {len(rev)} notícia(s) revisadas, {len(irrelevantes)} descartada(s) como irrelevantes, {relacoes} com possível relação.")
    for _id, (tit, mot) in irrelevantes.items():
        log(f"  irrelevante {_id}: {tit} — {mot}")

    base = json.dumps(dados, ensure_ascii=False)
    leitura = []
    for tp in resp.get("leitura_do_dia", [])[:5]:
        ok, faltam = numeros_ok(tp["texto"], base)
        if not ok:
            log(f"Tópico descartado (número fora dos dados: {faltam}): {tp['texto']}")
            continue
        leitura.append((tp["texto"], [links[f] for f in tp.get("fontes", []) if f in links]))
    return leitura, descartes, por_id, list(irrelevantes.values())


# ------------------------------------------------------------------ e-mail
GRAV = {"alta": ("ALTA", "crit"), "media": ("MÉDIA", "crit"), "baixa": ("BAIXA", "ink2"), "nenhuma": ("SEM RISCO", "ink2")}


class EmailIA(mn.EmailLado):
    def __init__(self, c, op, im, usar_cid, leitura, descartes, por_id, irrelevantes, ia_ok):
        super().__init__(c, op, im, usar_cid)
        self.leitura, self.descartes, self.por_id, self.irrelevantes, self.ia_ok = leitura, descartes, por_id, irrelevantes, ia_ok

    def badge(self, i):
        out = super().badge(i)
        rel = i.get("ia_rel")
        if rel:
            t = self.t
            out += (f' <span style="border:1px solid {t["ouro"]};color:{t["ink"]};{F}font-size:11px;font-weight:600;padding:0 6px;'
                    f'border-radius:4px;white-space:nowrap;">POSSÍVEL RELAÇÃO · {E(", ".join(rel["nomes"][:3]))}</span>'
                    f'<div style="{F}font-size:11.5px;color:{t["ink2"]};padding-top:3px;"><span style="color:{t["ouro"]};font-weight:700;">IA</span>'
                    f' · {E(rel["nota"])}</div>')
        v = i.get("ia")
        if v and v["veredito"] != "falso_positivo" and i.get("carteira"):
            t = self.t
            rot, cor = GRAV.get(v["gravidade"], ("", "ink2"))
            ver = "confirmado" if v["veredito"] == "confirmado" else "incerto"
            out += (f'<div style="{F}font-size:11.5px;color:{t["ink2"]};padding-top:3px;">'
                    f'<span style="color:{t["ouro"]};font-weight:700;">IA</span> · {ver} · '
                    f'<span style="color:{t[cor]};font-weight:700;">{rot}</span> — {E(v["nota"])}</div>')
        return out

    def leitura_bloco(self):
        t = self.t
        if not self.ia_ok:
            corpo = f'<div style="{F}font-size:13px;color:{t["ink2"]};">A análise por IA não rodou hoje; o restante do e-mail é o padrão.</div>'
        else:
            itens = ""
            for k, (txt, fontes) in enumerate(self.leitura):
                refs = " ".join(f'<a href="{E(f["link"])}" style="color:{t["ink2"]};text-decoration:underline;">{E(f["fonte"])}</a>' for f in fontes[:3])
                itens += (f'<tr><td valign="top" width="18" style="{F}font-size:15px;color:{t["ouro"]};padding:7px 0;font-weight:700;">›</td>'
                          f'<td style="{F}font-size:13.5px;line-height:1.55;color:{t["ink"]};padding:7px 0;'
                          f'{"border-top:1px solid " + t["grid"] + ";" if k else ""}">{E(txt)}'
                          + (f'<div style="font-size:11.5px;color:{t["ink2"]};padding-top:2px;">Fontes: {refs}</div>' if refs else "") + '</td></tr>')
            n_conf = sum(1 for v in self.por_id.values() if v["veredito"] == "confirmado")
            n_inc = sum(1 for v in self.por_id.values() if v["veredito"] == "incerto")
            val = (f'<div style="{F}font-size:12px;color:{t["ink2"]};padding-top:10px;border-top:1px solid {t["grid"]};margin-top:6px;">'
                   f'<b style="color:{t["ink"]};">Validação da carteira:</b> {n_conf} confirmada(s), {n_inc} incerta(s), {len(self.descartes)} descartada(s) como falso positivo')
            if self.descartes:
                val += "<br>" + "<br>".join(f'– {E(", ".join(n))}: “{E(tit[:90])}{"…" if len(tit) > 90 else ""}” — {E(nt)}' for tit, n, nt in self.descartes)
            n_rel = len({i["_id"] for _, l in self.c["news"] for i in l if i.get("ia_rel")})
            val += (f'<br><b style="color:{t["ink"]};">Revisão das notícias:</b> {len(self.irrelevantes)} retirada(s) por não ter relação com o nosso negócio'
                    f'{" (" + "; ".join(E(m) for _, m in self.irrelevantes[:6]) + ")" if self.irrelevantes else ""}; '
                    f'{n_rel} com possível relação indireta com a carteira (selo POSSÍVEL RELAÇÃO).')
            val += "</div>"
            corpo = f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{itens}</table>{val}'
        tit = (f'<div style="{F}font-size:15px;font-weight:800;color:{t["ink"]};margin-bottom:4px;">Leitura do dia'
               f'<span style="font-weight:400;color:{t["ink2"]};font-size:12px;">&nbsp;&nbsp;análise gerada por IA (Claude) a partir dos dados abaixo — conferir antes de usar</span></div>')
        return f'<tr><td>{self.bloco(tit + corpo, borda=t["ouro"])}</td></tr><tr><td height="{self.GAP}"></td></tr>'

    def topo(self):
        return super().topo() + self.leitura_bloco()  # a Leitura do dia entra logo abaixo do cabeçalho


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    os.makedirs(PASTA_IA, exist_ok=True)
    os.makedirs(mn.SAIDA, exist_ok=True)
    mn.arquivar_saida()
    agora = dt.datetime.now()
    log_arq = os.path.join(PASTA_IA, f"ia_{agora:%Y-%m-%d_%H%M}.log")

    def log(msg):
        print(msg)
        with open(log_arq, "a", encoding="utf-8") as f:
            f.write(f"{dt.datetime.now():%H:%M:%S} {msg}\n")

    mn.aplicar_foco()
    c = vn.coletar()
    mn.anexar_documentos(c, log)
    indexar(c)
    dados = entrada(c)
    with open(os.path.join(PASTA_IA, f"entrada_{agora:%Y-%m-%d_%H%M}.json"), "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    log(f"Enviando ao Claude: {len(dados['noticias_carteira'])} notícias da carteira, {sum(len(v) for v in dados['noticias_por_tema'].values())} por tema.")
    ia = perguntar_claude(dados, log)
    if ia:
        with open(os.path.join(PASTA_IA, f"resposta_{agora:%Y-%m-%d_%H%M}.json"), "w", encoding="utf-8") as f:
            json.dump(ia, f, ensure_ascii=False, indent=1)
        log(f"Claude respondeu em {(ia.get('duracao_ms') or 0) / 1000:.0f}s (modelo {ia.get('modelo')}, custo equivalente US$ {ia.get('custo_usd')}).")
    leitura, descartes, por_id, irrelevantes = aplicar(c, ia, dados, log)
    log(f"Leitura: {len(leitura)} tópico(s); validação: {len(por_id)} notícia(s), {len(descartes)} falso(s) positivo(s).")

    op = dict(mn.OPCOES["C"])
    base = f"market_brief_IA_{c['agora']:%Y-%m-%d}"
    pasta_img = os.path.join(mn.SAIDA, base + "_img")
    shutil.rmtree(pasta_img, ignore_errors=True)
    args = (leitura, descartes, por_id, irrelevantes, bool(ia and ia.get("resposta")))
    previa = EmailIA(c, op, mn.Imagens(pasta_img), False, *args).html()
    arq = os.path.join(mn.SAIDA, base + ".html")
    with open(arq, "w", encoding="utf-8") as f:
        f.write(previa)
    print("prévia ->", arq)
    if "--pdf" in sys.argv:
        mn.salvar_pdf(arq)
    if "--rascunho" in sys.argv:
        im2 = mn.Imagens(pasta_img)
        html = EmailIA(c, op, im2, True, *args).html()
        para = sys.argv[sys.argv.index("--para") + 1] if "--para" in sys.argv else mn.PARA_PADRAO
        mn.salvar_rascunho(html, im2.lista, "[Protótipo IA] " + mn.assunto(c), para)
        print("rascunho salvo para", para, "(não enviado)")
    if "--nao-abrir" not in sys.argv:
        os.startfile(arq)


if __name__ == "__main__":
    main()
