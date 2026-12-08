"""Estado dos envios em SQLite: garante que cada carteira sai uma única vez."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path

ENVIADO = "enviado"
REVISAR = "revisar"
ERRO = "erro"


class Estado:
    def __init__(self, caminho: Path) -> None:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(caminho)
        with self._con:
            self._con.execute(
                """CREATE TABLE IF NOT EXISTS envios (
                       fundo TEXT NOT NULL,
                       data TEXT NOT NULL,
                       status TEXT NOT NULL,
                       detalhe TEXT,
                       atualizado_em TEXT NOT NULL,
                       PRIMARY KEY (fundo, data)
                   )"""
            )

    def status(self, fundo: str, d: date) -> str | None:
        linha = self._con.execute(
            "SELECT status FROM envios WHERE fundo = ? AND data = ?", (fundo, d.isoformat())
        ).fetchone()
        return linha[0] if linha else None

    def registrar(self, fundo: str, d: date, status: str, detalhe: str = "") -> None:
        with self._con:
            self._con.execute(
                """INSERT INTO envios (fundo, data, status, detalhe, atualizado_em)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT (fundo, data) DO UPDATE SET
                       status = excluded.status,
                       detalhe = excluded.detalhe,
                       atualizado_em = excluded.atualizado_em""",
                (fundo, d.isoformat(), status, detalhe, datetime.now().isoformat(timespec="seconds")),
            )

    def listar(self, d: date) -> list[tuple[str, str, str]]:
        return self._con.execute(
            "SELECT fundo, status, detalhe FROM envios WHERE data = ? ORDER BY fundo", (d.isoformat(),)
        ).fetchall()

    def fechar(self) -> None:
        self._con.close()

    def __enter__(self) -> Estado:
        return self

    def __exit__(self, *_exc) -> None:
        self.fechar()
