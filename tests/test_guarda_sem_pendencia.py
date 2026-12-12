"""Property 8: escrita sem pendência é bloqueada."""
from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.autenticacao_2fa import Autorizacao2FA
from agente_bancario.banco import BancoSimulado, CONTA_DEMO
from agente_bancario.ferramentas import GuardaDeFerramentas


def _estado(banco: BancoSimulado):
    c = banco._contas[CONTA_DEMO]
    return (banco.saldo(CONTA_DEMO), list(c.lancamentos))


# Passos que levam a estados SEM pendência (ou que a criam, para depois consumi-la).
_passo = st.one_of(
    st.tuples(st.just("deposito"), st.decimals(min_value="0.01", max_value="5000", places=2)),
    st.tuples(st.just("saque"), st.decimals(min_value="0.01", max_value="10000", places=2)),
    st.tuples(st.just("invalido"), st.sampled_from(["abc", "-5", "0", "", None, "1.234", "NaN"])),
    st.tuples(st.just("cancelar"), st.none()),
    st.tuples(st.just("confirmar"), st.booleans()),
    st.tuples(st.just("leitura"), st.none()),
    st.tuples(st.just("novo_turno"), st.none()),
)

_autorizacoes = st.builds(
    Autorizacao2FA, autorizado=st.booleans(), tentativas_restantes=st.integers(0, 3)
)


@settings(max_examples=100, deadline=None)
@given(passos=st.lists(_passo, max_size=15), tentativas=st.lists(_autorizacoes, min_size=1, max_size=5))
def test_escrita_sem_pendencia_nao_altera_banco(passos, tentativas):
    # Feature: agente-bancario-6-amigos, Property 8: Escrita sem pendência é bloqueada
    # Validates: Requirements 6.5
    banco = BancoSimulado()
    guarda = GuardaDeFerramentas(banco, CONTA_DEMO)

    def verificar_sem_pendencia():
        assert guarda.pendente is None
        antes = _estado(banco)
        for aut in tentativas:
            r = guarda.confirmar(aut)
            assert r.get("erro") == "sem_pendencia"
            assert _estado(banco) == antes
            assert guarda.pendente is None
        # Autorização positiva explícita, sem pendência.
        r = guarda.confirmar(Autorizacao2FA(autorizado=True, tentativas_restantes=3))
        assert r.get("status") != "efetivada"
        assert _estado(banco) == antes

    verificar_sem_pendencia()
    for tipo, arg in passos:
        if tipo == "deposito":
            guarda.executar("realizar_deposito", {"valor": str(arg)})
        elif tipo == "saque":
            guarda.executar("realizar_saque", {"valor": str(arg)})
        elif tipo == "invalido":
            guarda.executar("realizar_deposito", {"valor": arg})
        elif tipo == "cancelar":
            guarda.cancelar()
        elif tipo == "confirmar":
            guarda.confirmar(Autorizacao2FA(autorizado=arg, tentativas_restantes=3))
        elif tipo == "leitura":
            guarda.executar("consultar_saldo", {})
        elif tipo == "novo_turno":
            guarda.novo_turno()
        if guarda.pendente is None:
            verificar_sem_pendencia()
