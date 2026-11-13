"""Notificacao: o aviso de pagamento enviado pelo gateway, já conferido."""

from datetime import datetime, timezone

from gg_tracker.dominio.clique_rastreado import CliqueRastreado, Plataforma
from gg_tracker.dominio.evento_rastreamento import TipoEvento


class NotificacaoInvalida(Exception):
    """A notificação veio incompleta ou em formato desconhecido."""


class Notificacao:
    """Os dados de uma notificação, lidos e conferidos uma única vez.

    O gateway manda um JSON (um dicionário). Esta classe lê cada campo,
    reclama se algo obrigatório faltar e entrega os dados prontos para o
    ProcessadorWebhook, que assim não precisa lidar com o dicionário cru.
    """

    def __init__(self, dados):
        if not isinstance(dados, dict):
            raise NotificacaoInvalida("A notificação precisa ser um objeto JSON.")

        self.dados = dados  # o dicionário original, guardado como veio

        self.id_transacao = str(self._obrigatorio(dados, "id_transacao"))
        self.tipo = self._ler_tipo(dados)
        self.aprovado = self._ler_aprovacao(dados)
        self.id_transacao_original = dados.get("id_transacao_original")
        self.valor = dados.get("valor")
        self.moeda = dados.get("moeda")
        self.produto = self._texto(dados.get("produto"))
        self.clique = self._ler_clique(dados)
        self.ocorrido_em = self._ler_momento(dados)

        cliente = dados.get("cliente")
        if not isinstance(cliente, dict):
            cliente = {}
        self.email = self._texto(cliente.get("email"))
        self.telefone = self._texto(cliente.get("telefone"))

        if self.eh_perda or self.tipo is TipoEvento.UPSELL:
            # Reembolso, chargeback e upsell sempre apontam para outra venda.
            self.id_transacao_original = str(
                self._obrigatorio(dados, "id_transacao_original")
            )
        if not self.eh_perda:
            # Compra, upsell e renovação criam uma venda: precisam dos dados dela.
            self._obrigatorio(dados, "valor")
            self._obrigatorio(dados, "moeda")
            if not self.email:
                raise NotificacaoInvalida("A notificação precisa do e-mail do cliente.")

    @property
    def eh_perda(self):
        """Reembolso e chargeback não criam venda: alteram uma que já existe."""
        return self.tipo in (TipoEvento.REEMBOLSO, TipoEvento.CHARGEBACK)

    @property
    def chave(self):
        """Identifica a notificação. É o que permite reconhecer uma repetida."""
        if self.eh_perda or self.aprovado:
            return "{}:{}".format(self.id_transacao, self.tipo.value)
        return "{}:recusado".format(self.id_transacao)

    # ----- leitura de cada campo -----

    @staticmethod
    def _texto(valor):
        """Devolve o valor como texto, ou None se veio vazio."""
        if valor is None or valor == "":
            return None
        return str(valor)

    @staticmethod
    def _obrigatorio(dados, campo):
        valor = dados.get(campo)
        if valor is None or valor == "":
            raise NotificacaoInvalida("Campo obrigatório ausente: {}.".format(campo))
        return valor

    @staticmethod
    def _ler_tipo(dados):
        texto = str(dados.get("tipo", "compra")).strip().lower()
        try:
            return TipoEvento(texto)
        except ValueError:
            raise NotificacaoInvalida("Tipo de evento desconhecido: {!r}.".format(texto))

    @staticmethod
    def _ler_aprovacao(dados):
        texto = str(dados.get("status", "aprovado")).strip().lower()
        if texto not in ("aprovado", "recusado"):
            raise NotificacaoInvalida("Status desconhecido: {!r}.".format(texto))
        return texto == "aprovado"

    @staticmethod
    def _ler_clique(dados):
        clique = dados.get("clique")
        if not clique:
            return None
        if not isinstance(clique, dict):
            raise NotificacaoInvalida("O campo clique precisa ser um objeto.")
        try:
            plataforma = Plataforma(str(clique.get("plataforma", "")).strip().lower())
        except ValueError:
            raise NotificacaoInvalida(
                "Plataforma do clique desconhecida: {!r}.".format(clique.get("plataforma"))
            )
        if not clique.get("id_clique"):
            raise NotificacaoInvalida("O clique precisa do campo id_clique.")
        return CliqueRastreado(
            plataforma, clique["id_clique"], clique.get("campanha"), clique.get("anuncio")
        )

    @staticmethod
    def _ler_momento(dados):
        texto = dados.get("ocorrido_em")
        if not texto:
            return None
        texto = str(texto).strip()
        if texto.endswith(("Z", "z")):
            texto = texto[:-1] + "+00:00"  # "Z" significa horário UTC
        try:
            momento = datetime.fromisoformat(texto)
        except ValueError:
            raise NotificacaoInvalida("Data inválida em ocorrido_em: {!r}.".format(texto))
        if momento.tzinfo is None:
            momento = momento.replace(tzinfo=timezone.utc)
        return momento.astimezone(timezone.utc)
