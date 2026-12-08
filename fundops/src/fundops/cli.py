"""Linha de comando: `python -m fundops <comando>` (ou `fundops <comando>` se instalado)."""

from __future__ import annotations

import argparse
import logging
import shutil
import sys
from datetime import date

from fundops.abertura import gerar_abertura
from fundops.aprovacao import aprovar
from fundops.batimento import executar_batimento, salvar_relatorio
from fundops.coleta import FonteSimulada, coletar
from fundops.config import Pastas, pastas_padrao
from fundops.consolidador import consolidar
from fundops.envio import PastaEml, Smtp, confirmar_envio_manual, rodar_monitor
from fundops.fontes import Fontes
from fundops.gerar_dados import D0_PADRAO, MARCADOR, gerar
from fundops.modelos import Status
from fundops import verificador

log = logging.getLogger("fundops")


def configurar_log(pastas: Pastas) -> None:
    pastas.logs.mkdir(parents=True, exist_ok=True)
    raiz = logging.getLogger()
    for h in list(raiz.handlers):
        raiz.removeHandler(h)
        h.close()
    raiz.setLevel(logging.INFO)
    arquivo = logging.FileHandler(pastas.logs / f"fundops_{date.today():%Y%m%d}.log", encoding="utf-8")
    arquivo.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    raiz.addHandler(arquivo)


def data_padrao(pastas: Pastas) -> date:
    """Data mais recente com carteiras (portal, entrada ou aprovadas); senão, hoje."""
    datas = []
    for pasta in (pastas.fonte_admin, pastas.entrada, pastas.aprovadas):
        if pasta.exists():
            for sub in pasta.iterdir():
                try:
                    datas.append(date.fromisoformat(sub.name))
                except ValueError:
                    pass
    return max(datas) if datas else date.today()


# ---------------- comandos ----------------

def cmd_gerar_dados(pastas: Pastas, d: date, args) -> int:
    if pastas.base.exists() and any(pastas.base.iterdir()) and not args.sobrescrever:
        print(f"A pasta {pastas.base} não está vazia. Use --sobrescrever para gerar por cima.")
        return 1
    configurar_log(pastas)
    gerar(pastas, d)
    print(f"Dados fictícios gerados em {pastas.base} (D0 = {d:%d/%m/%Y}).")
    return 0


def cmd_coletar(pastas: Pastas, d: date, args) -> int:
    r = coletar(pastas, d, FonteSimulada(pastas), Fontes(pastas).fundos())
    print(f"Coleta de {d:%d/%m/%Y}: {len(r.baixadas)} baixadas, {len(r.falhas)} falhas, "
          f"{len(r.ja_aprovadas)} já aprovadas.")
    for codigo, motivo in r.falhas.items():
        print(f"  FALHA  {codigo}: {motivo}")
    return 0


def cmd_batimento(pastas: Pastas, d: date, args) -> int:
    resultados = executar_batimento(pastas, d)
    destino = salvar_relatorio(pastas, d, resultados)
    print(f"Batimento de {d:%d/%m/%Y}: {len(resultados)} carteiras.")
    for r in sorted(resultados, key=lambda x: (-x.status.peso, x.fundo.codigo)):
        print(f"  {r.status.rotulo:<11} {r.fundo.codigo}")
    print(f"Tela: {destino}")
    return 0


def cmd_aprovar(pastas: Pastas, d: date, args) -> int:
    resultados = executar_batimento(pastas, d)
    decisoes = aprovar(pastas, d, resultados, forcar=args.forcar)
    print(f"Aprovação de {d:%d/%m/%Y}:")
    for x in decisoes:
        print(f"  {x.decisao:<11} {x.fundo}: {x.motivo}")
    return 0


def cmd_enviar(pastas: Pastas, d: date, args) -> int:
    transporte = Smtp.do_ambiente() if args.smtp else PastaEml(pastas.saida / "emails" / d.isoformat())
    itens = rodar_monitor(pastas, d, transporte, intervalo_s=args.intervalo)
    if not itens:
        print("Nada novo para enviar.")
    for i in itens:
        print(f"  {i.status:<8} {i.fundo}: {i.detalhe}")
    return 1 if any(i.status == "erro" for i in itens) else 0


def cmd_confirmar(pastas: Pastas, d: date, args) -> int:
    confirmar_envio_manual(pastas, args.fundo, d)
    print(f"{args.fundo} de {d:%d/%m/%Y} marcado como enviado.")
    return 0


def cmd_consolidar(pastas: Pastas, d: date, args) -> int:
    destino, faltantes = consolidar(pastas, d)
    print(f"Cotas consolidadas em {destino}.")
    if faltantes:
        print("  Sem carteira aprovada (buscar com o administrador): " + ", ".join(faltantes))
    return 0


def cmd_abertura(pastas: Pastas, d: date, args) -> int:
    r = gerar_abertura(pastas, d)
    print(f"Abertura de {d:%d/%m/%Y}: {r.movimentos} movimentos, novos cotistas: "
          f"{', '.join(r.novos_cotistas) or 'nenhum'}. Arquivos em {r.pasta}.")
    for i in r.inconsistencias:
        print(f"  INCONSISTÊNCIA {i}")
    return 1 if r.inconsistencias else 0


def cmd_verificar(pastas: Pastas, d: date, args) -> int:
    itens = verificador.verificar(pastas)
    destino = verificador.salvar_relatorio(pastas, itens)
    for v in itens:
        print(f"  {verificador.ROTULOS[v.status]:<9} {v.nome}: {v.mensagem}")
    print(f"Relatório: {destino}")
    return 0 if all(v.status is Status.OK for v in itens) else 1


def cmd_demo(pastas: Pastas, d: date, args) -> int:
    """Roda a rotina inteira do zero com dados fictícios."""
    if pastas.base.exists() and any(pastas.base.iterdir()):
        if not (pastas.base / MARCADOR).exists():
            print(f"{pastas.base} tem arquivos que não foram gerados pelo demo; nada foi apagado.")
            return 1
        shutil.rmtree(pastas.base)
    configurar_log(pastas)
    d = D0_PADRAO if args.data is None else d
    passos = [
        ("1. Gerando dados fictícios", lambda: (gerar(pastas, d), print(f"Dados em {pastas.base}"))),
        ("2. Coletando carteiras do administrador", lambda: cmd_coletar(pastas, d, args)),
        ("3. Batimento", lambda: cmd_batimento(pastas, d, args)),
        ("4. Aprovação (Duna e Estuário revisados e liberados por uma pessoa)",
         lambda: cmd_aprovar(pastas, d, argparse.Namespace(forcar=["DUNA_FIC", "ESTUARIO_PREV"]))),
        ("5. Envio dos e-mails", lambda: cmd_enviar(pastas, d, argparse.Namespace(smtp=False, intervalo=None))),
        ("6. Consolidação das cotas", lambda: cmd_consolidar(pastas, d, args)),
        ("7. Arquivos de abertura do passivo", lambda: cmd_abertura(pastas, d, args)),
        ("8. Verificador da rotina", lambda: cmd_verificar(pastas, d, args)),
    ]
    for titulo, passo in passos:
        print(f"\n== {titulo}")
        passo()
    print(f"\nPronto. Abra a tela do batimento: {pastas.saida / f'batimento_{d.isoformat()}.html'}")
    return 0


# ---------------- argparse ----------------

def _parser() -> argparse.ArgumentParser:
    comum = argparse.ArgumentParser(add_help=False)
    comum.add_argument("--dados", help="pasta de dados (padrão: $FUNDOPS_DADOS ou ./dados_demo)")
    comum.add_argument("--data", type=date.fromisoformat, help="data das carteiras, AAAA-MM-DD (padrão: a mais recente)")

    p = argparse.ArgumentParser(prog="fundops", description="Rotina de backoffice de fundos (dados fictícios).")
    sub = p.add_subparsers(dest="comando", required=True)

    g = sub.add_parser("gerar-dados", parents=[comum], help="gera o conjunto de dados fictício")
    g.add_argument("--sobrescrever", action="store_true")
    sub.add_parser("coletar", parents=[comum], help="baixa as carteiras do dia do administrador")
    sub.add_parser("batimento", parents=[comum], help="confere as carteiras e gera a tela HTML")
    a = sub.add_parser("aprovar", parents=[comum], help="aprova as carteiras conferidas")
    a.add_argument("--forcar", nargs="*", default=[], metavar="FUNDO", help="aprova fundos em Atenção já revisados")
    e = sub.add_parser("enviar", parents=[comum], help="envia os e-mails das carteiras aprovadas")
    e.add_argument("--smtp", action="store_true", help="envia por SMTP (variáveis FUNDOPS_SMTP_*) em vez de .eml")
    e.add_argument("--intervalo", type=int, help="fica em laço, repetindo a cada N segundos")
    c = sub.add_parser("confirmar", parents=[comum], help="marca como enviado um e-mail que estava em revisão")
    c.add_argument("fundo")
    sub.add_parser("consolidar", parents=[comum], help="consolida as cotas do dia")
    sub.add_parser("abertura", parents=[comum], help="gera os arquivos de abertura do passivo")
    sub.add_parser("verificar", parents=[comum], help="verifica se a rotina rodou")
    sub.add_parser("demo", parents=[comum], help="roda a rotina inteira com dados fictícios")
    return p


COMANDOS = {
    "gerar-dados": cmd_gerar_dados, "coletar": cmd_coletar, "batimento": cmd_batimento,
    "aprovar": cmd_aprovar, "enviar": cmd_enviar, "confirmar": cmd_confirmar,
    "consolidar": cmd_consolidar, "abertura": cmd_abertura, "verificar": cmd_verificar, "demo": cmd_demo,
}


def main(argv: list[str] | None = None) -> int:
    for fluxo in (sys.stdout, sys.stderr):  # acentos corretos também quando a saída é redirecionada
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="replace")
    args = _parser().parse_args(argv)
    pastas = pastas_padrao(args.dados)
    if args.comando not in ("demo", "gerar-dados"):  # esses dois checam a pasta antes de criar o log
        configurar_log(pastas)
    if args.data is not None:
        d = args.data
    elif args.comando == "gerar-dados":
        d = D0_PADRAO
    else:
        d = data_padrao(pastas)
    try:
        return COMANDOS[args.comando](pastas, d, args)
    except Exception as erro:
        log.exception("Comando %s falhou", args.comando)
        print(f"ERRO: {erro}", file=sys.stderr)
        return 2
    finally:
        logging.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
