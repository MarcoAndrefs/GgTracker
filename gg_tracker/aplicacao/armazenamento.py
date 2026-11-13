"""Armazenamento: onde o ProcessadorWebhook guarda e busca os seus dados."""

from abc import ABC, abstractmethod


class Armazenamento(ABC):
    """Contrato de armazenamento usado pelo ProcessadorWebhook.

    O processador não sabe onde os dados ficam. Ele só chama estes métodos.
    Hoje a implementação é em memória (ArmazenamentoEmMemoria, abaixo). Para
    usar um banco de dados, basta criar outra classe que herde desta e
    entregá-la ao processador: nenhuma regra de negócio precisa mudar.
    """

    # ----- vendas -----

    @abstractmethod
    def salvar_venda(self, venda):
        """Guarda a venda. Se já existe uma com o mesmo id, substitui.

        É chamado de novo sempre que a situação da venda muda.
        """

    @abstractmethod
    def buscar_venda(self, id_venda):
        """Devolve a Venda com este id, ou None se não existir."""

    @abstractmethod
    def listar_vendas(self):
        """Devolve todas as vendas, na ordem em que foram registradas."""

    @abstractmethod
    def total_de_vendas(self):
        """Quantas vendas estão guardadas."""

    # ----- notificações já tratadas (para não processar a mesma duas vezes) -----

    @abstractmethod
    def notificacao_ja_processada(self, chave):
        """True se uma notificação com esta chave já foi tratada."""

    @abstractmethod
    def marcar_notificacao_processada(self, chave):
        """Registra que a notificação com esta chave foi tratada."""

    # ----- vendas complementares que chegaram antes da compra -----

    @abstractmethod
    def guardar_upsell_em_espera(self, id_da_compra, dados):
        """Guarda o dicionário da notificação até a compra original chegar."""

    @abstractmethod
    def retirar_upsells_em_espera(self, id_da_compra):
        """Devolve e remove os dicionários que esperavam por esta compra."""

    # ----- entregas -----

    @abstractmethod
    def salvar_entrega(self, entrega):
        """Guarda a entrega. É chamado de novo depois de cada tentativa."""

    @abstractmethod
    def listar_entregas(self):
        """Devolve todas as entregas, na ordem em que foram criadas."""


class ArmazenamentoEmMemoria(Armazenamento):
    """Guarda tudo em memória. Os dados se perdem ao reiniciar o programa."""

    def __init__(self):
        self.__vendas = {}
        self.__chaves_processadas = set()
        self.__upsells_em_espera = {}
        self.__entregas = []

    def salvar_venda(self, venda):
        self.__vendas[venda.id_venda] = venda

    def buscar_venda(self, id_venda):
        return self.__vendas.get(str(id_venda))

    def listar_vendas(self):
        return list(self.__vendas.values())

    def total_de_vendas(self):
        return len(self.__vendas)

    def notificacao_ja_processada(self, chave):
        return chave in self.__chaves_processadas

    def marcar_notificacao_processada(self, chave):
        self.__chaves_processadas.add(chave)

    def guardar_upsell_em_espera(self, id_da_compra, dados):
        self.__upsells_em_espera.setdefault(str(id_da_compra), []).append(dados)

    def retirar_upsells_em_espera(self, id_da_compra):
        return self.__upsells_em_espera.pop(str(id_da_compra), [])

    def salvar_entrega(self, entrega):
        if entrega not in self.__entregas:
            self.__entregas.append(entrega)

    def listar_entregas(self):
        return list(self.__entregas)
