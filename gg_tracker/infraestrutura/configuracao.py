"""Monta o processador com os destinos e as regras de demonstração.

Os tokens vêm de variáveis de ambiente. Sem elas, entram valores de
demonstração, que servem porque o transporte é simulado.
"""

import os

from gg_tracker.aplicacao.processador_webhook import ProcessadorWebhook
from gg_tracker.dominio.clique_rastreado import Plataforma
from gg_tracker.dominio.destino_conversao import DestinoConversao
from gg_tracker.dominio.regra_roteamento import RegraRoteamento
from gg_tracker.infraestrutura.integracao_google import IntegracaoGoogle
from gg_tracker.infraestrutura.integracao_meta import IntegracaoMeta
from gg_tracker.infraestrutura.integracao_tiktok import IntegracaoTikTok
from gg_tracker.infraestrutura.transporte_simulado import TransporteSimulado

TOKEN_DE_DEMONSTRACAO = "token-de-demonstracao"


def montar_processador(transporte=None, segredo=None, armazenamento=None):
    """Cria um ProcessadorWebhook pronto para uso.

    Cada venda segue para o pixel da plataforma de onde veio o clique.

    O armazenamento é opcional: sem ele, os dados ficam em memória. Para
    usar um banco de dados, passe aqui um objeto que herde de Armazenamento.
    """
    transporte = transporte or TransporteSimulado()
    if segredo is None:
        segredo = os.environ.get("GG_SEGREDO_WEBHOOK") or None

    pixel_tiktok = DestinoConversao(
        "Pixel TikTok", Plataforma.TIKTOK, "PIXEL-TIKTOK-DEMO",
        os.environ.get("GG_TOKEN_TIKTOK") or TOKEN_DE_DEMONSTRACAO,
    )
    pixel_meta = DestinoConversao(
        "Pixel Meta", Plataforma.META, "PIXEL-META-DEMO",
        os.environ.get("GG_TOKEN_META") or TOKEN_DE_DEMONSTRACAO,
    )
    conversao_google = DestinoConversao(
        "Conversão Google", Plataforma.GOOGLE, "ACAO-GOOGLE-DEMO",
        os.environ.get("GG_TOKEN_GOOGLE") or TOKEN_DE_DEMONSTRACAO,
        id_conta="CONTA-GOOGLE-DEMO",
    )

    regras = [
        RegraRoteamento("Vendas do TikTok", [pixel_tiktok],
                        plataformas_de_origem=[Plataforma.TIKTOK]),
        RegraRoteamento("Vendas da Meta", [pixel_meta],
                        plataformas_de_origem=[Plataforma.META]),
        RegraRoteamento("Vendas do Google", [conversao_google],
                        plataformas_de_origem=[Plataforma.GOOGLE]),
    ]
    integracoes = [
        IntegracaoTikTok(transporte),
        IntegracaoMeta(transporte),
        IntegracaoGoogle(transporte),
    ]
    return ProcessadorWebhook(
        regras, integracoes, segredo=segredo, armazenamento=armazenamento
    )
