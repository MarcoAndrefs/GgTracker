"""EventoRastreamento: representa uma ocorrência identificada pelo sistema."""

from datetime import datetime, timezone
from enum import Enum

from gg_tracker.dominio.venda import Venda


class TipoEvento(Enum):
    """O que aconteceu com a venda."""

    COMPRA = "compra"
    UPSELL = "upsell"
    RENOVACAO = "renovacao"
    REEMBOLSO = "reembolso"
    CHARGEBACK = "chargeback"


# Só estes tipos são uma aquisição nova e seguem para as plataformas de anúncio.
_TIPOS_DE_NOVA_VENDA = frozenset({TipoEvento.COMPRA, TipoEvento.UPSELL})


class EventoRastreamento:
    """Algo que aconteceu com uma venda, já pronto para ser enviado.

    Associação: o evento guarda uma referência à Venda. Os dados que as
    integrações precisam são lidos da venda por meio do evento, e o cliente
    só aparece em hash.
    """

    def __init__(self, id_evento, tipo, venda, ocorrido_em=None):
        if not isinstance(tipo, TipoEvento):
            raise TypeError("O tipo precisa ser um valor de TipoEvento.")
        if not isinstance(venda, Venda):
            raise TypeError("O evento precisa estar ligado a uma Venda.")

        self.__id_evento = str(id_evento)
        self.__tipo = tipo
        self.__venda = venda
        self.__ocorrido_em = ocorrido_em or datetime.now(timezone.utc)

    @property
    def id_evento(self):
        return self.__id_evento

    @property
    def tipo(self):
        return self.__tipo

    @property
    def venda(self):
        return self.__venda

    @property
    def ocorrido_em(self):
        return self.__ocorrido_em

    @property
    def conta_como_nova_venda(self):
        """Renovação, reembolso e chargeback não são vendas novas."""
        return self.__tipo in _TIPOS_DE_NOVA_VENDA

    # ----- atalhos de leitura usados pelas integrações -----

    @property
    def valor(self):
        return self.__venda.valor

    @property
    def moeda(self):
        return self.__venda.moeda

    @property
    def produto(self):
        return self.__venda.produto

    @property
    def email_hash(self):
        return self.__venda.email_hash

    @property
    def telefone_hash(self):
        return self.__venda.telefone_hash

    @property
    def telefone_hash_so_digitos(self):
        return self.__venda.telefone_hash_so_digitos

    @property
    def clique(self):
        return self.__venda.clique

    @property
    def id_clique(self):
        clique = self.__venda.clique
        return clique.id_clique if clique else None

    @property
    def plataforma_de_origem(self):
        clique = self.__venda.clique
        return clique.plataforma if clique else None

    def __repr__(self):
        return "EventoRastreamento(id={!r}, tipo={}, venda={!r})".format(
            self.__id_evento, self.__tipo.value, self.__venda.id_venda
        )
