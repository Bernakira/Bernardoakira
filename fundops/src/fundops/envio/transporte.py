"""Como o e-mail sai: arquivo .eml (padrão, para demonstração) ou SMTP.

Credenciais do SMTP vêm só de variáveis de ambiente, nunca do código.
"""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from pathlib import Path
from typing import Protocol

from fundops.formatacao import slug


class Transporte(Protocol):
    def enviar(self, msg: EmailMessage) -> str:
        """Envia e devolve uma referência (caminho do arquivo, Message-ID...)."""
        ...


def salvar_eml(msg: EmailMessage, pasta: Path) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / f"{slug(str(msg['Subject']))}.eml"
    caminho.write_bytes(msg.as_bytes())
    return caminho


class PastaEml:
    """'Envia' gravando o e-mail como .eml (abre no Outlook/Thunderbird)."""

    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta

    def enviar(self, msg: EmailMessage) -> str:
        return str(salvar_eml(msg, self.pasta))


class Smtp:
    def __init__(self, host: str, porta: int, usuario: str = "", senha: str = "", starttls: bool = True) -> None:
        self.host, self.porta = host, porta
        self.usuario, self.senha = usuario, senha
        self.starttls = starttls

    @classmethod
    def do_ambiente(cls) -> Smtp:
        host = os.environ.get("FUNDOPS_SMTP_HOST")
        if not host:
            raise ValueError("Defina FUNDOPS_SMTP_HOST (e, se preciso, FUNDOPS_SMTP_PORTA/USUARIO/SENHA).")
        return cls(
            host=host,
            porta=int(os.environ.get("FUNDOPS_SMTP_PORTA", "587")),
            usuario=os.environ.get("FUNDOPS_SMTP_USUARIO", ""),
            senha=os.environ.get("FUNDOPS_SMTP_SENHA", ""),
            starttls=os.environ.get("FUNDOPS_SMTP_STARTTLS", "1") != "0",
        )

    def enviar(self, msg: EmailMessage) -> str:
        with smtplib.SMTP(self.host, self.porta, timeout=30) as servidor:
            if self.starttls:
                servidor.starttls()
            if self.usuario:
                servidor.login(self.usuario, self.senha)
            servidor.send_message(msg)
        return str(msg.get("Message-ID", ""))
