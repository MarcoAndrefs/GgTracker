"""IntegracaoGoogle: envia vendas como conversões de clique do Google Ads."""

from datetime import timezone

from gg_tracker.aplicacao.integracao_anuncios import IntegracaoAnuncios
from gg_tracker.dominio.clique_rastreado import Plataforma


class IntegracaoGoogle(IntegracaoAnuncios):
    """Subclasse concreta: herda o contrato e implementa o envio para o Google.

    No Google, o destino usa id_conta como a conta de anúncio e id_pixel
    como a ação de conversão.
    """

    URL = "https://googleads.googleapis.com/v17/customers/{id_conta}:uploadClickConversions"

    @property
    def plataforma(self):
        return Plataforma.GOOGLE

    def enviar_evento(self, evento, destino):
        self._conferir_destino(destino)
        url = self.URL.format(id_conta=destino.id_conta)
        cabecalhos = {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + destino.obter_token(),
        }
        return self._postar(url, cabecalhos, self.montar_corpo(evento, destino))

    def montar_corpo(self, evento, destino):
        conversao = {
            "conversionAction": "customers/{}/conversionActions/{}".format(
                destino.id_conta, destino.id_pixel
            ),
            "conversionDateTime": evento.ocorrido_em.astimezone(timezone.utc).strftime(
                "%Y-%m-%d %H:%M:%S+00:00"
            ),
            "conversionValue": float(evento.valor),
            "currencyCode": evento.moeda,
            "orderId": evento.id_evento,
            "userIdentifiers": [{"hashedEmail": evento.email_hash}],
        }
        if evento.telefone_hash:
            conversao["userIdentifiers"].append(
                {"hashedPhoneNumber": evento.telefone_hash}
            )
        if evento.plataforma_de_origem is Plataforma.GOOGLE:
            conversao["gclid"] = evento.id_clique

        return {"conversions": [conversao], "partialFailure": True}
