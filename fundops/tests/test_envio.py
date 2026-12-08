from datetime import date

import pytest
from conftest import D0, nova_carteira

from fundops.analise import Amortizacao
from fundops.envio.montagem import montar_email
from fundops.gerar_dados import MARCAS
from fundops.trava import JaEmExecucao, Trava


def test_email_tem_rentabilidade_marca_e_anexo(fundo):
    anterior = nova_carteira(d=date(2026, 11, 25), preco=10.0)
    atual = nova_carteira(preco=10.5)
    msg = montar_email(fundo, MARCAS["beta"], atual, anterior, cdi_dia=0.0005)

    assert msg["Subject"] == "Carteira Fundo Teste - 26/11/2026"
    assert msg["To"] == "a@example.com"
    html = msg.get_body(("html",)).get_content()
    assert "Beta Serviços Fiduciários" in html
    assert "Maiores ganhos do dia" in html
    anexos = list(msg.iter_attachments())
    assert [a.get_filename() for a in anexos] == [f"carteira_TESTE_{D0.isoformat()}.csv"]


def test_email_com_amortizacao_mostra_cota_pre_e_pos(fundo):
    c = nova_carteira()
    msg = montar_email(fundo, MARCAS["alfa"], c, None, None, [Amortizacao("FIC-X", 1.5, 1.45)])
    texto = msg.get_body(("plain",)).get_content()
    assert "cota pré-amortização 1,500000 / cota amortizada 1,450000" in texto


def test_trava_impede_segunda_execucao(tmp_path):
    caminho = tmp_path / "envio.lock"
    with Trava(caminho):
        with pytest.raises(JaEmExecucao):
            with Trava(caminho):
                pass
    assert not caminho.exists()
    with Trava(caminho):  # liberada ao sair
        pass
