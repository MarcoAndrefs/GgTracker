"""Servidor Flask: a porta de entrada das notificações dos gateways."""

from flask import Flask, jsonify, request

from gg_tracker.aplicacao.processador_webhook import (
    AssinaturaInvalida,
    NotificacaoInvalida,
)
from gg_tracker.dominio.erros import ErroDeDominio
from gg_tracker.infraestrutura.configuracao import montar_processador

CABECALHO_DE_ASSINATURA = "X-Assinatura"


def criar_app(processador=None):
    """Cria a aplicação Flask.

    O servidor só traduz HTTP: recebe a requisição, entrega ao
    ProcessadorWebhook e converte o resultado (ou o erro) em resposta.
    Nenhuma regra de negócio fica aqui.
    """
    app = Flask(__name__)
    processador = processador or montar_processador()

    @app.get("/saude")
    def saude():
        return jsonify({"status": "ok"})

    @app.post("/webhook")
    def webhook():
        assinatura = request.headers.get(CABECALHO_DE_ASSINATURA)
        resultado = processador.receber(request.get_data(), assinatura)
        return jsonify(resultado.resumo())

    @app.get("/entregas")
    def entregas():
        return jsonify([entrega.resumo() for entrega in processador.entregas])

    @app.errorhandler(AssinaturaInvalida)
    def assinatura_invalida(erro):
        return jsonify({"erro": str(erro)}), 401

    @app.errorhandler(NotificacaoInvalida)
    def notificacao_invalida(erro):
        return jsonify({"erro": str(erro)}), 400

    @app.errorhandler(ErroDeDominio)
    def regra_violada(erro):
        return jsonify({"erro": str(erro)}), 422

    return app
