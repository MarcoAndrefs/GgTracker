"""Conexão com o banco PostgreSQL.

O endereço do banco vem da variável de ambiente GG_BANCO_URL, como os tokens
das plataformas: nenhuma senha fica dentro do código. As mensagens de erro
nunca mostram o endereço, para a senha não aparecer em logs.
"""

import os
from contextlib import contextmanager

import psycopg

TEMPO_LIMITE_DE_CONEXAO = 5  # segundos


class BancoNaoConfigurado(Exception):
    """A variável GG_BANCO_URL não foi definida."""


class BancoIndisponivel(Exception):
    """Não foi possível conectar ao banco."""


def obter_url():
    """Lê o endereço do banco da variável de ambiente GG_BANCO_URL."""
    url = (os.environ.get("GG_BANCO_URL") or "").strip()
    if not url:
        raise BancoNaoConfigurado(
            "Defina a variável de ambiente GG_BANCO_URL com o endereço do banco."
        )
    return url


def conectar():
    """Abre uma conexão nova com o banco. Quem chama é responsável por fechá-la."""
    url = obter_url()
    try:
        return psycopg.connect(url, connect_timeout=TEMPO_LIMITE_DE_CONEXAO)
    except psycopg.Error as erro:
        # De propósito, sem a mensagem original: ela pode trazer dados da conexão.
        raise BancoIndisponivel(
            "Não foi possível conectar ao banco ({}). Confira se ele está no ar "
            "e se GG_BANCO_URL está correta.".format(type(erro).__name__)
        ) from None


@contextmanager
def transacao():
    """Abre uma conexão para uma transação.

    Ao sair do bloco sem erro, grava tudo (commit). Se ocorrer qualquer erro,
    desfaz tudo (rollback). Nos dois casos a conexão é fechada.

        with transacao() as conexao:
            conexao.execute("INSERT ...")
    """
    conexao = conectar()
    with conexao:
        yield conexao
