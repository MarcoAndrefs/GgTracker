"""IntegracaoMeta: envia vendas no formato da API de Conversões da Meta."""

from gg_tracker.aplicacao.integracao_anuncios import IntegracaoAnuncios
from gg_tracker.dominio.clique_rastreado import Plataforma


class IntegracaoMeta(IntegracaoAnuncios):
    """Subclasse concreta: herda o contrato e implementa o envio para a Meta."""

    URL = "https://graph.facebook.com/v22.0/{id_pixel}/events"

    @property
    def plataforma(self):
        return Plataforma.META

    def enviar_evento(self, evento, destino):
        self._conferir_destino(destino)
        url = self.URL.format(id_pixel=destino.id_pixel)
        corpo = self.montar_corpo(evento)
        corpo["access_token"] = destino.obter_token()
        return self._postar(url, {"Content-Type": "application/json"}, corpo)

    def montar_corpo(self, evento):
        """O corpo da requisição, ainda sem o token de acesso."""
        momento = int(evento.ocorrido_em.timestamp())
        dados_do_usuario = {"em": [evento.email_hash]}
        if evento.telefone_hash_so_digitos:
            # A Meta espera o telefone só com dígitos, sem o sinal de mais.
            dados_do_usuario["ph"] = [evento.telefone_hash_so_digitos]
        if evento.plataforma_de_origem is Plataforma.META:
            # A Meta espera o clique no formato fb.1.<momento>.<fbclid>
            dados_do_usuario["fbc"] = "fb.1.{}.{}".format(momento * 1000, evento.id_clique)

        return {
            "data": [
                {
                    "event_name": "Purchase",
                    "event_time": momento,
                    "event_id": evento.id_evento,
                    "action_source": "website",
                    "user_data": dados_do_usuario,
                    "custom_data": {
                        "currency": evento.moeda,
                        "value": float(evento.valor),
                        "content_name": evento.produto,
                    },
                }
            ]
        }
