from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.banco import BancoSimulado, SaldoInsuficiente

CENTAVOS = st.integers(min_value=1, max_value=10_000_000)
OPERACOES = st.lists(st.tuples(st.sampled_from(["D", "S"]), CENTAVOS), max_size=40)


def _dec(centavos: int) -> Decimal:
    return Decimal(centavos) / 100


# Feature: agente-bancario-6-amigos, Property 6: Aritmética exata em centavos
# **Validates: Requirements 5.4, 7.1, 8.5**
@settings(max_examples=100, deadline=None)
@given(inicial=st.integers(min_value=0, max_value=10_000_000), operacoes=OPERACOES)
def test_saldo_final_exato_em_centavos(inicial, operacoes):
    banco = BancoSimulado(com_demo=False)
    banco.criar_conta("c1", _dec(inicial))

    esperado = inicial  # em centavos inteiros
    for tipo, centavos in operacoes:
        if tipo == "D":
            comp = banco.depositar("c1", _dec(centavos))
            esperado += centavos
        else:
            try:
                comp = banco.sacar("c1", _dec(centavos))
            except SaldoInsuficiente:
                assert centavos > esperado  # só rejeita se de fato excede o saldo
                continue
            esperado -= centavos
        assert comp.novo_saldo == _dec(esperado)

    assert banco.saldo("c1") == _dec(esperado)
