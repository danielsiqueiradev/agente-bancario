"""Property 13: uma confirmação autoriza uma única execução."""
from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.autenticacao_2fa import Autorizacao2FA
from agente_bancario.banco import BancoSimulado, CONTA_DEMO
from agente_bancario.ferramentas import GuardaDeFerramentas

_AUTORIZADA = Autorizacao2FA(autorizado=True, tentativas_restantes=3)

# Valores pequenos o bastante para que saques caibam no saldo da conta demo
# (saldo inicial é lido em cada teste; saques acima dele são descartados).
_valor = st.decimals(min_value="0.01", max_value="500", places=2)
_escrita = st.tuples(st.sampled_from(["realizar_deposito", "realizar_saque"]), _valor)


def _qtd_lancamentos(banco: BancoSimulado) -> int:
    return len(banco._contas[CONTA_DEMO].lancamentos)


def _delta(nome: str, valor: Decimal) -> Decimal:
    return valor if nome == "realizar_deposito" else -valor


@settings(max_examples=100, deadline=None)
@given(escrita=_escrita, repeticoes=st.integers(min_value=1, max_value=10))
def test_repetir_confirmar_efetiva_no_maximo_uma_vez(escrita, repeticoes):
    # Feature: agente-bancario-6-amigos, Property 13: Uma confirmação autoriza uma única execução
    # Validates: Requirements 9.1, 9.2, 9.3
    nome, valor = escrita
    banco = BancoSimulado()
    guarda = GuardaDeFerramentas(banco, CONTA_DEMO)
    saldo_ini = banco.saldo(CONTA_DEMO)
    lanc_ini = _qtd_lancamentos(banco)

    r = guarda.executar(nome, {"valor": str(valor)})
    if r.get("status") != "aguardando_confirmacao":
        # Saque acima do saldo: nada a confirmar nem efetivar.
        assert guarda.pendente is None
        assert guarda.confirmar(_AUTORIZADA).get("status") != "efetivada"
        assert _qtd_lancamentos(banco) == lanc_ini
        return

    resultados = [guarda.confirmar(_AUTORIZADA) for _ in range(repeticoes)]

    efetivadas = [x for x in resultados if x.get("status") == "efetivada"]
    assert len(efetivadas) == 1
    assert resultados[0].get("status") == "efetivada"
    assert all(x.get("erro") == "sem_pendencia" for x in resultados[1:])
    assert guarda.pendente is None
    assert _qtd_lancamentos(banco) == lanc_ini + 1
    assert banco.saldo(CONTA_DEMO) == saldo_ini + _delta(nome, valor)


@settings(max_examples=100, deadline=None)
@given(
    escritas=st.lists(_escrita, min_size=2, max_size=6),
    repeticoes=st.integers(min_value=1, max_value=5),
)
def test_multiplas_escritas_no_mesmo_turno_efetivam_no_maximo_uma(escritas, repeticoes):
    # Feature: agente-bancario-6-amigos, Property 13: Uma confirmação autoriza uma única execução
    # Validates: Requirements 9.1, 9.2, 9.3
    banco = BancoSimulado()
    guarda = GuardaDeFerramentas(banco, CONTA_DEMO)
    saldo_ini = banco.saldo(CONTA_DEMO)
    lanc_ini = _qtd_lancamentos(banco)

    primeira = None
    for nome, valor in escritas:
        r = guarda.executar(nome, {"valor": str(valor)})
        if r.get("status") == "aguardando_confirmacao" and primeira is None:
            primeira = (nome, valor)
        elif primeira is not None:
            # Após a primeira escrita aceita, as demais do turno são ignoradas.
            assert r.get("status") == "ignorada_limite_por_turno"

    # Nenhuma escrita altera o banco antes da confirmação.
    assert _qtd_lancamentos(banco) == lanc_ini
    assert banco.saldo(CONTA_DEMO) == saldo_ini

    resultados = [guarda.confirmar(_AUTORIZADA) for _ in range(repeticoes)]
    efetivadas = [x for x in resultados if x.get("status") == "efetivada"]

    if primeira is None:
        assert efetivadas == []
        assert _qtd_lancamentos(banco) == lanc_ini
        return

    assert len(efetivadas) == 1
    assert _qtd_lancamentos(banco) == lanc_ini + 1
    assert banco.saldo(CONTA_DEMO) == saldo_ini + _delta(*primeira)
