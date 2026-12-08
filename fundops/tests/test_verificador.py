import os
from datetime import datetime, timedelta

from fundops.config import Pastas
from fundops.modelos import Status
from fundops.verificador import salvar_relatorio, verificar

AGORA = datetime(2026, 11, 27, 7, 15)


def _arquivo(caminho, texto="x", horas_atras=1.0):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto, encoding="utf-8")
    ts = (AGORA - timedelta(hours=horas_atras)).timestamp()
    os.utime(caminho, (ts, ts))


def test_verificador_classifica_ok_atrasado_e_falha(tmp_path):
    pastas = Pastas(tmp_path)
    _arquivo(tmp_path / "saida" / "batimento_1.html", horas_atras=2)
    _arquivo(tmp_path / "saida" / "cotas.csv", horas_atras=30)
    _arquivo(tmp_path / "logs" / "envio.log", "10:00 INFO ok\n10:01 ERROR servidor SMTP não respondeu\n")
    tarefas = [
        {"nome": "Batimento", "tipo": "arquivo_recente", "padrao": "saida/batimento_*.html", "max_horas": 24},
        {"nome": "Cotas", "tipo": "arquivo_recente", "padrao": "saida/cotas.csv", "max_horas": 24},
        {"nome": "Abertura", "tipo": "arquivo_recente", "padrao": "saida/abertura/*.csv"},
        {"nome": "Envio", "tipo": "log_sem_erro", "padrao": "logs/*.log"},
        {"nome": "Estranho", "tipo": "nao_existe"},
    ]
    resultado = {v.nome: v for v in verificar(pastas, tarefas, AGORA)}

    assert resultado["Batimento"].status is Status.OK
    assert resultado["Cotas"].status is Status.ATENCAO
    assert resultado["Abertura"].status is Status.DIVERGENTE
    assert resultado["Envio"].status is Status.DIVERGENTE
    assert "linha 2" in resultado["Envio"].mensagem
    assert resultado["Estranho"].status is Status.DIVERGENTE

    html = salvar_relatorio(pastas, list(resultado.values()), AGORA).read_text(encoding="utf-8")
    assert "4 item(ns) pedem atenção" in html
