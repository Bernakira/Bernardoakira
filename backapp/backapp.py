# -*- coding: utf-8 -*-
"""
BackAPP — a rotina do backoffice de fundos num app só (versão de demonstração).

Servidor local (só biblioteca padrão do Python) + uma tela que abre como aplicativo no Edge/Chrome.
Nesta versão pública os dados vêm de `demo.py` (fundos fictícios). Na versão usada no trabalho,
as mesmas funções leem o estado das ferramentas da rotina; os botões abrem essas ferramentas.

    python backapp.py            abre o app
    python backapp.py --navegador abre numa aba comum do navegador
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.dont_write_bytecode = True
import demo as fonte  # noqa: E402

AQUI = Path(__file__).resolve().parent
PORTA = 8790
DESLIGAR_SEM_USO_S = 180

# O que cada botão faz na versão de produção (aqui só é mostrado)
ACOES = {
    "aprovar": ("Aprovar carteiras", "Abre a aprovação: você escolhe a data e os fundos.", "fundops aprovar"),
    "salvar": ("Salvar carteiras", "Salva na pasta certa as carteiras baixadas, conferindo fundo, data e cota.", "fundops coletar"),
    "enviar": ("Enviar / reenviar carteiras", "Lista os fundos da data; você escolhe quais enviar. Reenvio pede confirmação.", "fundops enviar"),
    "cotas": ("Cotas diárias", "Envia os e-mails de cotas diárias dos fundos que ainda não receberam.", "fundops consolidar"),
    "liberar": ("Liberar para nova tentativa", "Libera o fundo/data para o monitor de envio tentar de novo.", "fundops confirmar"),
    "iniciar_envio": ("Iniciar o monitor de envio", "Abre o monitor automático de envio.", "monitor de envio"),
    "batimento": ("Rodar o batimento", "Bate as carteiras que chegaram. Só lê.", "fundops batimento"),
    "batimento_aprovadas": ("Batimento das aprovadas", "Bate as carteiras já aprovadas. Só lê.", "fundops batimento --aprovadas"),
    "verificador": ("Verificar a rotina", "Confere tarefas agendadas e scripts abertos. Só lê.", "fundops verificar"),
    "testar_api": ("Testar a API do administrador", "Consulta de teste para ver se a API responde.", "teste de API"),
}

_ultimo_uso = time.time()


def acao(nome: str, fundo: str | None) -> dict:
    if nome not in ACOES:
        return {"ok": False, "msg": "Ação desconhecida."}
    titulo, _, cmd = ACOES[nome]
    alvo = f" (fundo: {fundo})" if fundo else ""
    return {"ok": True, "simulado": True,
            "msg": f"Demonstração: nada foi executado.\nNa produção, '{titulo}'{alvo} abriria: {cmd}"}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _env(self, corpo: bytes, tipo: str, cod: int = 200):
        self.send_response(cod)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, obj, cod=200):
        self._env(json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"), "application/json; charset=utf-8", cod)

    def _data(self, q) -> date:
        try:
            return date.fromisoformat(q.get("data", [""])[0])
        except ValueError:
            return fonte.dia_util_anterior(date.today())

    def do_GET(self):
        global _ultimo_uso
        _ultimo_uso = time.time()
        u = urlparse(self.path)
        q = parse_qs(u.query)
        rotas = {
            "/api/dia": lambda: fonte.painel_dia(self._data(q)),
            "/api/fundos": lambda: fonte.painel_fundos(self._data(q)),
            "/api/envio": fonte.monitor_envio,
            "/api/rotina": lambda: {"verificador": fonte.verificador(), "batimento": fonte.relatorios_batimento(),
                                    "envio": {k: v for k, v in fonte.monitor_envio().items() if k != "eventos"}},
            "/api/acoes": lambda: {k: {"titulo": v[0], "descricao": v[1]} for k, v in ACOES.items()},
            "/api/ping": lambda: {"app": "backapp", "modo": "demo"},
        }
        try:
            if u.path in ("/", "/index.html"):
                return self._env((AQUI / "web" / "index.html").read_bytes(), "text/html; charset=utf-8")
            if u.path in rotas:
                return self._json(rotas[u.path]())
            if u.path == "/arquivo":
                return self._env(fonte.relatorio_html(q.get("p", [""])[0]).encode("utf-8"), "text/html; charset=utf-8")
            self._env(b"nao encontrado", "text/plain", 404)
        except Exception as e:
            self._json({"erro": f"{type(e).__name__}: {e}"}, 500)

    def do_POST(self):
        if urlparse(self.path).path == "/api/acao":
            n = int(self.headers.get("Content-Length", 0) or 0)
            corpo = json.loads(self.rfile.read(n) or b"{}")
            return self._json(acao(corpo.get("acao", ""), corpo.get("fundo")))
        self._env(b"nao encontrado", "text/plain", 404)


def abrir_app(url: str):
    """Abre como aplicativo (janela própria, sem barra de endereço) no Edge ou Chrome; senão, no navegador."""
    candidatos = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                  r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                  r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                  shutil.which("msedge") or "", shutil.which("google-chrome") or "", shutil.which("chromium") or ""]
    for exe in candidatos:
        if exe and Path(exe).exists() and "--navegador" not in sys.argv:
            perfil = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "BackAPP-demo"
            subprocess.Popen([exe, f"--app={url}", f"--user-data-dir={perfil}", "--window-size=1440,920", "--no-first-run"])
            return
    webbrowser.open(url)


def _vigia():
    while True:
        time.sleep(30)
        if time.time() - _ultimo_uso > DESLIGAR_SEM_USO_S:
            os._exit(0)


def main():
    for p in range(PORTA, PORTA + 20):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), H)
            break
        except OSError:
            continue
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"BackAPP (demonstração) em {url}")
    threading.Thread(target=_vigia, daemon=True).start()
    abrir_app(url)
    srv.serve_forever()


if __name__ == "__main__":
    main()
