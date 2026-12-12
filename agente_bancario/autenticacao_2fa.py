"""Serviço de 2FA: código de uso único enviado por canal externo ao LLM."""
from __future__ import annotations

import getpass
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, Protocol


class FalhaEnvio2FA(Exception):
    """O código 2FA não pôde ser enviado."""


class Enviador2FA(Protocol):
    def enviar(self, conta: str, codigo: str) -> None: ...


class EnviadorConsole:
    """Implementação simulada: imprime o código no console do operador."""

    def enviar(self, conta: str, codigo: str) -> None:
        print(f"[2FA simulado] Código para a conta {conta}: {codigo}")


class CanalSeguro(Protocol):
    """Canal fora do chat para o usuário digitar o código 2FA."""

    def ler_codigo(self) -> str: ...


class CanalSeguroTerminal:
    """Lê o código no terminal sem eco. O valor não é impresso nem registrado."""

    def __init__(self, prompt: str = "Código 2FA: "):
        self._prompt = prompt

    def ler_codigo(self) -> str:
        return getpass.getpass(self._prompt).strip()


@dataclass(frozen=True)
class Autorizacao2FA:
    autorizado: bool
    tentativas_restantes: int


@dataclass
class _Desafio:
    conta: str
    operacao: object
    hash_codigo: bytes
    expira_em: datetime
    tentativas_restantes: int
    encerrado: bool = False


class Servico2FA:
    def __init__(
        self,
        enviador: Enviador2FA,
        relogio: Callable[[], datetime] = datetime.now,
        ttl: int = 300,
        max_tentativas: int = 3,
    ):
        self._enviador = enviador
        self._relogio = relogio
        self._ttl = ttl
        self._max_tentativas = max_tentativas
        self._chave = secrets.token_bytes(32)
        self._desafios: dict[str, _Desafio] = {}

    def _hash(self, desafio_id: str, codigo: str) -> bytes:
        return hmac.new(
            self._chave, f"{desafio_id}:{codigo}".encode("utf-8"), hashlib.sha256
        ).digest()

    def solicitar(self, conta: str, operacao: object) -> str:
        """Gera o código, guarda só o hash, envia e devolve o id do desafio.

        O desafio fica vinculado à operação pendente informada.
        """
        desafio_id = secrets.token_urlsafe(16)
        codigo = f"{secrets.randbelow(10**6):06d}"
        try:
            self._enviador.enviar(conta, codigo)
        except Exception as exc:
            raise FalhaEnvio2FA("falha ao enviar o código 2FA") from None
        self._desafios[desafio_id] = _Desafio(
            conta=conta,
            operacao=operacao,
            hash_codigo=self._hash(desafio_id, codigo),
            expira_em=self._relogio() + timedelta(seconds=self._ttl),
            tentativas_restantes=self._max_tentativas,
        )
        return desafio_id

    def validar(self, desafio_id: str, codigo: str) -> Autorizacao2FA:
        d = self._desafios.get(desafio_id)
        if d is None or d.encerrado:
            return Autorizacao2FA(False, 0)
        if self._relogio() >= d.expira_em:
            d.encerrado = True
            d.tentativas_restantes = 0
            return Autorizacao2FA(False, 0)
        if d.tentativas_restantes <= 0:
            d.encerrado = True
            return Autorizacao2FA(False, 0)

        informado = self._hash(desafio_id, str(codigo))
        if hmac.compare_digest(informado, d.hash_codigo):
            d.encerrado = True  # uso único
            return Autorizacao2FA(True, d.tentativas_restantes)

        d.tentativas_restantes -= 1
        if d.tentativas_restantes <= 0:
            d.encerrado = True
        return Autorizacao2FA(False, d.tentativas_restantes)
