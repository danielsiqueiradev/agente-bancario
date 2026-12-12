# Feature: agente-bancario-6-amigos, Property 7: Solicitação de escrita não altera o saldo
"""**Validates: Requirements 6.1**"""

from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.banco import BancoSimulado
from agente_bancario.ferramentas import GuardaDeFerramentas

CONTA = "99999-9"
SALDO = Decimal("1000000.00")

valores = st.decimals(
    min_value=Decimal("0.01"), max_value=SALDO, places=2, allow_nan=False, allow_infinity=False
)


@settings(max_examples=100, deadline=None)
@given(valor=valores, nome=st.sampled_from(["realizar_deposito", "realizar_saque"]))
def test_solicitacao_de_escrita_nao_altera_saldo_nem_extrato(valor, nome):
    banco = BancoSimulado(com_demo=False)
    banco.criar_conta(CONTA, SALDO)
    guarda = GuardaDeFerramentas(banco, CONTA)

    saldo_antes = banco.saldo(CONTA)
    extrato_antes = list(banco._contas[CONTA].lancamentos)

    resultado = guarda.executar(nome, {"valor": str(valor)})

    assert resultado["status"] == "aguardando_confirmacao"
    assert guarda.pendente is not None
    assert guarda.pendente.valor == valor
    assert guarda.pendente.tipo == ("DEPOSITO" if nome == "realizar_deposito" else "SAQUE")
    assert banco.saldo(CONTA) == saldo_antes
    assert banco._contas[CONTA].lancamentos == extrato_antes
