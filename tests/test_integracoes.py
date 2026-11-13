"""Testes das integrações e da EntregaEvento.

O transporte HTTP é um mock (unittest.mock): nenhuma chamada sai para a
internet. O teste confere o que a integração mandaria para a plataforma.
"""

from unittest.mock import Mock

import pytest

from gg_tracker.aplicacao.integracao_anuncios import (
    DestinoIncompativel,
    IntegracaoAnuncios,
    RespostaHttp,
)
from gg_tracker.dominio.clique_rastreado import CliqueRastreado, Plataforma
from gg_tracker.dominio.destino_conversao import DestinoConversao
from gg_tracker.dominio.entrega_evento import (
    EntregaEvento,
    EntregaJaConcluida,
    LimiteDeTentativasAtingido,
    StatusEntrega,
)
from gg_tracker.dominio.evento_rastreamento import EventoRastreamento, TipoEvento
from gg_tracker.dominio.venda import Venda
from gg_tracker.infraestrutura.integracao_google import IntegracaoGoogle
from gg_tracker.infraestrutura.integracao_meta import IntegracaoMeta
from gg_tracker.infraestrutura.integracao_tiktok import IntegracaoTikTok

EMAIL = "maria@exemplo.com"
TELEFONE = "+5585999990000"

DESTINOS = {
    Plataforma.META: DestinoConversao("Pixel Meta", Plataforma.META, "PX-META", "token-meta"),
    Plataforma.TIKTOK: DestinoConversao(
        "Pixel TikTok", Plataforma.TIKTOK, "PX-TT", "token-tiktok"
    ),
    Plataforma.GOOGLE: DestinoConversao(
        "Conversão Google", Plataforma.GOOGLE, "ACAO-1", "token-google", id_conta="CONTA-1"
    ),
}


def criar_evento(plataforma):
    venda = Venda("T-1", "97.00", "USD", "Curso", EMAIL, telefone=TELEFONE,
                  clique=CliqueRastreado(plataforma, "clique-123"))
    venda.confirmar_pagamento()
    return EventoRastreamento("T-1:compra", TipoEvento.COMPRA, venda)


def criar_transporte(codigo=200):
    transporte = Mock()
    transporte.postar.return_value = RespostaHttp(codigo, {})
    return transporte


# ----- classe abstrata e herança -----

def test_classe_abstrata_nao_pode_ser_instanciada():
    with pytest.raises(TypeError):
        IntegracaoAnuncios(criar_transporte())


@pytest.mark.parametrize("classe", [IntegracaoMeta, IntegracaoTikTok, IntegracaoGoogle])
def test_as_tres_integracoes_herdam_da_classe_abstrata(classe):
    assert issubclass(classe, IntegracaoAnuncios)


# ----- polimorfismo -----

@pytest.mark.parametrize("classe, plataforma", [
    (IntegracaoMeta, Plataforma.META),
    (IntegracaoTikTok, Plataforma.TIKTOK),
    (IntegracaoGoogle, Plataforma.GOOGLE),
])
def test_a_mesma_chamada_funciona_em_qualquer_integracao(classe, plataforma):
    transporte = criar_transporte()
    integracao = classe(transporte)  # tratada só como IntegracaoAnuncios

    resposta = integracao.enviar_evento(criar_evento(plataforma), DESTINOS[plataforma])

    assert resposta.sucesso
    transporte.postar.assert_called_once()


@pytest.mark.parametrize("classe, plataforma", [
    (IntegracaoMeta, Plataforma.META),
    (IntegracaoTikTok, Plataforma.TIKTOK),
    (IntegracaoGoogle, Plataforma.GOOGLE),
])
def test_nenhum_dado_pessoal_segue_em_texto_puro(classe, plataforma):
    transporte = criar_transporte()
    classe(transporte).enviar_evento(criar_evento(plataforma), DESTINOS[plataforma])

    url, cabecalhos, corpo = transporte.postar.call_args[0]
    enviado = repr(corpo)
    assert EMAIL not in enviado
    assert "85999990000" not in enviado


# ----- formato de cada plataforma -----

def test_meta_envia_purchase_com_token_no_corpo():
    transporte = criar_transporte()
    evento = criar_evento(Plataforma.META)
    IntegracaoMeta(transporte).enviar_evento(evento, DESTINOS[Plataforma.META])

    url, cabecalhos, corpo = transporte.postar.call_args[0]
    dados = corpo["data"][0]
    assert url.endswith("/PX-META/events")
    assert corpo["access_token"] == "token-meta"
    assert dados["event_name"] == "Purchase"
    assert dados["event_id"] == "T-1:compra"
    assert dados["user_data"]["em"] == [evento.email_hash]
    assert dados["user_data"]["fbc"].endswith(".clique-123")
    assert dados["custom_data"] == {"currency": "USD", "value": 97.0, "content_name": "Curso"}


def test_tiktok_envia_complete_payment_com_token_no_cabecalho():
    transporte = criar_transporte()
    evento = criar_evento(Plataforma.TIKTOK)
    IntegracaoTikTok(transporte).enviar_evento(evento, DESTINOS[Plataforma.TIKTOK])

    url, cabecalhos, corpo = transporte.postar.call_args[0]
    dados = corpo["data"][0]
    assert cabecalhos["Access-Token"] == "token-tiktok"
    assert corpo["event_source_id"] == "PX-TT"
    assert dados["event"] == "CompletePayment"
    assert dados["user"]["email"] == evento.email_hash
    assert dados["user"]["ttclid"] == "clique-123"
    assert dados["properties"]["value"] == 97.0


def test_google_envia_conversao_de_clique():
    transporte = criar_transporte()
    evento = criar_evento(Plataforma.GOOGLE)
    IntegracaoGoogle(transporte).enviar_evento(evento, DESTINOS[Plataforma.GOOGLE])

    url, cabecalhos, corpo = transporte.postar.call_args[0]
    conversao = corpo["conversions"][0]
    assert "customers/CONTA-1:uploadClickConversions" in url
    assert cabecalhos["Authorization"] == "Bearer token-google"
    assert conversao["conversionAction"] == "customers/CONTA-1/conversionActions/ACAO-1"
    assert conversao["gclid"] == "clique-123"
    assert conversao["currencyCode"] == "USD"
    assert {"hashedEmail": evento.email_hash} in conversao["userIdentifiers"]


def test_clique_de_outra_plataforma_nao_e_enviado_como_se_fosse_dela():
    transporte = criar_transporte()
    evento = criar_evento(Plataforma.META)  # clique veio da Meta
    IntegracaoTikTok(transporte).enviar_evento(evento, DESTINOS[Plataforma.TIKTOK])

    corpo = transporte.postar.call_args[0][2]
    assert "ttclid" not in corpo["data"][0]["user"]


def test_integracao_recusa_destino_de_outra_plataforma():
    transporte = criar_transporte()
    with pytest.raises(DestinoIncompativel):
        IntegracaoMeta(transporte).enviar_evento(
            criar_evento(Plataforma.META), DESTINOS[Plataforma.TIKTOK]
        )
    transporte.postar.assert_not_called()


def test_resposta_de_erro_da_plataforma_nao_e_sucesso():
    integracao = IntegracaoTikTok(criar_transporte(codigo=500))
    resposta = integracao.enviar_evento(
        criar_evento(Plataforma.TIKTOK), DESTINOS[Plataforma.TIKTOK]
    )
    assert not resposta.sucesso
    assert resposta.codigo == 500


# ----- EntregaEvento -----

def criar_entrega():
    return EntregaEvento(criar_evento(Plataforma.TIKTOK), DESTINOS[Plataforma.TIKTOK])


def test_entrega_com_sucesso_fica_enviada():
    entrega = criar_entrega()
    assert entrega.executar(IntegracaoTikTok(criar_transporte())) is True
    assert entrega.status is StatusEntrega.ENVIADA
    assert entrega.tentativas == 1
    assert not entrega.pode_reenviar


def test_entrega_enviada_nao_e_enviada_de_novo():
    entrega = criar_entrega()
    integracao = IntegracaoTikTok(criar_transporte())
    entrega.executar(integracao)
    with pytest.raises(EntregaJaConcluida):
        entrega.executar(integracao)


def test_entrega_que_falha_pode_ser_reenviada():
    entrega = criar_entrega()
    assert entrega.executar(IntegracaoTikTok(criar_transporte(codigo=500))) is False
    assert entrega.status is StatusEntrega.FALHOU
    assert entrega.ultimo_codigo == 500
    assert entrega.pode_reenviar

    assert entrega.executar(IntegracaoTikTok(criar_transporte())) is True
    assert entrega.status is StatusEntrega.ENVIADA
    assert entrega.tentativas == 2


def test_falha_de_rede_e_registrada_como_falha():
    transporte = Mock()
    transporte.postar.side_effect = ConnectionError("sem conexão")
    entrega = criar_entrega()

    assert entrega.executar(IntegracaoTikTok(transporte)) is False
    assert entrega.status is StatusEntrega.FALHOU
    assert entrega.ultimo_erro == "sem conexão"


def test_entrega_para_de_tentar_no_limite():
    entrega = criar_entrega()
    integracao = IntegracaoTikTok(criar_transporte(codigo=500))
    for _ in range(EntregaEvento.MAXIMO_DE_TENTATIVAS):
        entrega.executar(integracao)

    assert not entrega.pode_reenviar
    with pytest.raises(LimiteDeTentativasAtingido):
        entrega.executar(integracao)


def test_resumo_da_entrega_nao_tem_token_nem_dado_pessoal():
    entrega = criar_entrega()
    entrega.executar(IntegracaoTikTok(criar_transporte()))
    texto = repr(entrega.resumo())
    assert "token-tiktok" not in texto
    assert EMAIL not in texto


def test_meta_recebe_o_telefone_so_com_digitos_e_as_outras_com_o_sinal_de_mais():
    import hashlib
    so_digitos = hashlib.sha256(b"5585999990000").hexdigest()
    com_mais = hashlib.sha256(b"+5585999990000").hexdigest()

    transporte = criar_transporte()
    IntegracaoMeta(transporte).enviar_evento(
        criar_evento(Plataforma.META), DESTINOS[Plataforma.META]
    )
    assert transporte.postar.call_args[0][2]["data"][0]["user_data"]["ph"] == [so_digitos]

    transporte = criar_transporte()
    IntegracaoTikTok(transporte).enviar_evento(
        criar_evento(Plataforma.TIKTOK), DESTINOS[Plataforma.TIKTOK]
    )
    assert transporte.postar.call_args[0][2]["data"][0]["user"]["phone"] == com_mais
