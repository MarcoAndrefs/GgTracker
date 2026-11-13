"""Venda: representa a compra e as suas regras de estado."""

import hashlib
import re
from decimal import Decimal, InvalidOperation
from enum import Enum

from gg_tracker.dominio.clique_rastreado import CliqueRastreado
from gg_tracker.dominio.erros import (
    DadoObrigatorioAusente,
    MoedaInvalida,
    TransicaoInvalida,
    ValorInvalido,
)

MOEDAS_ACEITAS = frozenset({"BRL", "USD", "EUR", "GBP", "MXN"})


class StatusVenda(Enum):
    """Situações possíveis de uma venda."""

    PENDENTE = "pendente"
    APROVADA = "aprovada"
    RECUSADA = "recusada"
    REEMBOLSADA = "reembolsada"
    CHARGEBACK = "chargeback"


# De cada situação, para quais outras a venda pode ir.
# Uma venda reembolsada, por exemplo, não volta a ser aprovada.
_TRANSICOES_PERMITIDAS = {
    StatusVenda.PENDENTE: {StatusVenda.APROVADA, StatusVenda.RECUSADA},
    StatusVenda.APROVADA: {StatusVenda.REEMBOLSADA, StatusVenda.CHARGEBACK},
    StatusVenda.RECUSADA: set(),
    StatusVenda.REEMBOLSADA: set(),
    StatusVenda.CHARGEBACK: set(),
}


class Venda:
    """Uma compra feita por um cliente.

    Encapsulamento: todos os atributos são privados. O estado só muda pelos
    métodos da classe, que validam a regra antes de alterar qualquer coisa.
    O e-mail e o telefone do cliente nem chegam a ser guardados em texto
    puro: no momento em que a venda é criada, viram hash (SHA-256), e só o
    hash fica no objeto.

    Há duas formas de obter uma Venda:
      - Venda(...)            cria uma venda nova, a partir dos dados do cliente;
      - Venda.restaurar(...)  recria uma venda que já existia (lida do banco
                              de dados), a partir dos hashes guardados.
    """

    def __init__(self, id_venda, valor, moeda, produto, email,
                 telefone=None, clique=None, id_venda_original=None):
        if not id_venda:
            raise DadoObrigatorioAusente("A venda precisa de um identificador.")
        if not email:
            raise DadoObrigatorioAusente("A venda precisa do e-mail do cliente.")

        self.__id_venda = str(id_venda)
        self.__valor = self.__validar_valor(valor)
        self.__moeda = self.__validar_moeda(moeda)
        self.__produto = produto
        # O texto original é descartado aqui: só os hashes são guardados.
        digitos = re.sub(r"\D", "", str(telefone or ""))
        self.__email_hash = self.__gerar_hash(str(email).strip().lower())
        self.__telefone_hash = self.__gerar_hash("+" + digitos) if digitos else None
        self.__telefone_hash_so_digitos = self.__gerar_hash(digitos) if digitos else None
        self.__id_venda_original = id_venda_original
        self.__status = StatusVenda.PENDENTE
        self.__clique = None
        if clique is not None:
            self.associar_clique(clique)

    @classmethod
    def restaurar(cls, id_venda, valor, moeda, produto, status, email_hash,
                  telefone_hash=None, telefone_hash_so_digitos=None,
                  clique=None, id_venda_original=None):
        """Recria uma venda que já existia, como ela foi guardada.

        É o caminho usado ao ler do banco de dados, onde só existem os
        hashes do cliente. O valor e a moeda são validados de novo, e a
        situação precisa ser um StatusVenda.
        """
        if not id_venda:
            raise DadoObrigatorioAusente("A venda precisa de um identificador.")
        if not email_hash:
            raise DadoObrigatorioAusente("A venda precisa do hash do e-mail.")
        if not isinstance(status, StatusVenda):
            status = StatusVenda(status)  # aceita o texto guardado, ex.: "aprovada"

        venda = cls.__new__(cls)  # cria o objeto sem passar pelo __init__
        venda.__id_venda = str(id_venda)
        venda.__valor = cls.__validar_valor(valor)
        venda.__moeda = cls.__validar_moeda(moeda)
        venda.__produto = produto
        venda.__email_hash = email_hash
        venda.__telefone_hash = telefone_hash
        venda.__telefone_hash_so_digitos = telefone_hash_so_digitos
        venda.__id_venda_original = id_venda_original
        venda.__status = status
        venda.__clique = None
        if clique is not None:
            venda.associar_clique(clique)
        return venda

    # ----- leitura (somente leitura: não existem setters) -----

    @property
    def id_venda(self):
        return self.__id_venda

    @property
    def valor(self):
        return self.__valor

    @property
    def moeda(self):
        return self.__moeda

    @property
    def produto(self):
        return self.__produto

    @property
    def status(self):
        return self.__status

    @property
    def clique(self):
        """Associação: a venda pode guardar uma referência a um CliqueRastreado."""
        return self.__clique

    @property
    def id_venda_original(self):
        """Preenchido quando esta venda é complementar (upsell) de outra."""
        return self.__id_venda_original

    @property
    def eh_complementar(self):
        return self.__id_venda_original is not None

    @property
    def email_hash(self):
        """E-mail do cliente em SHA-256. O e-mail original não é guardado."""
        return self.__email_hash

    @property
    def telefone_hash(self):
        """Telefone em SHA-256 no formato internacional (+5585...), ou None."""
        return self.__telefone_hash

    @property
    def telefone_hash_so_digitos(self):
        """Telefone em SHA-256 só com os dígitos (5585...), como a Meta exige."""
        return self.__telefone_hash_so_digitos

    # ----- mudanças de estado -----

    def confirmar_pagamento(self):
        self.__mudar_status(StatusVenda.APROVADA)

    def recusar_pagamento(self):
        self.__mudar_status(StatusVenda.RECUSADA)

    def reembolsar(self):
        self.__mudar_status(StatusVenda.REEMBOLSADA)

    def registrar_chargeback(self):
        self.__mudar_status(StatusVenda.CHARGEBACK)

    def associar_clique(self, clique):
        if not isinstance(clique, CliqueRastreado):
            raise TypeError("O clique precisa ser um CliqueRastreado.")
        self.__clique = clique

    # ----- regras internas -----

    def __mudar_status(self, novo_status):
        self.__validar_transicao(novo_status)
        self.__status = novo_status

    def __validar_transicao(self, novo_status):
        if novo_status not in _TRANSICOES_PERMITIDAS[self.__status]:
            raise TransicaoInvalida(
                "Uma venda {} não pode passar para {}.".format(
                    self.__status.value, novo_status.value
                )
            )

    @staticmethod
    def __validar_valor(valor):
        try:
            valor = Decimal(str(valor))
        except (InvalidOperation, ValueError):
            raise ValorInvalido("O valor da venda precisa ser um número.")
        if not valor.is_finite() or valor <= 0:
            raise ValorInvalido("O valor da venda precisa ser maior que zero.")
        return valor

    @staticmethod
    def __validar_moeda(moeda):
        codigo = str(moeda or "").strip().upper()
        if codigo not in MOEDAS_ACEITAS:
            raise MoedaInvalida("Moeda não aceita: {!r}.".format(moeda))
        return codigo

    @staticmethod
    def __gerar_hash(texto):
        return hashlib.sha256(texto.encode("utf-8")).hexdigest()

    def resumo(self):
        """Dados da venda para exibição. O cliente só aparece em hash."""
        clique = self.__clique
        return {
            "id_venda": self.__id_venda,
            "valor": str(self.__valor),
            "moeda": self.__moeda,
            "produto": self.__produto,
            "status": self.__status.value,
            "email_hash": self.__email_hash,
            "telefone_hash": self.__telefone_hash,
            "id_venda_original": self.__id_venda_original,
            "clique": {
                "plataforma": clique.plataforma.value,
                "id_clique": clique.id_clique,
                "campanha": clique.campanha,
            } if clique else None,
        }

    def __repr__(self):
        # De propósito, sem e-mail nem telefone: o repr aparece em logs.
        return "Venda(id={!r}, valor={} {}, status={})".format(
            self.__id_venda, self.__valor, self.__moeda, self.__status.value
        )
