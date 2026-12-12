"""Property 5 (camada do parser): valores inválidos são rejeitados."""

from decimal import Decimal

import pytest
from hypothesis import given, settings, strategies as st

from agente_bancario.dinheiro import ValorInvalido, parse_valor

# Texto sem dígitos ASCII/Unicode nem separadores numéricos: nunca é um valor válido.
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


# Feature: agente-bancario-6-amigos, Property 5: Valores inválidos são rejeitados
# **Validates: Requirements 5.1, 5.2, 5.3**
@settings(max_examples=100)
@given(_texto_nao_numerico)
def test_texto_nao_numerico_e_rejeitado(texto):
    with pytest.raises(ValorInvalido):
        parse_valor(texto)


# Feature: agente-bancario-6-amigos, Property 5: Valores inválidos são rejeitados
# **Validates: Requirements 5.1, 5.2, 5.3**
@settings(max_examples=100)
@given(_nao_finitos)
def test_valor_nao_finito_e_rejeitado(valor):
    with pytest.raises(ValorInvalido):
        parse_valor(valor)


# Feature: agente-bancario-6-amigos, Property 5: Valores inválidos são rejeitados
# **Validates: Requirements 5.1, 5.2, 5.3**
@settings(max_examples=100)
@given(_zero_ou_negativo)
def test_zero_ou_negativo_e_rejeitado(valor):
    with pytest.raises(ValorInvalido):
        parse_valor(valor)
