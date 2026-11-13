"""Erros do domínio.

Cada regra de negócio que pode ser violada tem o seu próprio tipo de erro.
Todos herdam de ErroDeDominio, então quem chama pode tratar um erro
específico ou qualquer erro de regra de uma vez só.
"""


class ErroDeDominio(Exception):
    """Erro base: alguma regra do negócio foi violada."""


class ValorInvalido(ErroDeDominio):
    """O valor da venda é zero, negativo ou não é um número."""


class MoedaInvalida(ErroDeDominio):
    """A moeda informada não é aceita pelo sistema."""


class TransicaoInvalida(ErroDeDominio):
    """A venda não pode sair da situação atual para a situação pedida."""


class DadoObrigatorioAusente(ErroDeDominio):
    """Um dado obrigatório veio vazio."""
