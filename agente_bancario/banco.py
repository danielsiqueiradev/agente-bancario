"""Banco simulado em memória (sem persistência)."""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Callable, Literal

from agente_bancario.dinheiro import ValorInvalido, parse_valor

CONTA_DEMO = "12345-6"


class SaldoInsuficiente(Exception):
    """Saque acima do saldo disponível."""


class ContaInexistente(KeyError):
    """Conta não cadastrada no banco simulado."""


class PeriodoInvalido(ValueError):
    """Intervalo de extrato inválido (início posterior ao fim)."""


@dataclass(frozen=True)
class Lancamento:
    data: datetime
    descricao: str
    tipo: Literal["CREDITO", "DEBITO"]
    valor: Decimal
    protocolo: str


@dataclass(frozen=True)
class Comprovante:
    tipo: Literal["DEPOSITO", "SAQUE"]
    valor: Decimal
    protocolo: str
    novo_saldo: Decimal
    data: datetime


@dataclass
class _Conta:
    saldo_inicial: Decimal
    lancamentos: list


def _protocolo() -> str:
    return uuid.uuid4().hex[:12].upper()


def _inicio_dia(d) -> datetime:
    if isinstance(d, datetime):
        return d
    if isinstance(d, date):
        return datetime.combine(d, time.min)
    raise PeriodoInvalido("data inválida")


def _fim_dia(d) -> datetime:
    if isinstance(d, datetime):
        return d
    if isinstance(d, date):
        return datetime.combine(d, time.max)
    raise PeriodoInvalido("data inválida")


class BancoSimulado:
    def __init__(self, relogio: Callable[[], datetime] = datetime.now, com_demo: bool = True):
        self._relogio = relogio
        self._contas: dict[str, _Conta] = {}
        if com_demo:
            self._criar_conta_demo()

    # -- setup -----------------------------------------------------------
    def _criar_conta_demo(self) -> None:
        agora = self._relogio()
        iniciais = [
            (45, "Depósito inicial", "CREDITO", "2000.00"),
            (30, "Pagamento de aluguel", "DEBITO", "800.00"),
            (20, "Salário", "CREDITO", "3500.00"),
            (12, "Compra supermercado", "DEBITO", "420.50"),
            (5, "Conta de energia", "DEBITO", "180.30"),
        ]
        lancs = [
            Lancamento(agora - timedelta(days=dias), desc, tipo, Decimal(v), _protocolo())
            for dias, desc, tipo, v in iniciais
        ]
        self._contas[CONTA_DEMO] = _Conta(Decimal("0.00"), lancs)

    def criar_conta(self, conta: str, saldo_inicial: Decimal = Decimal("0.00")) -> None:
        if saldo_inicial < 0:
            raise ValorInvalido("saldo inicial negativo")
        self._contas[conta] = _Conta(Decimal(saldo_inicial), [])

    def _conta(self, conta: str) -> _Conta:
        try:
            return self._contas[conta]
        except KeyError:
            raise ContaInexistente(conta) from None

    @staticmethod
    def _saldo_de(c: _Conta) -> Decimal:
        total = c.saldo_inicial
        for l in c.lancamentos:
            total += l.valor if l.tipo == "CREDITO" else -l.valor
        return total

    # -- consultas -------------------------------------------------------
    def saldo(self, conta: str) -> Decimal:
        return self._saldo_de(self._conta(conta))

    def extrato(self, conta: str, inicio, fim) -> tuple[list[Lancamento], Decimal]:
        c = self._conta(conta)
        ini, fi = _inicio_dia(inicio), _fim_dia(fim)
        if ini > fi:
            raise PeriodoInvalido("início posterior ao fim")
        itens = [l for l in c.lancamentos if ini <= l.data <= fi]
        consolidado = sum(
            (l.valor if l.tipo == "CREDITO" else -l.valor for l in itens), Decimal("0.00")
        )
        return itens, consolidado

    # -- escrita ---------------------------------------------------------
    @staticmethod
    def _validar(valor) -> Decimal:
        if not isinstance(valor, Decimal):
            raise ValorInvalido("valor deve ser Decimal")
        return parse_valor(valor)  # rejeita <= 0, não finito, >2 casas

    def _movimentar(self, conta: str, valor, tipo: str) -> Comprovante:
        c = self._conta(conta)
        v = self._validar(valor)
        saldo = self._saldo_de(c)
        if tipo == "SAQUE" and v > saldo:
            raise SaldoInsuficiente("saldo insuficiente")
        agora = self._relogio()
        protocolo = _protocolo()
        existentes = {l.protocolo for conta_ in self._contas.values() for l in conta_.lancamentos}
        while protocolo in existentes:
            protocolo = _protocolo()
        lanc_tipo = "CREDITO" if tipo == "DEPOSITO" else "DEBITO"
        descricao = "Depósito" if tipo == "DEPOSITO" else "Saque"
        c.lancamentos.append(Lancamento(agora, descricao, lanc_tipo, v, protocolo))
        novo = saldo + v if tipo == "DEPOSITO" else saldo - v
        return Comprovante(tipo, v, protocolo, novo, agora)

    def depositar(self, conta: str, valor: Decimal) -> Comprovante:
        return self._movimentar(conta, valor, "DEPOSITO")

    def sacar(self, conta: str, valor: Decimal) -> Comprovante:
        return self._movimentar(conta, valor, "SAQUE")
