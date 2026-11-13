"""CliqueRastreado: guarda a origem publicitária conhecida de uma venda."""

from enum import Enum

from gg_tracker.dominio.erros import DadoObrigatorioAusente


class Plataforma(Enum):
    """Plataformas de anúncio com as quais o sistema trabalha."""

    META = "meta"
    TIKTOK = "tiktok"
    GOOGLE = "google"


class CliqueRastreado:
    """O clique no anúncio que trouxe o cliente até a compra.

    É um objeto imutável: depois de criado, a origem do clique não muda.
    """

    def __init__(self, plataforma, id_clique, campanha=None, anuncio=None):
        if not isinstance(plataforma, Plataforma):
            raise TypeError("A plataforma precisa ser um valor de Plataforma.")
        if not id_clique or not str(id_clique).strip():
            raise DadoObrigatorioAusente("O clique precisa de um identificador.")

        self.__plataforma = plataforma
        self.__id_clique = str(id_clique).strip()
        self.__campanha = campanha
        self.__anuncio = anuncio

    @property
    def plataforma(self):
        return self.__plataforma

    @property
    def id_clique(self):
        return self.__id_clique

    @property
    def campanha(self):
        return self.__campanha

    @property
    def anuncio(self):
        return self.__anuncio

    def __repr__(self):
        return "CliqueRastreado(plataforma={}, id_clique={!r}, campanha={!r})".format(
            self.__plataforma.value, self.__id_clique, self.__campanha
        )
