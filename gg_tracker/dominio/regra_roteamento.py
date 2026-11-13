"""RegraRoteamento: seleciona os destinos conforme os critérios."""

from gg_tracker.dominio.destino_conversao import DestinoConversao


class RegraRoteamento:
    """Diz para quais destinos um evento deve seguir.

    Cada critério é opcional. Um critério não informado aceita qualquer
    valor; os informados precisam ser todos atendidos ao mesmo tempo.

    Exemplo: "vendas em USD que vieram do TikTok vão para o pixel TikTok US".
    """

    def __init__(self, nome, destinos, moedas=None, plataformas_de_origem=None,
                 produtos=None):
        destinos = list(destinos)
        if not destinos:
            raise ValueError("A regra precisa de pelo menos um destino.")
        for destino in destinos:
            if not isinstance(destino, DestinoConversao):
                raise TypeError("Os destinos precisam ser DestinoConversao.")

        self.__nome = nome
        self.__destinos = tuple(destinos)
        if moedas is not None:
            moedas = [str(moeda).strip().upper() for moeda in moedas]
        self.__moedas = self.__como_conjunto(moedas)
        self.__plataformas_de_origem = self.__como_conjunto(plataformas_de_origem)
        self.__produtos = self.__como_conjunto(produtos)

    @property
    def nome(self):
        return self.__nome

    @property
    def destinos(self):
        return self.__destinos

    def aplica_se_a(self, evento):
        """True quando o evento atende a todos os critérios da regra."""
        if self.__moedas is not None and evento.moeda not in self.__moedas:
            return False
        if (self.__plataformas_de_origem is not None
                and evento.plataforma_de_origem not in self.__plataformas_de_origem):
            return False
        if self.__produtos is not None and evento.produto not in self.__produtos:
            return False
        return True

    def destinos_para(self, evento):
        """Os destinos desta regra para o evento (vazio se a regra não se aplica)."""
        return list(self.__destinos) if self.aplica_se_a(evento) else []

    @staticmethod
    def __como_conjunto(valores):
        return frozenset(valores) if valores is not None else None

    def __repr__(self):
        return "RegraRoteamento(nome={!r}, destinos={})".format(
            self.__nome, [destino.nome for destino in self.__destinos]
        )
