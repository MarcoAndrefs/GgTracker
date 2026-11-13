"""Testes das rotas usadas pelo painel de demonstração."""

import json

import pytest

from gg_tracker.infraestrutura.servidor import criar_app

COMPRA = {
    "id_transacao": "T-1", "tipo": "compra", "valor": "97.00", "moeda": "USD",
    "produto": "Curso", "cliente": {"email": "maria@exemplo.com", "telefone": "+5585999990000"},
    "clique": {"plataforma": "meta", "id_clique": "fbclid-1", "campanha": "CAT-US-01"},
}


@pytest.fixture
def cliente():
    return criar_app().test_client()


def enviar(cliente, dados):
    return cliente.post("/webhook", data=json.dumps(dados))


def test_painel_e_servido_na_raiz(cliente):
    resposta = cliente.get("/")
    assert resposta.status_code == 200
    assert "GG Tracker" in resposta.get_data(as_text=True)


def test_vendas_lista_sem_dado_pessoal(cliente):
    enviar(cliente, COMPRA)

    vendas = cliente.get("/vendas").get_json()

    assert len(vendas) == 1
    assert vendas[0]["id_venda"] == "T-1"
    assert vendas[0]["status"] == "aprovada"
    assert vendas[0]["valor"] == "97.00"
    assert vendas[0]["clique"] == {
        "plataforma": "meta", "id_clique": "fbclid-1", "campanha": "CAT-US-01"
    }
    texto = cliente.get("/vendas").get_data(as_text=True)
    assert "maria@exemplo.com" not in texto
    assert "85999990000" not in texto


def test_simulacao_mostra_as_requisicoes_com_o_token_mascarado(cliente):
    enviar(cliente, COMPRA)
    enviar(cliente, dict(COMPRA, id_transacao="T-2",
                         clique={"plataforma": "tiktok", "id_clique": "tt-1"}))
    enviar(cliente, dict(COMPRA, id_transacao="T-3",
                         clique={"plataforma": "google", "id_clique": "g-1"}))

    simulacao = cliente.get("/simulacao").get_json()
    texto = cliente.get("/simulacao").get_data(as_text=True)

    assert len(simulacao["requisicoes"]) == 3
    assert simulacao["requisicoes"][0]["corpo"]["access_token"] == "****"
    assert simulacao["requisicoes"][1]["cabecalhos"]["Access-Token"] == "****"
    assert simulacao["requisicoes"][2]["cabecalhos"]["Authorization"] == "****"
    assert "token-de-demonstracao" not in texto
    assert "maria@exemplo.com" not in texto


def test_plataforma_fora_do_ar_gera_falha_e_o_reenvio_resolve(cliente):
    cliente.post("/simulacao", json={"codigo_de_resposta": 500})
    resposta = enviar(cliente, COMPRA).get_json()
    assert resposta["entregas"][0]["status"] == "falhou"

    cliente.post("/simulacao", json={"codigo_de_resposta": 200})
    reenviadas = cliente.post("/entregas/reenviar").get_json()

    assert [e["status"] for e in reenviadas] == ["enviada"]
    assert reenviadas[0]["tentativas"] == 2
    assert cliente.post("/entregas/reenviar").get_json() == []


def test_codigo_de_resposta_invalido_e_recusado(cliente):
    assert cliente.post("/simulacao", json={"codigo_de_resposta": "abc"}).status_code == 400
    assert cliente.post("/simulacao", json={}).status_code == 400
    assert cliente.post("/simulacao", json={"codigo_de_resposta": 9999}).status_code == 400


def test_reiniciar_apaga_os_dados_da_demonstracao(cliente):
    enviar(cliente, COMPRA)
    cliente.post("/simulacao", json={"codigo_de_resposta": 500})

    assert cliente.post("/simulacao/reiniciar").status_code == 200

    assert cliente.get("/vendas").get_json() == []
    assert cliente.get("/entregas").get_json() == []
    assert cliente.get("/simulacao").get_json() == {"codigo_de_resposta": 200, "requisicoes": []}
    assert enviar(cliente, COMPRA).get_json()["situacao"] == "processada"


def test_rotas_de_simulacao_nao_existem_fora_do_modo_de_demonstracao():
    from unittest.mock import Mock

    from gg_tracker.aplicacao.integracao_anuncios import RespostaHttp
    from gg_tracker.infraestrutura.configuracao import montar_processador

    transporte = Mock()
    transporte.postar.return_value = RespostaHttp(200, {})
    cliente = criar_app(montar_processador(transporte)).test_client()

    assert cliente.get("/simulacao").status_code == 404
    assert cliente.post("/simulacao", json={"codigo_de_resposta": 500}).status_code == 404
    assert cliente.post("/simulacao/reiniciar").status_code == 404
    assert cliente.get("/vendas").status_code == 200
