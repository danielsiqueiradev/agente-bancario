"""Teste de propriedade do filtro de período do extrato."""

from datetime import datetime, time, timedelta
from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.banco import BancoSimulado

CONTA = "99999-9"
BASE = datetime(2024, 1, 1)

datas = st.datetimes(min_value=BASE, max_value=BASE + timedelta(days=60))
valores = st.integers(min_value=1, max_value=10_000_000).map(lambda c: Decimal(c) / 100)


# Feature: agente-bancario-6-amigos, Property 3: Extrato respeita o período
# **Validates: Requirements 4.1**
@settings(max_examples=100)
@given(
    lancs=st.lists(st.tuples(datas, valores), max_size=30),
    a=datas,
    b=datas,
    usar_datas=st.booleans(),
)
def test_extrato_retorna_exatamente_lancamentos_no_periodo(lancs, a, b, usar_datas):
    relogio_atual = [BASE]
    banco = BancoSimulado(relogio=lambda: relogio_atual[0], com_demo=False)
    banco.criar_conta(CONTA)

    comprovantes = []
    for data, valor in lancs:
        relogio_atual[0] = data
        comprovantes.append(banco.depositar(CONTA, valor))

    inicio, fim = min(a, b), max(a, b)
    if usar_datas:
        # datas (sem hora) cobrem o dia inteiro: 00:00:00 até 23:59:59.999999
        ini_cmp = datetime.combine(inicio.date(), time.min)
        fim_cmp = datetime.combine(fim.date(), time.max)
        itens, _ = banco.extrato(CONTA, inicio.date(), fim.date())
    else:
        ini_cmp, fim_cmp = inicio, fim
        itens, _ = banco.extrato(CONTA, inicio, fim)

    esperados = {c.protocolo for c in comprovantes if ini_cmp <= c.data <= fim_cmp}
    obtidos = [l.protocolo for l in itens]

    assert len(obtidos) == len(set(obtidos))
    assert set(obtidos) == esperados
    assert all(ini_cmp <= l.data <= fim_cmp for l in itens)
