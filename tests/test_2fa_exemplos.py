"""Testes de exemplo do 2FA com relógio e enviador falsos.

**Validates: Requirements 13.1, 13.7, 13.10**
"""
from datetime import datetime, timedelta

import pytest

from agente_bancario.autenticacao_2fa import FalhaEnvio2FA, Servico2FA


class RelogioFalso:
    def __init__(self):
        self.agora = datetime(2024, 1, 1, 12, 0, 0)

    def __call__(self) -> datetime:
        return self.agora

    def avancar(self, **kw) -> None:
        self.agora += timedelta(**kw)


class EnviadorFalso:
    def __init__(self):
        self.enviados: list[tuple[str, str]] = []

    def enviar(self, conta: str, codigo: str) -> None:
        self.enviados.append((conta, codigo))


class EnviadorQuebrado:
    def enviar(self, conta: str, codigo: str) -> None:
        raise OSError("canal indisponível")


def _servico():
    relogio = RelogioFalso()
    enviador = EnviadorFalso()
    return Servico2FA(enviador, relogio=relogio), relogio, enviador


def test_codigo_expirado_apos_5_minutos_e_rejeitado():
    servico, relogio, enviador = _servico()
    did = servico.solicitar("123", "op")
    codigo = enviador.enviados[-1][1]
    relogio.avancar(minutes=5, seconds=1)
    assert servico.validar(did, codigo).autorizado is False


def test_falha_de_envio_levanta_erro_e_nao_cria_desafio():
    servico = Servico2FA(EnviadorQuebrado(), relogio=RelogioFalso())
    with pytest.raises(FalhaEnvio2FA):
        servico.solicitar("123", "op")
    assert servico._desafios == {}


def test_codigo_correto_na_segunda_tentativa_autoriza():
    servico, _, enviador = _servico()
    did = servico.solicitar("123", "op")
    codigo = enviador.enviados[-1][1]
    errado = "000000" if codigo != "000000" else "111111"

    r1 = servico.validar(did, errado)
    assert r1.autorizado is False
    assert r1.tentativas_restantes == 2

    r2 = servico.validar(did, codigo)
    assert r2.autorizado is True
