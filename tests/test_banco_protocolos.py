from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.banco import BancoSimulado, SaldoInsuficiente

CONTA = "99999-9"

operacoes = st.lists(
    st.tuples(
        st.sampled_from(["DEPOSITO", "SAQUE"]),
        st.integers(min_value=1, max_value=1_000_000).map(lambda c: Decimal(c) / 100),
    ),
    max_size=40,
)


# Feature: agente-bancario-6-amigos, Property 10: Protocolos são únicos e cada movimentação gera um lançamento
# **Validates: Requirements 7.2, 8.6**
@settings(max_examples=100, deadline=None)
@given(ops=operacoes)
def test_protocolos_unicos_e_um_lancamento_por_movimentacao(ops):
    banco = BancoSimulado(com_demo=False)
    banco.criar_conta(CONTA, Decimal("100.00"))
    protocolos = []
    efetivadas = 0

    for tipo, valor in ops:
        antes = len(banco._contas[CONTA].lancamentos)
        try:
            comp = banco.depositar(CONTA, valor) if tipo == "DEPOSITO" else banco.sacar(CONTA, valor)
        except SaldoInsuficiente:
            assert len(banco._contas[CONTA].lancamentos) == antes
            continue
        efetivadas += 1
        lancs = banco._contas[CONTA].lancamentos
        assert len(lancs) == antes + 1
        ultimo = lancs[-1]
        assert ultimo.tipo == ("CREDITO" if tipo == "DEPOSITO" else "DEBITO")
        assert ultimo.valor == valor
        assert ultimo.protocolo == comp.protocolo
        protocolos.append(comp.protocolo)

    assert len(protocolos) == efetivadas
    assert len(set(protocolos)) == len(protocolos)
    assert len({l.protocolo for l in banco._contas[CONTA].lancamentos}) == efetivadas
