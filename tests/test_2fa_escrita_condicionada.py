"""Property 15: escrita só altera o saldo com Autorizacao2FA verdadeira."""
from datetime import datetime, timedelta
from decimal import Decimal

from hypothesis import given, settings, strategies as st

from agente_bancario.autenticacao_2fa import Servico2FA
from agente_bancario.banco import BancoSimulado
from agente_bancario.ferramentas import GuardaDeFerramentas

CONTA = "99999-9"


class RelogioFalso:
    def __init__(self):
        self.agora = datetime(2024, 1, 1, 12, 0, 0)

    def __call__(self):
        return self.agora


class EnviadorFalso:
    def __init__(self):
        self.codigos = []

    def enviar(self, conta, codigo):
        self.codigos.append(codigo)


centavos = st.integers(min_value=1, max_value=10_000_000).map(
    lambda c: Decimal(c) / Decimal(100)
)
cenarios = st.sampled_from(["correto", "incorreto", "expirado", "ja_usado"])


# Feature: agente-bancario-6-amigos, Property 15: Escrita exige 2FA autorizado
@settings(max_examples=200, deadline=None)
@given(
    tipo=st.sampled_from(["DEPOSITO", "SAQUE"]),
    valor=centavos,
    folga=st.integers(min_value=0, max_value=1_000_000).map(
        lambda c: Decimal(c) / Decimal(100)
    ),
    cenario=cenarios,
    delta=st.integers(min_value=1, max_value=999_999),
)
def test_escrita_so_altera_saldo_com_2fa_autorizado(tipo, valor, folga, cenario, delta):
    """**Validates: Requirements 13.4, 13.5, 13.7, 13.9**"""
    relogio = RelogioFalso()
    env = EnviadorFalso()
    banco = BancoSimulado(relogio=relogio, com_demo=False)
    saldo_inicial = valor + folga if tipo == "SAQUE" else folga
    banco.criar_conta(CONTA, saldo_inicial)
    guarda = GuardaDeFerramentas(banco, CONTA)
    svc = Servico2FA(env, relogio=relogio)

    nome = "realizar_deposito" if tipo == "DEPOSITO" else "realizar_saque"
    r = guarda.executar(nome, {"valor": str(valor)})
    assert r["status"] == "aguardando_confirmacao"
    pendente = guarda.pendente
    assert pendente is not None
    assert banco.saldo(CONTA) == saldo_inicial

    did = svc.solicitar(CONTA, pendente)
    correto = env.codigos[-1]

    if cenario == "correto":
        codigo = correto
    elif cenario == "incorreto":
        codigo = f"{(int(correto) + delta) % 10**6:06d}"
    elif cenario == "expirado":
        relogio.agora += timedelta(seconds=300)
        codigo = correto
    else:  # ja_usado: consome o código antes da confirmação sob teste
        assert svc.validar(did, correto).autorizado
        codigo = correto

    autorizacao = svc.validar(did, codigo)
    resultado = guarda.confirmar(autorizacao)

    if autorizacao.autorizado:
        assert cenario == "correto"
        assert resultado["status"] == "efetivada"
        esperado = saldo_inicial + valor if tipo == "DEPOSITO" else saldo_inicial - valor
        assert banco.saldo(CONTA) == esperado
        assert guarda.pendente is None
    else:
        assert cenario != "correto"
        assert resultado["erro"] == "nao_autorizado"
        assert banco.saldo(CONTA) == saldo_inicial
        assert len(banco._contas[CONTA].lancamentos) == 0
