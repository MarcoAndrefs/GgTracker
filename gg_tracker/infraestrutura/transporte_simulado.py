"""Transporte simulado: finge a chamada HTTP às plataformas de anúncio."""

from gg_tracker.aplicacao.integracao_anuncios import RespostaHttp


class TransporteSimulado:
    """Substitui a chamada HTTP real por uma resposta combinada.

    Nada sai para a internet. Cada requisição fica guardada em memória para
    conferência. Chamar as APIs de verdade exigiria tokens reais de Meta,
    TikTok e Google, que este projeto não usa.

    O código de resposta pode ser trocado para simular uma plataforma fora
    do ar (500) e demonstrar a falha e o reenvio das entregas.
    """

    def __init__(self, codigo_de_resposta=200):
        self.__codigo_de_resposta = codigo_de_resposta
        self.__requisicoes = []

    @property
    def codigo_de_resposta(self):
        return self.__codigo_de_resposta

    @property
    def requisicoes(self):
        """Cópia das requisições feitas (a lista interna não é exposta)."""
        return list(self.__requisicoes)

    def definir_codigo_de_resposta(self, codigo):
        codigo = int(codigo)
        if not 100 <= codigo <= 599:
            raise ValueError("O código de resposta precisa estar entre 100 e 599.")
        self.__codigo_de_resposta = codigo

    def postar(self, url, cabecalhos, corpo):
        self.__requisicoes.append({
            "url": url,
            "cabecalhos": cabecalhos,
            "corpo": corpo,
            "codigo_de_resposta": self.__codigo_de_resposta,
        })
        return RespostaHttp(self.__codigo_de_resposta, {"simulado": True})
