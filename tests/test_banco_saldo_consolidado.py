"""Teste de propriedade do saldo consolidado do extrato."""

from datetime import datetime, timedelta
from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.banco import BancoSimulado, SaldoInsuficiente

BASE = datetime(2024, 1, 1, 12, 0, 0)
CONTA = "00001-0"

operacoes = st.lists(
    st.tuples(
        st.booleans(),  # True = depósito, False = saque
        st.integers(min_value=1, max_value=10_000_000),  # centavos
        st.integers(min_value=0, max_value=60),  # dias desde BASE
    ),
    max_size=30,
)


# Feature: agente-bancario-6-amigos, Property 4: Saldo consolidado é a soma assinada
@settings(max_examples=100, deadline=None)
@given(
    ops=operacoes,
    saldo_inicial=st.integers(min_value=0, max_value=10_000_000),
    a=st.integers(min_value=-5, max_value=65),
    b=st.integers(min_value=-5, max_value=65),
)
def test_saldo_consolidado_e_soma_assinada(ops, saldo_inicial, a, b):
    """**Validates: Requirements 4.4**"""
    agora = [BASE]
    banco = BancoSimulado(relogio=lambda: agora[0], com_demo=False)
    banco.criar_conta(CONTA, Decimal(saldo_inicial) / 100)

    registrados = []  # (data, tipo, valor) dos lançamentos aceitos
    for deposito, centavos, dias in ops:
        agora[0] = BASE + timedelta(days=dias)
        valor = Decimal(centavos) / 100
        try:
            if deposito:
                banco.depositar(CONTA, valor)
            else:
                banco.sacar(CONTA, valor)
        except SaldoInsuficiente:
            continue
        registrados.append((agora[0], deposito, valor))

    ini_d, fim_d = sorted((a, b))
    inicio = (BASE + timedelta(days=ini_d)).date()
    fim = (BASE + timedelta(days=fim_d)).date()

    itens, consolidado = banco.extrato(CONTA, inicio, fim)

    creditos = sum((v for d, dep, v in registrados if dep and inicio <= d.date() <= fim), Decimal("0"))
    debitos = sum((v for d, dep, v in registrados if not dep and inicio <= d.date() <= fim), Decimal("0"))

    assert consolidado == creditos - debitos
    assert consolidado == sum(
        (l.valor if l.tipo == "CREDITO" else -l.valor for l in itens), Decimal("0")
    )
