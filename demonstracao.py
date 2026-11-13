"""Demonstração do backend sem subir o servidor.

Rode com:  python demonstracao.py

Simula as notificações de um gateway de pagamento e mostra o que o
ProcessadorWebhook faz com cada uma. Nenhuma chamada sai para a internet.
"""

from gg_tracker.infraestrutura.configuracao import montar_processador
from gg_tracker.infraestrutura.transporte_simulado import TransporteSimulado

COMPRA = {
    "id_transacao": "T-1001",
    "tipo": "compra",
    "status": "aprovado",
    "valor": "97.00",
    "moeda": "USD",
    "produto": "Curso de Inglês",
    "cliente": {"email": "Maria@Exemplo.com", "telefone": "+55 (85) 99999-0000"},
    "clique": {"plataforma": "tiktok", "id_clique": "ttclid-abc123", "campanha": "CAT-US-01"},
}

UPSELL = {
    "id_transacao": "T-1002",
    "tipo": "upsell",
    "id_transacao_original": "T-1001",
    "valor": "47.00",
    "moeda": "USD",
    "produto": "Aulas ao vivo",
    "cliente": {"email": "maria@exemplo.com"},
}

COMPRA_RECUSADA = {
    "id_transacao": "T-1003",
    "tipo": "compra",
    "status": "recusado",
    "valor": "97.00",
    "moeda": "USD",
    "cliente": {"email": "joao@exemplo.com"},
    "clique": {"plataforma": "meta", "id_clique": "fbclid-xyz789"},
}

REEMBOLSO = {
    "id_transacao": "R-2001",
    "tipo": "reembolso",
    "id_transacao_original": "T-1001",
}


def mostrar(titulo, resultado):
    print("\n" + titulo)
    print("  situação:", resultado.situacao.value)
    if resultado.detalhe:
        print("  detalhe: ", resultado.detalhe)
    for entrega in resultado.entregas:
        print("  entrega: {} -> {} ({} tentativa)".format(
            entrega.destino.nome, entrega.status.value, entrega.tentativas
        ))


def main():
    transporte = TransporteSimulado()
    processador = montar_processador(transporte)

    mostrar("1. Compra aprovada vinda do TikTok", processador.processar(COMPRA))
    mostrar("2. A mesma notificação chega de novo", processador.processar(COMPRA))
    mostrar("3. Venda complementar (upsell) da mesma cliente", processador.processar(UPSELL))
    mostrar("4. Pagamento recusado", processador.processar(COMPRA_RECUSADA))
    mostrar("5. Reembolso da primeira compra", processador.processar(REEMBOLSO))

    print("\nSituação final da venda T-1001:", processador.buscar_venda("T-1001"))
    print("Requisições que iriam para as plataformas:", len(transporte.requisicoes))

    usuario = transporte.requisicoes[0]["corpo"]["data"][0]["user"]
    print("E-mail enviado ao TikTok (só o hash):", usuario["email"])


if __name__ == "__main__":
    main()
