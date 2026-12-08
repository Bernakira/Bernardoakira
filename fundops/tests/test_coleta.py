from dataclasses import replace

from conftest import D0, nova_carteira

from fundops.coleta import ErroFonte, coletar
from fundops.config import Pastas
from fundops.modelos import Carteira


class FonteFalsa:
    """Administrador de mentira: B falha, D devolve a carteira de outro fundo."""

    def baixar_carteira(self, codigo, d):
        if codigo == "B":
            raise ErroFonte("fora do ar")
        fundo_devolvido = "A" if codigo == "D" else codigo
        return replace(nova_carteira(d), fundo=fundo_devolvido, caixa=float(ord(codigo)))


def test_falha_num_fundo_nao_troca_arquivo_dos_outros(tmp_path):
    pastas = Pastas(tmp_path)
    r = coletar(pastas, D0, FonteFalsa(), ["A", "B", "C"])

    assert set(r.baixadas) == {"A", "C"}
    assert set(r.falhas) == {"B"}
    # cada arquivo tem a carteira do próprio fundo (o erro clássico de listas desalinhadas daria A->C)
    for codigo in ("A", "C"):
        c = Carteira.carregar(pastas.entrada_do_dia(D0) / f"{codigo}.json")
        assert c.fundo == codigo
        assert c.caixa == float(ord(codigo))


def test_carteira_de_outro_fundo_e_rejeitada(tmp_path):
    pastas = Pastas(tmp_path)
    r = coletar(pastas, D0, FonteFalsa(), ["D"])
    assert "D" in r.falhas
    assert not (pastas.entrada_do_dia(D0) / "D.json").exists()


def test_nao_sobrescreve_carteira_ja_aprovada(tmp_path):
    pastas = Pastas(tmp_path)
    aprovada = replace(nova_carteira(D0), fundo="A").salvar(pastas.aprovadas_do_dia(D0) / "A.json")
    antes = aprovada.read_text(encoding="utf-8")
    r = coletar(pastas, D0, FonteFalsa(), ["A"])
    assert r.ja_aprovadas == ["A"]
    assert aprovada.read_text(encoding="utf-8") == antes
