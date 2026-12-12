"""Property 9: respostas ambíguas mantêm a pendência.

Validates: Requirements 6.4
"""
from datetime import datetime
from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.banco import CONTA_DEMO, BancoSimulado
from agente_bancario.confirmacao import classificar
from agente_bancario.ferramentas import GuardaDeFerramentas
from agente_bancario.orquestrador import Orquestrador

AGORA = datetime(2024, 6, 30, 12, 0, 0)


class _LLMFalso:
    """Falha se for chamado: respostas ambíguas não devem chegar ao LLM."""

    def __init__(self):
        self.chamadas = 0
        self.chat = self
        self.completions = self

    def create(self, **kwargs):
        self.chamadas += 1
        raise AssertionError("LLM não deveria ser chamado")


class _2FAFalso:
    def __init__(self):
        self.chamadas = 0

    def solicitar(self, conta, pendente):
        self.chamadas += 1
        raise AssertionError("2FA não deveria ser solicitado")

    def validar(self, desafio, codigo):
        self.chamadas += 1
        raise AssertionError("2FA não deveria ser validado")


class _CanalFalso:
    def __init__(self):
        self.chamadas = 0

    def ler_codigo(self):
        self.chamadas += 1
        raise AssertionError("Canal seguro não deveria ser lido")


textos_ambiguos = st.one_of(
    st.text(max_size=60),
    st.from_regex(r"\s*\d{6}\s*", fullmatch=True),
    st.sampled_from(["talvez", "sim não", "sim, mas", "", "   ", "quanto tenho?", "simm"]),
).filter(lambda t: classificar(t) == "ambigua")


# Feature: agente-bancario-6-amigos, Property 9: Respostas ambíguas mantêm a pendência
@settings(max_examples=200, deadline=None)
@given(
    texto=textos_ambiguos,
    tipo=st.sampled_from(["realizar_deposito", "realizar_saque"]),
    valor=st.decimals(
        min_value=Decimal("0.01"), max_value=Decimal("100.00"), places=2
    ),
)
def test_ambigua_mantem_pendencia_e_saldo(texto, tipo, valor):
    banco = BancoSimulado(relogio=lambda: AGORA)
    guarda = GuardaDeFerramentas(banco, CONTA_DEMO)
    llm, f2fa, canal = _LLMFalso(), _2FAFalso(), _CanalFalso()
    orq = Orquestrador(llm, guarda, "modelo", f2fa, canal, CONTA_DEMO)

    saldo = banco.saldo(CONTA_DEMO)
    r = guarda.executar(tipo, {"valor": str(valor)})
    assert r["status"] == "aguardando_confirmacao"
    pendente = guarda.pendente
    assert pendente is not None
    tipo_antes, valor_antes = pendente.tipo, pendente.valor

    orq.turno(texto)

    assert guarda.pendente is not None
    assert guarda.pendente.tipo == tipo_antes
    assert guarda.pendente.valor == valor_antes
    assert banco.saldo(CONTA_DEMO) == saldo
    assert llm.chamadas == 0
    assert f2fa.chamadas == 0
    assert canal.chamadas == 0
