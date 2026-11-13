"""Testes das classes de domínio: Venda, CliqueRastreado, EventoRastreamento,
DestinoConversao e RegraRoteamento."""

import hashlib

import pytest

from gg_tracker.dominio.clique_rastreado import CliqueRastreado, Plataforma
from gg_tracker.dominio.destino_conversao import DestinoConversao
from gg_tracker.dominio.erros import (
    DadoObrigatorioAusente,
    MoedaInvalida,
    TransicaoInvalida,
    ValorInvalido,
)
from gg_tracker.dominio.evento_rastreamento import EventoRastreamento, TipoEvento
from gg_tracker.dominio.regra_roteamento import RegraRoteamento
from gg_tracker.dominio.venda import StatusVenda, Venda


def criar_venda(**mudancas):
    dados = dict(id_venda="T-1", valor="97.00", moeda="USD", produto="Curso",
                 email="maria@exemplo.com")
    dados.update(mudancas)
    return Venda(**dados)


def criar_clique(plataforma=Plataforma.TIKTOK):
    return CliqueRastreado(plataforma, "clique-123", campanha="CAT-US-01")


# ----- Venda: valor e moeda -----

@pytest.mark.parametrize("valor", [0, -10, "abc", None, "NaN"])
def test_venda_recusa_valor_invalido(valor):
    with pytest.raises(ValorInvalido):
        criar_venda(valor=valor)


@pytest.mark.parametrize("moeda", ["XYZ", "", None])
def test_venda_recusa_moeda_desconhecida(moeda):
    with pytest.raises(MoedaInvalida):
        criar_venda(moeda=moeda)


def test_venda_normaliza_a_moeda():
    assert criar_venda(moeda=" usd ").moeda == "USD"


def test_venda_exige_identificador_e_email():
    with pytest.raises(DadoObrigatorioAusente):
        criar_venda(id_venda="")
    with pytest.raises(DadoObrigatorioAusente):
        criar_venda(email="")


# ----- Venda: situação -----

def test_venda_nasce_pendente_e_pode_ser_aprovada():
    venda = criar_venda()
    assert venda.status is StatusVenda.PENDENTE
    venda.confirmar_pagamento()
    assert venda.status is StatusVenda.APROVADA


def test_venda_aprovada_pode_ser_reembolsada():
    venda = criar_venda()
    venda.confirmar_pagamento()
    venda.reembolsar()
    assert venda.status is StatusVenda.REEMBOLSADA


def test_venda_reembolsada_nao_volta_a_ser_aprovada():
    venda = criar_venda()
    venda.confirmar_pagamento()
    venda.reembolsar()
    with pytest.raises(TransicaoInvalida):
        venda.confirmar_pagamento()
    assert venda.status is StatusVenda.REEMBOLSADA


def test_venda_pendente_nao_pode_ser_reembolsada():
    with pytest.raises(TransicaoInvalida):
        criar_venda().reembolsar()


def test_venda_recusada_nao_pode_ser_aprovada():
    venda = criar_venda()
    venda.recusar_pagamento()
    with pytest.raises(TransicaoInvalida):
        venda.confirmar_pagamento()


# ----- Venda: encapsulamento -----

def test_status_nao_pode_ser_alterado_por_fora():
    venda = criar_venda()
    with pytest.raises(AttributeError):
        venda.status = StatusVenda.APROVADA
    with pytest.raises(AttributeError):
        venda.valor = 1


def test_email_so_e_exposto_em_hash():
    venda = criar_venda(email="  Maria@Exemplo.com ")
    esperado = hashlib.sha256(b"maria@exemplo.com").hexdigest()
    assert venda.email_hash == esperado
    assert not hasattr(venda, "email")
    assert "maria" not in repr(venda).lower()


def test_telefone_so_e_exposto_em_hash():
    venda = criar_venda(telefone="+55 (85) 99999-0000")
    assert venda.telefone_hash == hashlib.sha256(b"+5585999990000").hexdigest()
    assert criar_venda().telefone_hash is None


# ----- CliqueRastreado -----

def test_clique_exige_identificador_e_plataforma_valida():
    with pytest.raises(DadoObrigatorioAusente):
        CliqueRastreado(Plataforma.META, "  ")
    with pytest.raises(TypeError):
        CliqueRastreado("tiktok", "clique-123")


def test_venda_guarda_referencia_ao_clique():
    clique = criar_clique()
    venda = criar_venda(clique=clique)
    assert venda.clique is clique
    with pytest.raises(TypeError):
        venda.associar_clique("clique-123")


# ----- EventoRastreamento -----

def test_evento_le_os_dados_pela_venda():
    venda = criar_venda(clique=criar_clique())
    evento = EventoRastreamento("T-1:compra", TipoEvento.COMPRA, venda)
    assert evento.venda is venda
    assert evento.valor == venda.valor
    assert evento.email_hash == venda.email_hash
    assert evento.id_clique == "clique-123"
    assert evento.plataforma_de_origem is Plataforma.TIKTOK


@pytest.mark.parametrize("tipo, esperado", [
    (TipoEvento.COMPRA, True),
    (TipoEvento.UPSELL, True),
    (TipoEvento.RENOVACAO, False),
    (TipoEvento.REEMBOLSO, False),
    (TipoEvento.CHARGEBACK, False),
])
def test_so_compra_e_upsell_contam_como_nova_venda(tipo, esperado):
    evento = EventoRastreamento("e", tipo, criar_venda())
    assert evento.conta_como_nova_venda is esperado


# ----- DestinoConversao -----

def test_token_do_destino_nao_aparece_no_repr():
    destino = DestinoConversao("Pixel US", Plataforma.TIKTOK, "PX1", "segredo-abcd1234")
    assert "segredo-abcd1234" not in repr(destino)
    assert destino.token_mascarado == "****1234"
    assert destino.obter_token() == "segredo-abcd1234"
    assert not hasattr(destino, "token_acesso")


# ----- RegraRoteamento -----

def test_regra_seleciona_destino_pelos_criterios():
    pixel_us = DestinoConversao("Pixel US", Plataforma.TIKTOK, "PX1", "token-1")
    regra = RegraRoteamento("TikTok em dólar", [pixel_us], moedas=["USD"],
                            plataformas_de_origem=[Plataforma.TIKTOK])

    em_dolar = EventoRastreamento("a", TipoEvento.COMPRA, criar_venda(clique=criar_clique()))
    em_real = EventoRastreamento(
        "b", TipoEvento.COMPRA, criar_venda(moeda="BRL", clique=criar_clique())
    )
    da_meta = EventoRastreamento(
        "c", TipoEvento.COMPRA, criar_venda(clique=criar_clique(Plataforma.META))
    )
    sem_clique = EventoRastreamento("d", TipoEvento.COMPRA, criar_venda())

    assert regra.destinos_para(em_dolar) == [pixel_us]
    assert regra.destinos_para(em_real) == []
    assert regra.destinos_para(da_meta) == []
    assert regra.destinos_para(sem_clique) == []


def test_regra_sem_criterios_aceita_qualquer_evento():
    pixel = DestinoConversao("Pixel", Plataforma.META, "PX2", "token-2")
    regra = RegraRoteamento("Tudo", [pixel])
    assert regra.aplica_se_a(EventoRastreamento("a", TipoEvento.COMPRA, criar_venda()))


def test_regra_precisa_de_destino():
    with pytest.raises(ValueError):
        RegraRoteamento("Vazia", [])


def test_regra_aceita_moeda_em_minusculas():
    pixel = DestinoConversao("Pixel", Plataforma.META, "PX2", "token-2")
    regra = RegraRoteamento("Dólar", [pixel], moedas=["usd"])
    assert regra.aplica_se_a(EventoRastreamento("a", TipoEvento.COMPRA, criar_venda()))
