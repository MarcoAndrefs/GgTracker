"""Confere se o backend consegue falar com o banco.

Com o banco no ar (docker compose up banco), defina GG_BANCO_URL e rode:

    python teste_conexao.py
"""

from gg_tracker.infraestrutura.banco import (
    BancoIndisponivel,
    BancoNaoConfigurado,
    transacao,
)

TABELAS_ESPERADAS = {
    "vendas",
    "eventos",
    "entregas",
    "notificacoes_processadas",
    "complementares_em_espera",
}


def main():
    try:
        with transacao() as conexao:
            versao = conexao.execute("SELECT version()").fetchone()[0]
            linhas = conexao.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
                "ORDER BY table_name"
            ).fetchall()
    except (BancoNaoConfigurado, BancoIndisponivel) as erro:
        print("FALHA:", erro)
        return 1

    tabelas = {linha[0] for linha in linhas}
    print("OK: conectado ao banco.")
    print(versao)
    print("Tabelas encontradas:", ", ".join(sorted(tabelas)) or "nenhuma")

    faltando = TABELAS_ESPERADAS - tabelas
    if faltando:
        print("ATENCAO: faltam as tabelas:", ", ".join(sorted(faltando)))
        print("Rode o banco/schema.sql antes de continuar.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
