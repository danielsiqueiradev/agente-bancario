"""Property 16: código 2FA de uso único e limitado a 3 tentativas."""
from datetime import datetime, timedelta

from hypothesis import given, settings, strategies as st

from agente_bancario.autenticacao_2fa import Servico2FA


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


def _errado(codigo: str, delta: int) -> str:
    return f"{(int(codigo) + delta) % 10**6:06d}"


# Cada tentativa: (usa_codigo_correto, deslocamento >=1 para errado)
tentativas = st.lists(
    st.tuples(st.booleans(), st.integers(min_value=1, max_value=999_999)),
    min_size=1,
    max_size=12,
)


# Feature: agente-bancario-6-amigos, Property 16: Código 2FA é de uso único e limitado a 3 tentativas
@settings(max_examples=200, deadline=None)
@given(seq=tentativas)
def test_2fa_uso_unico_e_tres_tentativas(seq):
    """**Validates: Requirements 13.4, 13.6, 13.8, 13.9**"""
    relogio = RelogioFalso()
    env = EnviadorFalso()
    svc = Servico2FA(env, relogio=relogio)
    did = svc.solicitar("123", object())
    correto = env.codigos[-1]

    aceitas = 0
    falhas = 0
    encerrado = False
    for certo, delta in seq:
        codigo = correto if certo else _errado(correto, delta)
        res = svc.validar(did, codigo)
        if encerrado:
            assert not res.autorizado
        elif certo:
            assert res.autorizado
            aceitas += 1
            encerrado = True
        else:
            assert not res.autorizado
            falhas += 1
            if falhas >= 3:
                encerrado = True
    assert aceitas <= 1
    # Após encerrar, mesmo o código correto é rejeitado.
    if encerrado:
        assert not svc.validar(did, correto).autorizado


@settings(max_examples=100, deadline=None)
@given(extra=st.integers(min_value=0, max_value=5))
def test_2fa_codigo_correto_apos_tres_falhas_rejeitado(extra):
    """**Validates: Requirements 13.6, 13.8**"""
    relogio = RelogioFalso()
    env = EnviadorFalso()
    svc = Servico2FA(env, relogio=relogio)
    did = svc.solicitar("123", object())
    correto = env.codigos[-1]
    for i in range(3):
        assert not svc.validar(did, _errado(correto, i + 1)).autorizado
    for _ in range(extra + 1):
        assert not svc.validar(did, correto).autorizado
    relogio.agora += timedelta(seconds=1)
    assert not svc.validar(did, correto).autorizado
