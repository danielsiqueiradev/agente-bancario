from hypothesis import given, settings, strategies as st

from agente_bancario.mascaramento import mascarar, mascarar_estrutura


def test_mascara_conta_e_cpf():
    assert mascarar("conta 12345-6") == "conta **** 3456"
    assert mascarar("CPF 123.456.789-09") == "CPF **** 8909"


def test_nao_mascara_valores_nem_protocolo():
    assert mascarar("Saldo R$ 10.000,00") == "Saldo R$ 10.000,00"
    assert mascarar("valor 1500.50") == "valor 1500.50"
    assert mascarar("protocolo a1b2c3d4") == "protocolo a1b2c3d4"
    assert mascarar("data 2024-01-15") == "data 2024-01-15"


def test_estrutura_so_campos_sensiveis():
    obj = {
        "conta": "12345-6",
        "saldo": "10000.00",
        "protocolo": "98765432",
        "itens": [{"cpf": "12345678909", "valor": "1500.50"}],
    }
    assert mascarar_estrutura(obj) == {
        "conta": "**** 3456",
        "saldo": "10000.00",
        "protocolo": "98765432",
        "itens": [{"cpf": "**** 8909", "valor": "1500.50"}],
    }


# Feature: agente-bancario-6-amigos, Property 14: Mascaramento esconde dígitos
@settings(max_examples=100)
@given(
    st.text(alphabet="0123456789", min_size=5, max_size=20),
    st.text(alphabet="abcdefghij ", max_size=10),
    st.text(alphabet="abcdefghij ", max_size=10),
)
def test_property_mascaramento_esconde_digitos(digitos, prefixo, sufixo):
    """**Validates: Requirements 11.5**"""
    saida = mascarar(f"{prefixo}#{digitos}#{sufixo}")
    assert saida == f"{prefixo}#**** {digitos[-4:]}#{sufixo}"
    # Nenhum dígito além dos 4 últimos permanece visível.
    assert [c for c in saida if c.isdigit()] == list(digitos[-4:])
