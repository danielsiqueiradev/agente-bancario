from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.banco import BancoSimulado, SaldoInsuficiente

CONTA = "99999-9"

valores = st.integers(min_value=1, max_value=1_000_000).map(lambda c: Decimal(c) / 100)
operacoes = st.lists(st.tuples(st.sampled_from(["depositar", "sacar"]), valores), max_size=40)


# Feature: agente-bancario-6-amigos, Property 12: Saldo nunca fica negativo
# Validates: Requirements 8.4
@settings(max_examples=100)
@given(inicial=st.integers(min_value=0, max_value=1_000_000).map(lambda c: Decimal(c) / 100), ops=operacoes)
def test_saldo_nunca_fica_negativo(inicial, ops):
    banco = BancoSimulado(com_demo=False)
    banco.criar_conta(CONTA, inicial)
    for nome, valor in ops:
        antes = banco.saldo(CONTA)
        n_lanc = len(banco._contas[CONTA].lancamentos)
        try:
            getattr(banco, nome)(CONTA, valor)
        except SaldoInsuficiente:
            assert nome == "sacar" and valor > antes
            assert banco.saldo(CONTA) == antes
            assert len(banco._contas[CONTA].lancamentos) == n_lanc
        assert banco.saldo(CONTA) >= 0
