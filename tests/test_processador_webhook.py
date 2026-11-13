"""Testes do ProcessadorWebhook e do servidor Flask.

Cobrem os comportamentos da seção "Validação" do README.
"""

import json
from unittest.mock import Mock

import pytest

from gg_tracker.aplicacao.integracao_anuncios import RespostaHttp
from gg_tracker.aplicacao.processador_webhook import (
    AssinaturaInvalida,
    NotificacaoInvalida,
    ProcessadorWebhook,
    Situacao,
    calcular_assinatura,
)
from gg_tracker.dominio.clique_rastreado import Plataforma
from gg_tracker.dominio.destino_conversao import DestinoConversao
from gg_tracker.dominio.entrega_evento import StatusEntrega
from gg_tracker.dominio.erros import TransicaoInvalida, ValorInvalido
from gg_tracker.dominio.regra_roteamento import RegraRoteamento
from gg_tracker.dominio.venda import StatusVenda
from gg_tracker.infraestrutura.configuracao import montar_processador
from gg_tracker.infraestrutura.integracao_meta import IntegracaoMeta
from gg_tracker.infraestrutura.integracao_tiktok import IntegracaoTikTok
from gg_tracker.infraestrutura.servidor import criar_app

EMAIL = "maria@exemplo.com"


def notificacao(**mudancas):
    dados = {
        "id_transacao": "T-1",
        "tipo": "compra",
        "status": "aprovado",
        "valor": "97.00",
        "moeda": "USD",
        "produto": "Curso",
        "cliente": {"email": EMAIL, "telefone": "+5585999990000"},
        "clique": {"plataforma": "tiktok", "id_clique": "clique-123"},
    }
    dados.update(mudancas)
    return dados


def upsell(**mudancas):
    dados = notificacao(id_transacao="T-2", tipo="upsell", id_transacao_original="T-1",
                        valor="47.00", produto="Aulas ao vivo")
    del dados["clique"]  # o upsell não traz o clique: herda o da compra
    dados.update(mudancas)
    return dados


@pytest.fixture
def transporte():
    mock = Mock()
    mock.postar.return_value = RespostaHttp(200, {})
    return mock


@pytest.fixture
def processador(transporte):
    return montar_processador(transporte)


# ----- fluxo principal -----

def test_compra_aprovada_e_enviada_ao_destino_da_plataforma_de_origem(processador, transporte):
    resultado = processador.processar(notificacao())

    assert resultado.situacao is Situacao.PROCESSADA
    assert [entrega.destino.nome for entrega in resultado.entregas] == ["Pixel TikTok"]
    assert resultado.entregas[0].status is StatusEntrega.ENVIADA
    assert processador.buscar_venda("T-1").status is StatusVenda.APROVADA
    transporte.postar.assert_called_once()


def test_mesma_notificacao_varias_vezes_gera_um_unico_envio(processador, transporte):
    primeira = processador.processar(notificacao())
    repetidas = [processador.processar(notificacao()) for _ in range(3)]

    assert primeira.situacao is Situacao.PROCESSADA
    assert all(r.situacao is Situacao.DUPLICADA for r in repetidas)
    assert transporte.postar.call_count == 1
    assert processador.total_de_vendas == 1


def test_pagamento_recusado_nao_e_enviado(processador, transporte):
    resultado = processador.processar(notificacao(status="recusado"))

    assert resultado.situacao is Situacao.PAGAMENTO_RECUSADO
    assert processador.buscar_venda("T-1").status is StatusVenda.RECUSADA
    transporte.postar.assert_not_called()


def test_dado_pessoal_nao_aparece_no_que_e_enviado(processador, transporte):
    processador.processar(notificacao())

    enviado = repr(transporte.postar.call_args)
    assert EMAIL not in enviado
    assert "85999990000" not in enviado


# ----- venda complementar (upsell) -----

def test_upsell_herda_o_clique_da_compra_original(processador, transporte):
    processador.processar(notificacao())
    resultado = processador.processar(upsell())

    assert resultado.situacao is Situacao.PROCESSADA
    venda = processador.buscar_venda("T-2")
    assert venda.eh_complementar
    assert venda.clique is processador.buscar_venda("T-1").clique
    assert transporte.postar.call_count == 2


def test_upsell_recebido_antes_da_compra_e_associado_depois(processador, transporte):
    antes = processador.processar(upsell())

    assert antes.situacao is Situacao.AGUARDANDO_COMPRA_ORIGINAL
    assert processador.buscar_venda("T-2") is None
    transporte.postar.assert_not_called()

    compra = processador.processar(notificacao())

    assert [r.situacao for r in compra.liberados] == [Situacao.PROCESSADA]
    assert processador.buscar_venda("T-2").id_venda_original == "T-1"
    assert processador.buscar_venda("T-2").clique.id_clique == "clique-123"
    assert transporte.postar.call_count == 2


def test_upsell_em_espera_repetido_nao_e_enviado_duas_vezes(processador, transporte):
    processador.processar(upsell())
    assert processador.processar(upsell()).situacao is Situacao.DUPLICADA

    processador.processar(notificacao())
    assert transporte.postar.call_count == 2  # compra + um único upsell


# ----- eventos que não são novas vendas -----

@pytest.mark.parametrize("tipo, status_final", [
    ("reembolso", StatusVenda.REEMBOLSADA),
    ("chargeback", StatusVenda.CHARGEBACK),
])
def test_reembolso_e_chargeback_mudam_a_venda_e_nao_sao_enviados(
        processador, transporte, tipo, status_final):
    processador.processar(notificacao())
    resultado = processador.processar(
        {"id_transacao": "R-1", "tipo": tipo, "id_transacao_original": "T-1"}
    )

    assert resultado.situacao is Situacao.REGISTRADA_SEM_ENVIO
    assert processador.buscar_venda("T-1").status is status_final
    assert transporte.postar.call_count == 1  # só a compra


def test_renovacao_e_registrada_mas_nao_enviada(processador, transporte):
    resultado = processador.processar(notificacao(id_transacao="T-9", tipo="renovacao"))

    assert resultado.situacao is Situacao.REGISTRADA_SEM_ENVIO
    assert processador.buscar_venda("T-9").status is StatusVenda.APROVADA
    transporte.postar.assert_not_called()


def test_reembolso_de_venda_desconhecida_e_ignorado(processador):
    resultado = processador.processar(
        {"id_transacao": "R-1", "tipo": "reembolso", "id_transacao_original": "NAO-EXISTE"}
    )
    assert resultado.situacao is Situacao.IGNORADA


def test_venda_ja_reembolsada_nao_aceita_chargeback(processador):
    processador.processar(notificacao())
    processador.processar(
        {"id_transacao": "R-1", "tipo": "reembolso", "id_transacao_original": "T-1"}
    )
    with pytest.raises(TransicaoInvalida):
        processador.processar(
            {"id_transacao": "C-1", "tipo": "chargeback", "id_transacao_original": "T-1"}
        )


# ----- roteamento -----

def test_cada_venda_vai_exatamente_aos_destinos_previstos(transporte):
    tiktok_us = DestinoConversao("TikTok US", Plataforma.TIKTOK, "PX-US", "t1")
    tiktok_br = DestinoConversao("TikTok BR", Plataforma.TIKTOK, "PX-BR", "t2")
    meta_geral = DestinoConversao("Meta Geral", Plataforma.META, "PX-META", "t3")
    regras = [
        RegraRoteamento("TikTok em dólar", [tiktok_us], moedas=["USD"],
                        plataformas_de_origem=[Plataforma.TIKTOK]),
        RegraRoteamento("TikTok em real", [tiktok_br], moedas=["BRL"],
                        plataformas_de_origem=[Plataforma.TIKTOK]),
        RegraRoteamento("Tudo em dólar também vai para a Meta", [meta_geral], moedas=["USD"]),
        RegraRoteamento("Repetida", [tiktok_us], moedas=["USD"]),
    ]
    processador = ProcessadorWebhook(
        regras, [IntegracaoTikTok(transporte), IntegracaoMeta(transporte)]
    )

    em_dolar = processador.processar(notificacao())
    em_real = processador.processar(notificacao(id_transacao="T-2", moeda="BRL"))

    assert [e.destino.nome for e in em_dolar.entregas] == ["TikTok US", "Meta Geral"]
    assert [e.destino.nome for e in em_real.entregas] == ["TikTok BR"]


def test_venda_sem_clique_nao_tem_destino(processador, transporte):
    resultado = processador.processar(notificacao(clique=None))

    assert resultado.situacao is Situacao.PROCESSADA
    assert resultado.entregas == []
    transporte.postar.assert_not_called()


def test_processador_exige_integracao_para_cada_destino(transporte):
    regra = RegraRoteamento(
        "Meta", [DestinoConversao("Meta", Plataforma.META, "PX", "t")]
    )
    with pytest.raises(ValueError):
        ProcessadorWebhook([regra], [IntegracaoTikTok(transporte)])


# ----- falhas e reenvio -----

def test_entrega_que_falhou_pode_ser_reenviada(processador, transporte):
    transporte.postar.return_value = RespostaHttp(500, {})
    resultado = processador.processar(notificacao())
    assert resultado.entregas[0].status is StatusEntrega.FALHOU

    transporte.postar.return_value = RespostaHttp(200, {})
    reenviadas = processador.reenviar_falhas()

    assert len(reenviadas) == 1
    assert reenviadas[0].status is StatusEntrega.ENVIADA
    assert processador.reenviar_falhas() == []


# ----- notificações inválidas -----

@pytest.mark.parametrize("mudancas", [
    {"id_transacao": ""},
    {"tipo": "desconhecido"},
    {"status": "talvez"},
    {"cliente": {}},
    {"valor": None},
    {"clique": {"plataforma": "orkut", "id_clique": "x"}},
    {"ocorrido_em": "ontem"},
])
def test_notificacao_incompleta_e_recusada(processador, transporte, mudancas):
    with pytest.raises(NotificacaoInvalida):
        processador.processar(notificacao(**mudancas))
    transporte.postar.assert_not_called()


def test_valor_invalido_e_recusado_e_a_venda_nao_existe(processador):
    with pytest.raises(ValorInvalido):
        processador.processar(notificacao(valor="-5"))
    assert processador.total_de_vendas == 0


def test_notificacao_recusada_pode_ser_corrigida_e_reenviada(processador):
    with pytest.raises(ValorInvalido):
        processador.processar(notificacao(valor="0"))
    assert processador.processar(notificacao()).situacao is Situacao.PROCESSADA


def test_historico_de_entregas_nao_pode_ser_alterado_por_fora(processador):
    processador.processar(notificacao())
    assert isinstance(processador.entregas, tuple)
    with pytest.raises(AttributeError):
        processador.entregas = []


# ----- autenticidade -----

def test_assinatura_correta_e_aceita(transporte):
    processador = montar_processador(transporte, segredo="segredo-do-gateway")
    corpo = json.dumps(notificacao()).encode("utf-8")

    resultado = processador.receber(corpo, calcular_assinatura("segredo-do-gateway", corpo))

    assert resultado.situacao is Situacao.PROCESSADA


@pytest.mark.parametrize("assinatura", [None, "", "assinatura-errada"])
def test_assinatura_ausente_ou_errada_e_recusada(transporte, assinatura):
    processador = montar_processador(transporte, segredo="segredo-do-gateway")
    corpo = json.dumps(notificacao()).encode("utf-8")

    with pytest.raises(AssinaturaInvalida):
        processador.receber(corpo, assinatura)
    transporte.postar.assert_not_called()


def test_corpo_que_nao_e_json_e_recusado(processador):
    with pytest.raises(NotificacaoInvalida):
        processador.receber(b"isto nao e json")


# ----- servidor Flask -----

@pytest.fixture
def cliente(transporte):
    app = criar_app(montar_processador(transporte, segredo="segredo-do-gateway"))
    return app.test_client()


def postar(cliente, dados, assinatura=None):
    corpo = json.dumps(dados).encode("utf-8")
    if assinatura is None:
        assinatura = calcular_assinatura("segredo-do-gateway", corpo)
    return cliente.post("/webhook", data=corpo, headers={"X-Assinatura": assinatura})


def test_servidor_processa_a_venda_e_lista_a_entrega(cliente):
    resposta = postar(cliente, notificacao())

    assert resposta.status_code == 200
    assert resposta.get_json()["situacao"] == "processada"

    entregas = cliente.get("/entregas").get_json()
    assert [(e["destino"], e["status"]) for e in entregas] == [("Pixel TikTok", "enviada")]
    assert EMAIL not in cliente.get("/entregas").get_data(as_text=True)


@pytest.mark.parametrize("dados, assinatura, codigo", [
    (notificacao(), "assinatura-errada", 401),
    (notificacao(tipo="desconhecido"), None, 400),
    (notificacao(valor="-1"), None, 422),
])
def test_servidor_traduz_os_erros_em_codigos_http(cliente, dados, assinatura, codigo):
    resposta = postar(cliente, dados, assinatura)
    assert resposta.status_code == codigo
    assert "erro" in resposta.get_json()


def test_servidor_responde_ao_teste_de_saude(cliente):
    assert cliente.get("/saude").get_json() == {"status": "ok"}


# ----- casos encontrados na revisão -----

def test_upsell_recusado_em_espera_nao_e_enviado_quando_a_compra_chega(processador, transporte):
    processador.processar(upsell(status="recusado"))
    compra = processador.processar(notificacao())

    assert [r.situacao for r in compra.liberados] == [Situacao.PAGAMENTO_RECUSADO]
    assert processador.buscar_venda("T-2").status is StatusVenda.RECUSADA
    assert transporte.postar.call_count == 1  # só a compra


def test_upsell_invalido_em_espera_nao_derruba_a_compra(processador, transporte):
    processador.processar(upsell(moeda="XYZ"))
    compra = processador.processar(notificacao())

    assert compra.situacao is Situacao.PROCESSADA
    assert [r.situacao for r in compra.liberados] == [Situacao.IGNORADA]
    assert transporte.postar.call_count == 1


def test_upsell_sem_compra_original_informada_e_recusado(processador):
    with pytest.raises(NotificacaoInvalida):
        processador.processar(upsell(id_transacao_original=None))


def test_assinatura_com_caracteres_especiais_e_recusada_sem_erro(transporte):
    processador = montar_processador(transporte, segredo="segredo-do-gateway")
    with pytest.raises(AssinaturaInvalida):
        processador.receber(json.dumps(notificacao()).encode("utf-8"), "assinatura-inválida-ç")


def test_venda_aprovada_nao_e_sobrescrita_por_outra_com_o_mesmo_id(processador, transporte):
    processador.processar(notificacao())
    recusada = processador.processar(notificacao(status="recusado"))
    renovacao = processador.processar(notificacao(tipo="renovacao"))

    assert recusada.situacao is Situacao.IGNORADA
    assert renovacao.situacao is Situacao.IGNORADA
    assert processador.buscar_venda("T-1").status is StatusVenda.APROVADA
    assert transporte.postar.call_count == 1


def test_venda_recusada_pode_ser_aprovada_em_nova_tentativa(processador, transporte):
    processador.processar(notificacao(status="recusado"))
    resultado = processador.processar(notificacao())

    assert resultado.situacao is Situacao.PROCESSADA
    assert processador.buscar_venda("T-1").status is StatusVenda.APROVADA
    assert transporte.postar.call_count == 1


def test_data_com_z_e_com_fuso_e_convertida_para_utc(processador, transporte):
    processador.processar(notificacao(
        id_transacao="G-1", ocorrido_em="2026-10-30T12:00:00-03:00",
        clique={"plataforma": "google", "id_clique": "g1"},
    ))
    conversao = transporte.postar.call_args[0][2]["conversions"][0]
    assert conversao["conversionDateTime"] == "2026-10-30 15:00:00+00:00"

    resultado = processador.processar(
        notificacao(id_transacao="G-2", ocorrido_em="2026-10-30T12:00:00Z")
    )
    assert resultado.situacao is Situacao.PROCESSADA


def test_campos_numericos_na_notificacao_sao_aceitos(processador, transporte):
    resultado = processador.processar(notificacao(
        id_transacao=123, produto=456,
        cliente={"email": "a@b.c", "telefone": 5585999990000},
    ))
    assert resultado.entregas[0].status is StatusEntrega.ENVIADA
    assert processador.buscar_venda(123) is not None


def test_token_vazio_no_ambiente_usa_o_de_demonstracao(monkeypatch):
    monkeypatch.setenv("GG_TOKEN_META", "")
    assert montar_processador().total_de_vendas == 0
