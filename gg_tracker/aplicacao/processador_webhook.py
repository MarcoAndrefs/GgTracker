"""ProcessadorWebhook: coordena o tratamento da notificação de pagamento."""

import hashlib
import hmac
import json
from enum import Enum

from gg_tracker.aplicacao.armazenamento import Armazenamento, ArmazenamentoEmMemoria
from gg_tracker.aplicacao.notificacao import Notificacao, NotificacaoInvalida
from gg_tracker.dominio.entrega_evento import EntregaEvento
from gg_tracker.dominio.erros import ErroDeDominio
from gg_tracker.dominio.evento_rastreamento import EventoRastreamento, TipoEvento
from gg_tracker.dominio.venda import StatusVenda, Venda


class AssinaturaInvalida(Exception):
    """A assinatura não confere: a notificação não veio do gateway."""


class Situacao(Enum):
    """O que o processador fez com a notificação."""

    PROCESSADA = "processada"
    DUPLICADA = "duplicada"
    PAGAMENTO_RECUSADO = "pagamento_recusado"
    REGISTRADA_SEM_ENVIO = "registrada_sem_envio"
    AGUARDANDO_COMPRA_ORIGINAL = "aguardando_compra_original"
    IGNORADA = "ignorada"


class ResultadoProcessamento:
    """O resultado de processar uma notificação."""

    def __init__(self, situacao, id_evento, detalhe="", entregas=None, liberados=None):
        self.situacao = situacao
        self.id_evento = id_evento
        self.detalhe = detalhe
        self.entregas = list(entregas or [])
        # Vendas complementares que estavam em espera e foram liberadas agora.
        self.liberados = list(liberados or [])

    def resumo(self):
        return {
            "situacao": self.situacao.value,
            "id_evento": self.id_evento,
            "detalhe": self.detalhe,
            "entregas": [entrega.resumo() for entrega in self.entregas],
            "liberados": [resultado.resumo() for resultado in self.liberados],
        }


def calcular_assinatura(segredo, corpo_bruto):
    """HMAC-SHA256 do corpo da notificação, usando o segredo combinado com o gateway."""
    return hmac.new(segredo.encode("utf-8"), corpo_bruto, hashlib.sha256).hexdigest()


class ProcessadorWebhook:
    """Recebe a notificação do gateway e conduz todas as etapas.

    Abstração: quem usa o processador chama receber() ou processar() e não
    precisa conhecer as etapas internas (autenticar, evitar duplicidade,
    classificar, rotear e enviar).

    Encapsulamento: o armazenamento é privado. Só o próprio processador
    grava nele, e é isso que garante que uma venda não seja enviada duas
    vezes.

    Onde os dados ficam é decidido por quem cria o processador, ao entregar
    um Armazenamento. Sem nenhum, os dados ficam em memória.
    """

    def __init__(self, regras, integracoes, segredo=None, armazenamento=None):
        if armazenamento is None:
            armazenamento = ArmazenamentoEmMemoria()
        if not isinstance(armazenamento, Armazenamento):
            raise TypeError("O armazenamento precisa herdar de Armazenamento.")

        self.__regras = list(regras)
        self.__integracoes = {
            integracao.plataforma: integracao for integracao in integracoes
        }
        self.__segredo = segredo
        self.__armazenamento = armazenamento

        for regra in self.__regras:
            for destino in regra.destinos:
                if destino.plataforma not in self.__integracoes:
                    raise ValueError(
                        "Não há integração para a plataforma do destino {!r}.".format(
                            destino.nome
                        )
                    )

    # ----- leitura -----

    @property
    def entregas(self):
        """Histórico de entregas (cópia: a lista interna não é exposta)."""
        return tuple(self.__armazenamento.listar_entregas())

    @property
    def vendas(self):
        """Todas as vendas registradas (cópia)."""
        return tuple(self.__armazenamento.listar_vendas())

    @property
    def total_de_vendas(self):
        return self.__armazenamento.total_de_vendas()

    def buscar_venda(self, id_venda):
        return self.__armazenamento.buscar_venda(str(id_venda))

    # ----- entrada -----

    def receber(self, corpo_bruto, assinatura=None):
        """Trata a notificação como ela chega do gateway (bytes + assinatura)."""
        self.__autenticar(corpo_bruto, assinatura)
        try:
            dados = json.loads(corpo_bruto)
        except ValueError:
            raise NotificacaoInvalida("O corpo da notificação não é um JSON válido.")
        return self.processar(dados)

    def processar(self, dados):
        """Trata uma notificação já convertida em dicionário."""
        notificacao = Notificacao(dados)

        if self.__armazenamento.notificacao_ja_processada(notificacao.chave):
            return ResultadoProcessamento(
                Situacao.DUPLICADA, notificacao.chave, "Esta notificação já foi processada."
            )
        if notificacao.eh_perda:
            return self.__registrar_perda(notificacao)
        return self.__registrar_venda(notificacao)

    def reenviar_falhas(self):
        """Tenta de novo as entregas que falharam e ainda podem ser reenviadas."""
        reenviadas = []
        for entrega in self.__armazenamento.listar_entregas():
            if entrega.pode_reenviar:
                entrega.executar(self.__integracoes[entrega.destino.plataforma])
                self.__armazenamento.salvar_entrega(entrega)
                reenviadas.append(entrega)
        return reenviadas

    # ----- etapas internas -----

    def __autenticar(self, corpo_bruto, assinatura):
        if self.__segredo is None:
            return  # sem segredo configurado (modo de desenvolvimento)
        esperada = calcular_assinatura(self.__segredo, corpo_bruto)
        recebida = (assinatura or "").encode("utf-8")
        if not hmac.compare_digest(esperada.encode("utf-8"), recebida):
            raise AssinaturaInvalida("A assinatura da notificação não confere.")

    def __registrar_venda(self, notificacao):
        """Compra, venda complementar (upsell) ou renovação."""
        chave = notificacao.chave
        armazenamento = self.__armazenamento
        venda_original = None

        if notificacao.tipo is TipoEvento.UPSELL:
            venda_original = armazenamento.buscar_venda(notificacao.id_transacao_original)
            if venda_original is None:
                # O upsell chegou antes da compra: fica guardado esperando.
                armazenamento.guardar_upsell_em_espera(
                    notificacao.id_transacao_original, notificacao.dados
                )
                armazenamento.marcar_notificacao_processada(chave)
                return ResultadoProcessamento(
                    Situacao.AGUARDANDO_COMPRA_ORIGINAL, chave,
                    "A compra original ainda não chegou.",
                )

        existente = armazenamento.buscar_venda(notificacao.id_transacao)
        if existente is not None and existente.status is not StatusVenda.RECUSADA:
            # Já existe uma venda com este identificador: não é sobrescrita.
            # (Uma venda recusada pode ser tentada de novo e aprovada.)
            armazenamento.marcar_notificacao_processada(chave)
            return ResultadoProcessamento(
                Situacao.IGNORADA, chave, "Já existe uma venda com este identificador."
            )

        # Se o valor ou a moeda forem inválidos, a Venda recusa aqui e
        # nada é registrado.
        venda = self.__criar_venda(notificacao, venda_original)

        if not notificacao.aprovado:
            venda.recusar_pagamento()
            armazenamento.salvar_venda(venda)
            armazenamento.marcar_notificacao_processada(chave)
            return ResultadoProcessamento(
                Situacao.PAGAMENTO_RECUSADO, chave,
                "Pagamento recusado não é contabilizado como venda.",
            )

        venda.confirmar_pagamento()
        armazenamento.salvar_venda(venda)
        armazenamento.marcar_notificacao_processada(chave)
        evento = EventoRastreamento(chave, notificacao.tipo, venda, notificacao.ocorrido_em)

        if not evento.conta_como_nova_venda:
            return ResultadoProcessamento(
                Situacao.REGISTRADA_SEM_ENVIO, chave,
                "Renovação não é enviada como nova venda.",
            )

        entregas = self.__entregar(evento)
        liberados = []
        if notificacao.tipo is TipoEvento.COMPRA:
            liberados = self.__liberar_complementares(venda.id_venda)

        detalhe = "" if entregas else "Nenhuma regra de envio se aplica a esta venda."
        return ResultadoProcessamento(
            Situacao.PROCESSADA, chave, detalhe, entregas, liberados
        )

    def __registrar_perda(self, notificacao):
        """Reembolso ou chargeback: muda a venda, mas não envia nada."""
        venda = self.__armazenamento.buscar_venda(notificacao.id_transacao_original)
        if venda is None:
            return ResultadoProcessamento(
                Situacao.IGNORADA, notificacao.chave, "A venda original não foi encontrada."
            )

        if notificacao.tipo is TipoEvento.REEMBOLSO:
            venda.reembolsar()
        else:
            venda.registrar_chargeback()
        self.__armazenamento.salvar_venda(venda)  # grava a nova situação
        self.__armazenamento.marcar_notificacao_processada(notificacao.chave)
        return ResultadoProcessamento(
            Situacao.REGISTRADA_SEM_ENVIO, notificacao.chave,
            "A venda foi marcada como {}.".format(venda.status.value),
        )

    def __liberar_complementares(self, id_da_compra):
        """A compra chegou: processa os upsells que estavam esperando por ela."""
        liberados = []
        for dados in self.__armazenamento.retirar_upsells_em_espera(id_da_compra):
            notificacao = Notificacao(dados)
            try:
                liberados.append(self.__registrar_venda(notificacao))
            except ErroDeDominio as erro:
                # Um upsell inválido não pode derrubar a compra.
                liberados.append(
                    ResultadoProcessamento(Situacao.IGNORADA, notificacao.chave, str(erro))
                )
        return liberados

    def __entregar(self, evento):
        entregas = []
        for destino in self.__selecionar_destinos(evento):
            entrega = EntregaEvento(evento, destino)
            # Polimorfismo: a mesma chamada serve para qualquer plataforma.
            entrega.executar(self.__integracoes[destino.plataforma])
            self.__armazenamento.salvar_entrega(entrega)
            entregas.append(entrega)
        return entregas

    def __selecionar_destinos(self, evento):
        destinos = []
        for regra in self.__regras:
            for destino in regra.destinos_para(evento):
                if destino not in destinos:  # o mesmo destino não recebe duas vezes
                    destinos.append(destino)
        return destinos

    @staticmethod
    def __criar_venda(notificacao, venda_original):
        clique = notificacao.clique
        if clique is None and venda_original is not None:
            # O upsell herda a origem da compra que o gerou.
            clique = venda_original.clique

        return Venda(
            id_venda=notificacao.id_transacao,
            valor=notificacao.valor,
            moeda=notificacao.moeda,
            produto=notificacao.produto,
            email=notificacao.email,
            telefone=notificacao.telefone,
            clique=clique,
            id_venda_original=venda_original.id_venda if venda_original else None,
        )
