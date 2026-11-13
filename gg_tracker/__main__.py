"""Sobe o servidor com: python -m gg_tracker"""

import os

from gg_tracker.infraestrutura.servidor import criar_app

if __name__ == "__main__":
    # A porta padrão é 5050 porque, no macOS, a 5000 costuma estar ocupada.
    # Dentro do Docker, GG_HOST vale 0.0.0.0 para o servidor aceitar
    # conexões vindas de fora do contêiner.
    host = os.environ.get("GG_HOST", "127.0.0.1")
    porta = int(os.environ.get("GG_PORTA", "5050"))
    criar_app().run(host=host, port=porta)
