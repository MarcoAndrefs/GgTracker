"""Testes do Armazenamento e da reconstrução da Venda (Venda.restaurar).

São os dois pontos de encaixe do banco de dados.
"""

from unittest.mock import Mock

import pytest

from gg_tracker.aplicacao.armazenamento import Armazenamento, ArmazenamentoEmMemoria
from gg_tracker.aplicacao.integracao_anuncios import RespostaHttp
from gg_tracker.aplicacao.processador_webhook import ProcessadorWebhook, Situacao
from gg_tracker.dominio.clique_rastreado import CliqueRastreado, Plataforma
from gg_tracker.dominio.erros import (
    DadoObrigatorioAusente,
    MoedaInvalida,
    TransicaoInvalida,
    ValorInvalido,
)
from gg_tracker.dominio.venda import StatusVenda, Venda
from gg_tracker.infraestrutura.configuracao import montar_processador

COMPRA = {
    "id_transacao": "T-1", "tipo": "compra", "valor": "97.00", "moeda": "USD",
    "produto": "Curso", "cliente": {"email": "maria@exemplo.com", "telefone": "+5585999990000"},
    "clique": {"plataforma": "tiktok", "id_clique": "clique-123", "campanha": "CAT-US-01"},
}
UPSELL = {
    "id_transacao": "T-2", "tipo": "upsell", "id_transacao_original": "T-1",
    "valor": "47.00", "moeda": "USD", "cliente": {"email": "maria@exemplo.com"},
}
REEMBOLSO = {"id_transacao": "R-1", "tipo": "reembolso", "id_transacao_original": "T-1"}


def criar_transporte():
    transporte = Mock()
    transporte.postar.return_value = RespostaHttp(200, {})
    return transporte


# ----- Venda.restaurar -----

def test_venda_restaurada_e_igual_a_original():
    original = Venda("T-1", "97.00", "USD", "Curso", "maria@exemplo.com",
                     telefone="+5585999990000",
                     clique=CliqueRastreado(Plataforma.TIKTOK, "clique-123"))
    original.confirmar_pagamento()

    # Estes são os campos que um banco de dados guardaria.
    restaurada = Venda.restaurar(
        id_venda=original.id_venda,
        valor=str(original.valor),
        moeda=original.moeda,
        produto=original.produto,
        status=original.status.value,  # o texto guardado: "aprovada"
        email_hash=original.email_hash,
        telefone_hash=original.telefone_hash,
        telefone_hash_so_digitos=original.telefone_hash_so_digitos,
        clique=CliqueRastreado(Plataforma.TIKTOK, "clique-123"),
    )

    assert restaurada.id_venda == "T-1"
    assert restaurada.valor == original.valor
    assert restaurada.status is StatusVenda.APROVADA
    assert restaurada.email_hash == original.email_hash
    assert restaurada.telefone_hash == original.telefone_hash
    assert restaurada.telefone_hash_so_digitos == original.telefone_hash_so_digitos
    assert restaurada.clique.id_clique == "clique-123"


def test_venda_restaurada_continua_seguindo_as_regras():
    restaurada = Venda.restaurar("T-1", "97.00", "USD", "Curso", StatusVenda.REEMBOLSADA, "hash")
    with pytest.raises(TransicaoInvalida):
        restaurada.confirmar_pagamento()

    aprovada = Venda.restaurar("T-2", "97.00", "USD", "Curso", "aprovada", "hash")
    aprovada.reembolsar()
    assert aprovada.status is StatusVenda.REEMBOLSADA


def test_restaurar_valida_os_dados_guardados():
    with pytest.raises(ValorInvalido):
        Venda.restaurar("T-1", "-1", "USD", "Curso", "aprovada", "hash")
    with pytest.raises(MoedaInvalida):
        Venda.restaurar("T-1", "97", "XYZ", "Curso", "aprovada", "hash")
    with pytest.raises(ValueError):
        Venda.restaurar("T-1", "97", "USD", "Curso", "situacao-que-nao-existe", "hash")
    with pytest.raises(DadoObrigatorioAusente):
        Venda.restaurar("T-1", "97", "USD", "Curso", "aprovada", "")


def test_venda_nao_guarda_o_email_em_texto_puro():
    venda = Venda("T-1", "97.00", "USD", "Curso", "maria@exemplo.com", telefone="85999990000")
    guardado = repr(vars(venda))
    assert "maria@exemplo.com" not in guardado
    assert "85999990000" not in guardado


# ----- Armazenamento -----

def test_armazenamento_e_abstrato():
    with pytest.raises(TypeError):
        Armazenamento()


def test_processador_recusa_armazenamento_que_nao_segue_o_contrato():
    with pytest.raises(TypeError):
        montar_processador(criar_transporte(), armazenamento=object())


def test_processador_grava_tudo_pelo_armazenamento_recebido():
    armazenamento = ArmazenamentoEmMemoria()
    processador = montar_processador(criar_transporte(), armazenamento=armazenamento)

    processador.processar(COMPRA)

    assert armazenamento.buscar_venda("T-1").status is StatusVenda.APROVADA
    assert armazenamento.notificacao_ja_processada("T-1:compra")
    assert len(armazenamento.listar_entregas()) == 1


def test_dados_sobrevivem_a_troca_do_processador():
    """Simula reiniciar o programa mantendo o mesmo armazenamento (um banco)."""
    armazenamento = ArmazenamentoEmMemoria()
    transporte = criar_transporte()
    montar_processador(transporte, armazenamento=armazenamento).processar(COMPRA)

    novo = montar_processador(transporte, armazenamento=armazenamento)

    assert novo.processar(COMPRA).situacao is Situacao.DUPLICADA
    assert novo.processar(UPSELL).situacao is Situacao.PROCESSADA
    assert novo.processar(REEMBOLSO).situacao is Situacao.REGISTRADA_SEM_ENVIO
    assert armazenamento.buscar_venda("T-1").status is StatusVenda.REEMBOLSADA
    assert transporte.postar.call_count == 2  # compra + upsell


def test_upsell_em_espera_sobrevive_a_troca_do_processador():
    armazenamento = ArmazenamentoEmMemoria()
    transporte = criar_transporte()
    antes = montar_processador(transporte, armazenamento=armazenamento).processar(UPSELL)
    assert antes.situacao is Situacao.AGUARDANDO_COMPRA_ORIGINAL

    compra = montar_processador(transporte, armazenamento=armazenamento).processar(COMPRA)

    assert [r.situacao for r in compra.liberados] == [Situacao.PROCESSADA]
    assert armazenamento.buscar_venda("T-2").clique.id_clique == "clique-123"


class ArmazenamentoQueRestaura(ArmazenamentoEmMemoria):
    """Imita um banco: guarda só os campos e recria a Venda a cada busca."""

    def __init__(self):
        super().__init__()
        self.linhas = {}

    def salvar_venda(self, venda):
        clique = venda.clique
        self.linhas[venda.id_venda] = {
            "id_venda": venda.id_venda, "valor": str(venda.valor), "moeda": venda.moeda,
            "produto": venda.produto, "status": venda.status.value,
            "email_hash": venda.email_hash, "telefone_hash": venda.telefone_hash,
            "telefone_hash_so_digitos": venda.telefone_hash_so_digitos,
            "id_venda_original": venda.id_venda_original,
            "clique": (clique.plataforma.value, clique.id_clique, clique.campanha)
            if clique else None,
        }

    def buscar_venda(self, id_venda):
        linha = self.linhas.get(str(id_venda))
        if linha is None:
            return None
        linha = dict(linha)
        clique = linha.pop("clique")
        if clique:
            clique = CliqueRastreado(Plataforma(clique[0]), clique[1], clique[2])
        return Venda.restaurar(clique=clique, **linha)

    def listar_vendas(self):
        return [self.buscar_venda(id_venda) for id_venda in self.linhas]

    def total_de_vendas(self):
        return len(self.linhas)


def test_fluxo_completo_com_vendas_recriadas_a_partir_dos_campos_guardados():
    armazenamento = ArmazenamentoQueRestaura()
    transporte = criar_transporte()
    processador = montar_processador(transporte, armazenamento=armazenamento)

    assert processador.processar(COMPRA).situacao is Situacao.PROCESSADA
    assert processador.processar(UPSELL).situacao is Situacao.PROCESSADA
    assert processador.processar(REEMBOLSO).situacao is Situacao.REGISTRADA_SEM_ENVIO

    assert armazenamento.linhas["T-1"]["status"] == "reembolsada"
    assert armazenamento.linhas["T-2"]["id_venda_original"] == "T-1"
    assert armazenamento.linhas["T-2"]["clique"][1] == "clique-123"  # herdou o clique
    assert "maria@exemplo.com" not in repr(armazenamento.linhas)
    assert transporte.postar.call_count == 2
