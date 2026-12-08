"""Peças comuns das páginas HTML geradas (batimento e verificador)."""

from __future__ import annotations

from html import escape

from fundops.modelos import Status

CORES_STATUS = {
    Status.OK: ("#E6F4EA", "#1E6B3A"),
    Status.ATENCAO: ("#FFF3D6", "#8A5A00"),
    Status.DIVERGENTE: ("#FDE7E7", "#A61B1B"),
}

CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; background: #F4F5F7; color: #1D2430;
       font: 15px/1.5 "Segoe UI", system-ui, -apple-system, sans-serif; }
main { max-width: 1100px; margin: 0 auto; padding: 32px 20px 64px; }
h1 { font-size: 24px; margin: 0 0 4px; }
h2 { font-size: 18px; margin: 0; }
.sub { color: #5B6475; margin: 0 0 24px; }
.cartoes { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 24px; }
.cartao { background: #fff; border: 1px solid #DDE1E7; border-radius: 10px; padding: 14px 18px; min-width: 150px; }
.cartao b { display: block; font-size: 26px; font-variant-numeric: tabular-nums; }
table { width: 100%; border-collapse: collapse; background: #fff; border: 1px solid #DDE1E7;
        border-radius: 10px; overflow: hidden; margin-bottom: 24px; }
th, td { text-align: left; padding: 9px 12px; border-bottom: 1px solid #EDF0F3; vertical-align: top; }
th { background: #F8F9FB; font-size: 13px; color: #5B6475; font-weight: 600; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
tr:last-child td { border-bottom: 0; }
section { margin-top: 32px; }
.cabeca { display: flex; align-items: center; gap: 12px; margin-bottom: 10px; }
.selo { display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; }
a { color: #1F4E8C; }
.vazio { color: #5B6475; font-style: italic; }
"""


def selo(status: Status, rotulo: str | None = None) -> str:
    fundo, texto = CORES_STATUS[status]
    return (
        f'<span class="selo" style="background:{fundo};color:{texto}">'
        f"{escape(rotulo or status.rotulo)}</span>"
    )


def pagina(titulo: str, corpo: str) -> str:
    return (
        "<!doctype html>\n<html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"<title>{escape(titulo)}</title><style>{CSS}</style></head>"
        f"<body><main>{corpo}</main></body></html>\n"
    )
