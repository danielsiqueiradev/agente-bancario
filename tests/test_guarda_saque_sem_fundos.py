"""Teste de propriedade: saque sem fundos não cria pendência nem altera saldo."""

from datetime import date
from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.banco import BancoSimulado
from agente_bancario.ferramentas import GuardaDeFerramentas

CONTA = "99999-9"

centavos_saldo = st.integers(min_value=0, max_value=10**9)
excedente = st.integers(min_value=1, max_value=10**9)


# Feature: agente-bancario-6-amigos, Property 11: Saque sem fundos não cria pendência nem altera saldo
# **Validates: Requirements 8.2**
@settings(max_examples=100)
@given(saldo_c=centavos_saldo, extra_c=excedente)
def test_saque_sem_fundos_nao_cria_pendencia_nem_altera_saldo(saldo_c, extra_c):
    saldo = Decimal(saldo_c) / 100
    valor = Decimal(saldo_c + extra_c) / 100
    banco = BancoSimulado(com_demo=False)
    banco.criar_conta(CONTA, saldo)
    guarda = GuardaDeFerramentas(banco, CONTA)

    saldo_antes = banco.saldo(CONTA)
    resultado = guarda.executar("realizar_saque", {"valor": str(valor)})

    assert resultado["status"] == "saldo_insuficiente"
    assert guarda.pendente is None
    assert banco.saldo(CONTA) == saldo_antes
    assert banco.extrato(CONTA, date(2000, 1, 1), date(2999, 12, 31))[0] == []
