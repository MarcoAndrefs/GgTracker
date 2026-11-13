"""IntegracaoAnuncios: define o contrato abstrato das integrações."""

from abc import ABC, abstractmethod
from collections import namedtuple

# O que o transporte HTTP devolve: código de status e corpo da resposta.
RespostaHttp = namedtuple("RespostaHttp", ["codigo", "corpo"])

# O que a integração devolve para quem pediu o envio.
RespostaIntegracao = namedtuple("RespostaIntegracao", ["sucesso", "codigo", "corpo"])


class DestinoIncompativel(Exception):
    """O destino é de uma plataforma diferente da integração usada."""


class IntegracaoAnuncios(ABC):
    """Classe abstrata: o contrato que toda integração de anúncios segue.

    Não pode ser instanciada diretamente. Cada plataforma tem uma subclasse
    (IntegracaoMeta, IntegracaoTikTok, IntegracaoGoogle) que implementa
    enviar_evento() no formato que a sua API exige.

    O que é comum a todas fica aqui e é herdado: guardar o transporte,
    conferir se o destino é da plataforma certa e fazer o POST.

    O transporte é o objeto que faz a chamada HTTP. Ele é recebido de fora
    (injeção de dependência), o que permite usar um transporte simulado na
    demonstração e um mock nos testes, sem chamar a API real.
    """

    def __init__(self, transporte):
        self._transporte = transporte

    @property
    @abstractmethod
    def plataforma(self):
        """A Plataforma atendida por esta integração."""

    @abstractmethod
    def enviar_evento(self, evento, destino):
        """Envia o evento ao destino e devolve uma RespostaIntegracao."""

    def _conferir_destino(self, destino):
        if destino.plataforma is not self.plataforma:
            raise DestinoIncompativel(
                "O destino {!r} é da plataforma {}, não {}.".format(
                    destino.nome, destino.plataforma.value, self.plataforma.value
                )
            )

    def _postar(self, url, cabecalhos, corpo):
        resposta = self._transporte.postar(url, cabecalhos, corpo)
        return RespostaIntegracao(
            sucesso=200 <= resposta.codigo < 300,
            codigo=resposta.codigo,
            corpo=resposta.corpo,
        )
