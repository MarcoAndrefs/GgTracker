"""EntregaEvento: controla o envio de um evento a um destino."""

from enum import Enum

from gg_tracker.dominio.erros import ErroDeDominio


class StatusEntrega(Enum):
    PENDENTE = "pendente"
    ENVIADA = "enviada"
    FALHOU = "falhou"


class EntregaJaConcluida(ErroDeDominio):
    """Tentativa de enviar de novo uma entrega que já deu certo."""


class LimiteDeTentativasAtingido(ErroDeDominio):
    """A entrega já falhou o número máximo de vezes."""


class EntregaEvento:
    """Um envio de um evento para um destino, com o seu histórico.

    Guarda quantas vezes já tentou, se deu certo e qual foi a última
    resposta. É a entrega que decide se ainda pode ser reenviada.
    """

    MAXIMO_DE_TENTATIVAS = 3

    def __init__(self, evento, destino):
        self.__evento = evento
        self.__destino = destino
        self.__status = StatusEntrega.PENDENTE
        self.__tentativas = 0
        self.__ultimo_codigo = None
        self.__ultimo_erro = None

    @property
    def evento(self):
        return self.__evento

    @property
    def destino(self):
        return self.__destino

    @property
    def status(self):
        return self.__status

    @property
    def tentativas(self):
        return self.__tentativas

    @property
    def ultimo_codigo(self):
        return self.__ultimo_codigo

    @property
    def ultimo_erro(self):
        return self.__ultimo_erro

    @property
    def pode_reenviar(self):
        return (self.__status is StatusEntrega.FALHOU
                and self.__tentativas < self.MAXIMO_DE_TENTATIVAS)

    def executar(self, integracao):
        """Envia o evento pela integração recebida e registra o resultado.

        Polimorfismo: a entrega não sabe se a integração é Meta, TikTok ou
        Google. Ela só chama enviar_evento(), e cada integração executa do
        seu jeito. Devolve True se o envio deu certo.
        """
        if self.__status is StatusEntrega.ENVIADA:
            raise EntregaJaConcluida("Esta entrega já foi enviada com sucesso.")
        if self.__tentativas >= self.MAXIMO_DE_TENTATIVAS:
            raise LimiteDeTentativasAtingido(
                "A entrega já falhou {} vezes.".format(self.__tentativas)
            )

        self.__tentativas += 1
        try:
            resposta = integracao.enviar_evento(self.__evento, self.__destino)
        except Exception as erro:  # falha de rede, por exemplo
            self.__registrar_falha(None, str(erro))
            return False

        if resposta.sucesso:
            self.__status = StatusEntrega.ENVIADA
            self.__ultimo_codigo = resposta.codigo
            self.__ultimo_erro = None
            return True

        self.__registrar_falha(resposta.codigo, "A plataforma recusou o envio.")
        return False

    def __registrar_falha(self, codigo, mensagem):
        self.__status = StatusEntrega.FALHOU
        self.__ultimo_codigo = codigo
        self.__ultimo_erro = mensagem

    def resumo(self):
        """Dados da entrega para exibição, sem nenhum dado pessoal ou token."""
        return {
            "id_evento": self.__evento.id_evento,
            "destino": self.__destino.nome,
            "plataforma": self.__destino.plataforma.value,
            "status": self.__status.value,
            "tentativas": self.__tentativas,
            "ultimo_codigo": self.__ultimo_codigo,
            "ultimo_erro": self.__ultimo_erro,
        }

    def __repr__(self):
        return "EntregaEvento(evento={!r}, destino={!r}, status={})".format(
            self.__evento.id_evento, self.__destino.nome, self.__status.value
        )
