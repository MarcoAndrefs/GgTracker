"""IntegracaoTikTok: envia vendas no formato da Events API do TikTok."""

from gg_tracker.aplicacao.integracao_anuncios import IntegracaoAnuncios
from gg_tracker.dominio.clique_rastreado import Plataforma


class IntegracaoTikTok(IntegracaoAnuncios):
    """Subclasse concreta: herda o contrato e implementa o envio para o TikTok."""

    URL = "https://business-api.tiktok.com/open_api/v1.3/event/track/"

    @property
    def plataforma(self):
        return Plataforma.TIKTOK

    def enviar_evento(self, evento, destino):
        self._conferir_destino(destino)
        cabecalhos = {
            "Content-Type": "application/json",
            "Access-Token": destino.obter_token(),
        }
        return self._postar(self.URL, cabecalhos, self.montar_corpo(evento, destino))

    def montar_corpo(self, evento, destino):
        usuario = {"email": evento.email_hash}
        if evento.telefone_hash:
            usuario["phone"] = evento.telefone_hash
        if evento.plataforma_de_origem is Plataforma.TIKTOK:
            usuario["ttclid"] = evento.id_clique

        return {
            "event_source": "web",
            "event_source_id": destino.id_pixel,
            "data": [
                {
                    "event": "CompletePayment",
                    "event_time": int(evento.ocorrido_em.timestamp()),
                    "event_id": evento.id_evento,
                    "user": usuario,
                    "properties": {
                        "currency": evento.moeda,
                        "value": float(evento.valor),
                        "content_name": evento.produto,
                    },
                }
            ],
        }
