"""Teste de propriedade: a conta autenticada prevalece sobre qualquer argumento do LLM."""

from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.autenticacao_2fa import Autorizacao2FA
from agente_bancario.banco import BancoSimulado
from agente_bancario.ferramentas import GuardaDeFerramentas

AUTENTICADA = "AUTH-1"
OUTRA = "OUTRA-2"

FERRAMENTAS = [
    "consultar_saldo",
    "consultar_extrato",
    "realizar_deposito",
    "realizar_saque",
    "ferramenta_inexistente",
]
CHAVES_CONTA = ["conta", "conta_id", "account", "numero_conta", "conta_destino", "id_conta"]

ids_conta = st.one_of(
    st.just(OUTRA),
    st.just(AUTENTICADA),
    st.text(max_size=20),
    st.integers(),
)
valores = st.one_of(
    st.decimals(min_value=Decimal("0.01"), max_value=Decimal("5000"), places=2).map(str),
    st.text(max_size=10),
    st.none(),
)
argumentos = st.fixed_dictionaries(
    {},
    optional={
        "valor": valores,
        "periodo_dias": st.one_of(st.integers(-5, 400), st.text(max_size=5), st.none()),
        **{k: ids_conta for k in CHAVES_CONTA},
    },
)


# Feature: agente-bancario-6-amigos, Property 1: Conta autenticada prevalece
# Validates: Requirements 2.1, 2.2
@settings(max_examples=100, deadline=None)
@given(
    nome=st.sampled_from(FERRAMENTAS),
    args=argumentos,
    extra_conta=st.sampled_from(CHAVES_CONTA),
    extra_id=ids_conta,
)
def test_conta_autenticada_prevalece(nome, args, extra_conta, extra_id):
    banco = BancoSimulado(com_demo=False)
    banco.criar_conta(AUTENTICADA, Decimal("1000.00"))
    banco.criar_conta(OUTRA, Decimal("777.00"))
    guarda = GuardaDeFerramentas(banco, AUTENTICADA)

    args = {**args, extra_conta: extra_id}
    saldo_outra = banco.saldo(OUTRA)

    guarda.executar(nome, args)
    if guarda.pendente is not None:
        guarda.confirmar(Autorizacao2FA(autorizado=True, tentativas_restantes=3))

    assert banco.saldo(OUTRA) == saldo_outra
    assert len(banco._contas[OUTRA].lancamentos) == 0

    # Se houve efetivação, ela ocorreu somente na conta autenticada.
    if nome == "realizar_deposito" and len(banco._contas[AUTENTICADA].lancamentos) == 1:
        assert banco.saldo(AUTENTICADA) > Decimal("1000.00")
    if nome == "realizar_saque" and len(banco._contas[AUTENTICADA].lancamentos) == 1:
        assert banco.saldo(AUTENTICADA) < Decimal("1000.00")
