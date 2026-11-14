"""Testes da conexão com o banco que não precisam de um PostgreSQL no ar."""

import pytest

from gg_tracker.infraestrutura import banco


def test_sem_a_variavel_de_ambiente_o_erro_e_claro(monkeypatch):
    monkeypatch.delenv("GG_BANCO_URL", raising=False)
    with pytest.raises(banco.BancoNaoConfigurado):
        banco.obter_url()


def test_o_endereco_vem_da_variavel_de_ambiente(monkeypatch):
    monkeypatch.setenv("GG_BANCO_URL", "  postgresql://u:p@localhost:5432/x  ")
    assert banco.obter_url() == "postgresql://u:p@localhost:5432/x"


def test_banco_fora_do_ar_nao_vaza_a_senha(monkeypatch):
    monkeypatch.setenv(
        "GG_BANCO_URL", "postgresql://usuario:senha-secreta@127.0.0.1:1/banco"
    )
    with pytest.raises(banco.BancoIndisponivel) as erro:
        banco.conectar()
    assert "senha-secreta" not in str(erro.value)
