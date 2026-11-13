"""Transporte simulado: finge a chamada HTTP às plataformas de anúncio."""

from gg_tracker.aplicacao.integracao_anuncios import RespostaHttp


class TransporteSimulado:
    """Substitui a chamada HTTP real por uma resposta de sucesso.

    Nada sai para a internet. Cada requisição fica guardada em memória para
    conferência. Chamar as APIs de verdade exigiria tokens reais de Meta,
    TikTok e Google, que este projeto não usa.
    """

    def __init__(self, codigo_de_resposta=200):
        self.__codigo_de_resposta = codigo_de_resposta
        self.__requisicoes = []

    @property
    def requisicoes(self):
        """Cópia das requisições feitas (a lista interna não é exposta)."""
        return list(self.__requisicoes)

    def postar(self, url, cabecalhos, corpo):
        self.__requisicoes.append({"url": url, "cabecalhos": cabecalhos, "corpo": corpo})
        return RespostaHttp(self.__codigo_de_resposta, {"simulado": True})
