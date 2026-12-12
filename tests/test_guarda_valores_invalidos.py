"""Property 5 (camada das ferramentas de escrita): valores inválidos são rejeitados."""

from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.banco import BancoSimulado
from agente_bancario.ferramentas import GuardaDeFerramentas

CONTA = "99999-9"
SALDO_INICIAL = Decimal("1000.00")

_texto_nao_numerico = st.text(
    alphabet=st.characters(
        blacklist_categories=("Nd", "Nl", "No", "Cs"),
        blacklist_characters=".,-+",
    ),
    max_size=30,
)

_nao_finitos = st.sampled_from(
    [
        "NaN", "nan", "Infinity", "-Infinity", "inf", "-inf",
        float("nan"), float("inf"), float("-inf"),
        Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity"),
    ]
)

_zero_ou_negativo = st.one_of(
    st.integers(max_value=0).map(str),
    st.integers(min_value=-10**9, max_value=0).map(lambda c: f"{c / 100:.2f}"),
    st.decimals(max_value=0, allow_nan=False, allow_infinity=False, places=2),
    st.integers(max_value=0),
)

_invalidos = st.one_of(_texto_nao_numerico, _nao_finitos, _zero_ou_negativo)


# Feature: agente-bancario-6-amigos, Property 5: Valores inválidos são rejeitados
# **Validates: Requirements 5.1, 5.2, 5.3**
@settings(max_examples=100)
@given(
    ferramenta=st.sampled_from(["realizar_deposito", "realizar_saque"]),
    valor=_invalidos,
)
def test_guarda_rejeita_valores_invalidos(ferramenta, valor):
    banco = BancoSimulado(com_demo=False)
    banco.criar_conta(CONTA, SALDO_INICIAL)
    guarda = GuardaDeFerramentas(banco, CONTA)
    n_lanc = len(banco._contas[CONTA].lancamentos)

    resultado = guarda.executar(ferramenta, {"valor": valor})

    assert "erro" in resultado
    assert guarda.pendente is None
    assert banco.saldo(CONTA) == SALDO_INICIAL
    assert len(banco._contas[CONTA].lancamentos) == n_lanc
