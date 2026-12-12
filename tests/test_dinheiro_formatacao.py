"""Teste de propriedade para formatação BRL."""

import re
from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.dinheiro import formatar_brl, parse_valor

_RE_FORMATO = re.compile(r"^R\$ \d{1,3}(\.\d{3})*,\d{2}$")

# Valores não negativos com duas casas, de 0,00 até 999.999.999,99.
valores_nao_negativos = st.integers(min_value=0, max_value=99_999_999_999).map(
    lambda c: Decimal(c).scaleb(-2)
)


# Feature: agente-bancario-6-amigos, Property 2: Formatação BRL é fiel ao valor
# **Validates: Requirements 3.2**
@settings(max_examples=200)
@given(valor=valores_nao_negativos)
def test_formatacao_brl_fiel_ao_valor(valor: Decimal):
    texto = formatar_brl(valor)
    assert _RE_FORMATO.match(texto), texto

    if valor > 0:
        # parse_valor rejeita zero, então o round-trip vale apenas para > 0.
        assert parse_valor(texto) == valor
