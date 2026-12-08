"""Trava de arquivo: impede duas cópias do mesmo processo rodando ao mesmo tempo."""

from __future__ import annotations

import os
import time
from pathlib import Path


class JaEmExecucao(RuntimeError):
    pass


class Trava:
    """Uso: `with Trava(caminho): ...`. Trava esquecida (processo morto) expira após `validade_h`."""

    def __init__(self, caminho: Path, validade_h: float = 12.0) -> None:
        self.caminho = caminho
        self.validade_s = validade_h * 3600

    def __enter__(self) -> Trava:
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(2):
            try:
                fd = os.open(self.caminho, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                idade = time.time() - self.caminho.stat().st_mtime
                if idade > self.validade_s:
                    self.caminho.unlink(missing_ok=True)  # trava velha: o processo dono morreu
                    continue
                raise JaEmExecucao(
                    f"Já existe uma execução em andamento ({self.caminho}). "
                    "Se tiver certeza de que não há, apague esse arquivo."
                ) from None
            with os.fdopen(fd, "w") as f:
                f.write(f"pid={os.getpid()} inicio={time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            return self
        raise JaEmExecucao(f"Não foi possível obter a trava {self.caminho}.")

    def __exit__(self, *_exc) -> None:
        self.caminho.unlink(missing_ok=True)
