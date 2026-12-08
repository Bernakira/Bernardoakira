"""Monitor de envio: acha carteiras aprovadas ainda não enviadas e manda o e-mail.

- Idempotente: o estado em SQLite impede reenvio, mesmo se o monitor reiniciar.
- Humano no circuito: carteira com amortização não sai sozinha. O e-mail é gravado
  em saida/revisar para uma pessoa conferir, enviar e confirmar (`fundops confirmar`).
- Falha num fundo fica registrada como "erro" e é tentada de novo no próximo ciclo,
  sem travar os demais.
"""

from __future__ import annotations

import getpass
import logging
import time
from dataclasses import dataclass
from datetime import date

from fundops.analise import detectar_amortizacoes
from fundops.config import Pastas
from fundops.envio.estado import ENVIADO, ERRO, REVISAR, Estado
from fundops.envio.montagem import montar_email
from fundops.envio.transporte import Transporte, salvar_eml
from fundops.fontes import Fontes, carteira_anterior
from fundops.modelos import Carteira
from fundops.trava import Trava

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ItemEnvio:
    fundo: str
    status: str
    detalhe: str


def executar_ciclo(pastas: Pastas, d: date, transporte: Transporte, fontes: Fontes | None = None) -> list[ItemEnvio]:
    fontes = fontes or Fontes(pastas)
    fundos, marcas = fontes.fundos(), fontes.marcas()
    cdi_dia = fontes.cdi().get(d)
    itens: list[ItemEnvio] = []

    with Estado(pastas.estado) as estado:
        for arquivo in sorted(pastas.aprovadas_do_dia(d).glob("*.json")):
            codigo = arquivo.stem
            if estado.status(codigo, d) in (ENVIADO, REVISAR):
                continue
            try:
                carteira = Carteira.carregar(arquivo)
                fundo = fundos[codigo]
                anterior = carteira_anterior(pastas, codigo, d)
                amortizacoes = detectar_amortizacoes(carteira, anterior)
                msg = montar_email(fundo, marcas[fundo.marca], carteira, anterior, cdi_dia, amortizacoes)

                if amortizacoes:
                    caminho = salvar_eml(msg, pastas.saida / "revisar" / d.isoformat())
                    estado.registrar(codigo, d, REVISAR, str(caminho))
                    log.warning("Envio %s %s: amortização, e-mail para revisão em %s", d, codigo, caminho)
                    itens.append(ItemEnvio(codigo, REVISAR, str(caminho)))
                else:
                    referencia = transporte.enviar(msg)
                    estado.registrar(codigo, d, ENVIADO, referencia)
                    log.info("Envio %s %s: enviado (%s)", d, codigo, referencia)
                    itens.append(ItemEnvio(codigo, ENVIADO, referencia))
            except Exception as erro:
                log.exception("Envio %s %s falhou", d, codigo)
                estado.registrar(codigo, d, ERRO, str(erro))
                itens.append(ItemEnvio(codigo, ERRO, str(erro)))
    return itens


def rodar_monitor(
    pastas: Pastas,
    d: date,
    transporte: Transporte,
    intervalo_s: int | None = None,
    max_ciclos: int | None = None,
) -> list[ItemEnvio]:
    """Roda um ciclo (padrão) ou fica em laço a cada `intervalo_s` segundos."""
    todos: list[ItemEnvio] = []
    with Trava(pastas.trava_envio):
        ciclos = 0
        while True:
            todos += executar_ciclo(pastas, d, transporte)
            ciclos += 1
            if intervalo_s is None or (max_ciclos is not None and ciclos >= max_ciclos):
                return todos
            time.sleep(intervalo_s)


def confirmar_envio_manual(pastas: Pastas, codigo: str, d: date) -> None:
    """Marca como enviado um e-mail que estava em revisão e foi mandado à mão."""
    with Estado(pastas.estado) as estado:
        atual = estado.status(codigo, d)
        if atual != REVISAR:
            raise ValueError(f"{codigo} em {d.isoformat()} não está em revisão (status atual: {atual}).")
        estado.registrar(codigo, d, ENVIADO, f"confirmado manualmente por {getpass.getuser()}")
    log.info("Envio %s %s: confirmado manualmente", d, codigo)
