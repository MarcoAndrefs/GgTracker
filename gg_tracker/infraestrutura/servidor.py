"""Servidor Flask: a porta de entrada das notificações dos gateways."""

import copy
import os

from flask import Flask, jsonify, request, send_from_directory

from gg_tracker.aplicacao.processador_webhook import (
    AssinaturaInvalida,
    NotificacaoInvalida,
)
from gg_tracker.dominio.erros import ErroDeDominio
from gg_tracker.infraestrutura.configuracao import montar_processador
from gg_tracker.infraestrutura.transporte_simulado import TransporteSimulado

CABECALHO_DE_ASSINATURA = "X-Assinatura"
PASTA_DO_PAINEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "painel")

# Campos que carregam o token de acesso em cada plataforma.
_CAMPOS_COM_TOKEN = ("access_token", "Access-Token", "Authorization")


def _mascarar_tokens(requisicao):
    """Cópia da requisição com os tokens escondidos, para poder ser exibida."""
    copia = copy.deepcopy(requisicao)
    for parte in (copia["cabecalhos"], copia["corpo"]):
        for campo in _CAMPOS_COM_TOKEN:
            if campo in parte:
                parte[campo] = "****"
    return copia


def criar_app(processador=None):
    """Cria a aplicação Flask.

    O servidor só traduz HTTP: recebe a requisição, entrega ao
    ProcessadorWebhook e converte o resultado (ou o erro) em resposta.
    Nenhuma regra de negócio fica aqui.

    Sem um processador recebido, o servidor monta o de demonstração, com o
    transporte simulado. Só nesse caso existem as rotas /simulacao, que
    servem ao painel de demonstração.
    """
    app = Flask(__name__)

    # "estado" guarda o processador em uso, para a rota de reinício poder trocá-lo.
    estado = {"processador": processador, "transporte": None}
    if processador is None:
        estado["transporte"] = TransporteSimulado()
        estado["processador"] = montar_processador(estado["transporte"])

    # ----- rotas do backend -----

    @app.get("/saude")
    def saude():
        return jsonify({"status": "ok"})

    @app.post("/webhook")
    def webhook():
        assinatura = request.headers.get(CABECALHO_DE_ASSINATURA)
        resultado = estado["processador"].receber(request.get_data(), assinatura)
        return jsonify(resultado.resumo())

    @app.get("/vendas")
    def vendas():
        return jsonify([venda.resumo() for venda in estado["processador"].vendas])

    @app.get("/entregas")
    def entregas():
        return jsonify([entrega.resumo() for entrega in estado["processador"].entregas])

    @app.post("/entregas/reenviar")
    def reenviar():
        reenviadas = estado["processador"].reenviar_falhas()
        return jsonify([entrega.resumo() for entrega in reenviadas])

    # ----- painel de demonstração -----

    @app.get("/")
    def painel():
        return send_from_directory(PASTA_DO_PAINEL, "index.html")

    @app.get("/simulacao")
    def ver_simulacao():
        transporte = _transporte_simulado()
        return jsonify({
            "codigo_de_resposta": transporte.codigo_de_resposta,
            "requisicoes": [_mascarar_tokens(r) for r in transporte.requisicoes],
        })

    @app.post("/simulacao")
    def mudar_simulacao():
        """Troca a resposta das plataformas simuladas (200 = no ar, 500 = fora do ar)."""
        transporte = _transporte_simulado()
        dados = request.get_json(silent=True) or {}
        try:
            transporte.definir_codigo_de_resposta(dados.get("codigo_de_resposta"))
        except (TypeError, ValueError):
            return jsonify({"erro": "Informe codigo_de_resposta entre 100 e 599."}), 400
        return jsonify({"codigo_de_resposta": transporte.codigo_de_resposta})

    @app.post("/simulacao/reiniciar")
    def reiniciar_simulacao():
        """Apaga os dados da demonstração e começa de novo."""
        _transporte_simulado()
        estado["transporte"] = TransporteSimulado()
        estado["processador"] = montar_processador(estado["transporte"])
        return jsonify({"status": "reiniciado"})

    def _transporte_simulado():
        if estado["transporte"] is None:
            raise SimulacaoIndisponivel()
        return estado["transporte"]

    # ----- erros -----

    @app.errorhandler(SimulacaoIndisponivel)
    def simulacao_indisponivel(erro):
        return jsonify({"erro": "Este servidor não está em modo de demonstração."}), 404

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


class SimulacaoIndisponivel(Exception):
    """As rotas de simulação só existem com o transporte simulado."""
