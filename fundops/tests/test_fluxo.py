"""Rotina completa com os dados fictícios, do portal do administrador até a abertura."""

import csv

import pytest
from conftest import D0

from fundops.abertura import gerar_abertura
from fundops.aprovacao import aprovar
from fundops.batimento import executar_batimento, salvar_relatorio
from fundops.coleta import FonteSimulada, coletar
from fundops.consolidador import consolidar
from fundops.envio import confirmar_envio_manual, executar_ciclo
from fundops.envio.estado import Estado
from fundops.fontes import Fontes
from fundops.modelos import Status


class TransporteMemoria:
    def __init__(self):
        self.enviados = []

    def enviar(self, msg):
        self.enviados.append(msg)
        return f"memoria-{len(self.enviados)}"


@pytest.fixture
def batimento(pastas_demo):
    coletar(pastas_demo, D0, FonteSimulada(pastas_demo), Fontes(pastas_demo).fundos())
    return {r.fundo.codigo: r for r in executar_batimento(pastas_demo, D0)}


def test_coleta_registra_a_falha_do_administrador(pastas_demo):
    r = coletar(pastas_demo, D0, FonteSimulada(pastas_demo), Fontes(pastas_demo).fundos())
    assert set(r.falhas) == {"FAROL_MM"}
    assert len(r.baixadas) == 5


def test_batimento_encontra_os_problemas_plantados(batimento):
    status = {codigo: r.status for codigo, r in batimento.items()}
    assert status == {
        "AURORA_RF": Status.DIVERGENTE,
        "BOREAL_FIDC": Status.DIVERGENTE,
        "CEDRO_ACOES": Status.OK,
        "DUNA_FIC": Status.ATENCAO,
        "ESTUARIO_PREV": Status.ATENCAO,
    }

    def problemas(codigo):
        return {x.checagem for x in batimento[codigo].resultados if x.status is not Status.OK}

    assert problemas("AURORA_RF") == {"Preços × referência"}
    assert problemas("BOREAL_FIDC") == {"Caixa × extrato"}
    assert problemas("DUNA_FIC") == {"Amortizações"}
    assert problemas("ESTUARIO_PREV") == {"Despesas vencidas"}


def test_relatorio_html_lista_todos_os_fundos(pastas_demo, batimento):
    html = salvar_relatorio(pastas_demo, D0, list(batimento.values())).read_text(encoding="utf-8")
    assert "Cedro Ações FIA" in html
    assert "Farol Multimercado" in html  # aparece em "Sem carteira no dia"


def test_aprovacao_respeita_o_status(pastas_demo, batimento):
    decisoes = {d.fundo: d.decisao for d in aprovar(pastas_demo, D0, batimento.values(), forcar=["DUNA_FIC"])}
    assert decisoes == {
        "AURORA_RF": "bloqueada",
        "BOREAL_FIDC": "bloqueada",
        "CEDRO_ACOES": "aprovada",
        "DUNA_FIC": "aprovada",  # Atenção, mas revisado e forçado
        "ESTUARIO_PREV": "pendente",  # Atenção sem revisão
    }
    assert (pastas_demo.aprovadas_do_dia(D0) / "CEDRO_ACOES.json").exists()
    assert not (pastas_demo.entrada_do_dia(D0) / "CEDRO_ACOES.json").exists()


def test_divergente_nao_e_aprovado_nem_forcado(pastas_demo, batimento):
    decisoes = {d.fundo: d.decisao for d in aprovar(pastas_demo, D0, batimento.values(), forcar=["AURORA_RF"])}
    assert decisoes["AURORA_RF"] == "bloqueada"


def test_envio_idempotente_e_com_revisao_humana(pastas_demo, batimento):
    aprovar(pastas_demo, D0, batimento.values(), forcar=["DUNA_FIC", "ESTUARIO_PREV"])
    transporte = TransporteMemoria()

    itens = {i.fundo: i.status for i in executar_ciclo(pastas_demo, D0, transporte)}
    assert itens == {"CEDRO_ACOES": "enviado", "DUNA_FIC": "revisar", "ESTUARIO_PREV": "enviado"}
    assert len(transporte.enviados) == 2
    assert list((pastas_demo.saida / "revisar" / D0.isoformat()).glob("*.eml"))

    # segundo ciclo: nada é reenviado
    assert executar_ciclo(pastas_demo, D0, transporte) == []
    assert len(transporte.enviados) == 2

    confirmar_envio_manual(pastas_demo, "DUNA_FIC", D0)
    with Estado(pastas_demo.estado) as estado:
        assert estado.status("DUNA_FIC", D0) == "enviado"


def test_falha_no_envio_fica_registrada_e_e_tentada_de_novo(pastas_demo, batimento):
    aprovar(pastas_demo, D0, batimento.values())

    class Quebrado:
        def enviar(self, msg):
            raise ConnectionError("servidor fora")

    assert [i.status for i in executar_ciclo(pastas_demo, D0, Quebrado())] == ["erro"]
    transporte = TransporteMemoria()
    assert [i.status for i in executar_ciclo(pastas_demo, D0, transporte)] == ["enviado"]


def test_consolidacao_nao_duplica_e_lista_faltantes(pastas_demo, batimento):
    aprovar(pastas_demo, D0, batimento.values(), forcar=["DUNA_FIC", "ESTUARIO_PREV"])
    destino, faltantes = consolidar(pastas_demo, D0)
    consolidar(pastas_demo, D0)  # rodar de novo não duplica
    with destino.open(encoding="utf-8") as f:
        linhas = [l for l in csv.DictReader(f) if l["data"] == D0.isoformat()]
    assert sorted(l["fundo"] for l in linhas) == ["CEDRO_ACOES", "DUNA_FIC", "ESTUARIO_PREV"]
    assert faltantes == ["AURORA_RF", "BOREAL_FIDC", "FAROL_MM"]


def test_abertura_gera_movimentos_e_novos_cotistas(pastas_demo, batimento):
    aprovar(pastas_demo, D0, batimento.values(), forcar=["DUNA_FIC", "ESTUARIO_PREV"])
    r = gerar_abertura(pastas_demo, D0)
    assert r.movimentos == 3
    assert r.novos_cotistas == ["C011"]
    assert r.inconsistencias == []
    assert (r.pasta / "movimentos_passivo.csv").exists()
