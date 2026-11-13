"""DestinoConversao: representa a configuração de um destino de envio."""

from gg_tracker.dominio.clique_rastreado import Plataforma
from gg_tracker.dominio.erros import DadoObrigatorioAusente


class DestinoConversao:
    """Um pixel (ou conta) de uma plataforma de anúncio que recebe vendas.

    Encapsulamento: o token de acesso é privado. Ele não aparece no repr
    (que vai para logs e mensagens de erro), só na versão mascarada. Quem
    precisa do token de verdade é a integração, e ela o pede pelo método
    obter_token().
    """

    def __init__(self, nome, plataforma, id_pixel, token_acesso, id_conta=None):
        if not isinstance(plataforma, Plataforma):
            raise TypeError("A plataforma precisa ser um valor de Plataforma.")
        if not nome or not id_pixel or not token_acesso:
            raise DadoObrigatorioAusente(
                "O destino precisa de nome, id do pixel e token de acesso."
            )

        self.__nome = nome
        self.__plataforma = plataforma
        self.__id_pixel = str(id_pixel)
        self.__token_acesso = str(token_acesso)
        self.__id_conta = str(id_conta) if id_conta else None

    @property
    def nome(self):
        return self.__nome

    @property
    def plataforma(self):
        return self.__plataforma

    @property
    def id_pixel(self):
        return self.__id_pixel

    @property
    def id_conta(self):
        """Conta de anúncio dona do pixel (usada pela integração do Google)."""
        return self.__id_conta

    @property
    def token_mascarado(self):
        """Versão segura do token, para exibir em telas e registros."""
        return "****" + self.__token_acesso[-4:]

    def obter_token(self):
        """Devolve o token real. Deve ser chamado só pelas integrações."""
        return self.__token_acesso

    def __repr__(self):
        return "DestinoConversao(nome={!r}, plataforma={}, id_pixel={!r}, token={})".format(
            self.__nome, self.__plataforma.value, self.__id_pixel, self.token_mascarado
        )
