"""Utilitários de dinheiro: Decimal com duas casas, nunca float."""

import re
from decimal import Decimal, InvalidOperation

CENTAVOS = Decimal("0.01")

_RE_BR = re.compile(r"^\d{1,3}(\.\d{3})*(,\d+)?$")  # 1.500,50 (milhar com ponto)
_RE_SIMPLES = re.compile(r"^\d+(\.\d+)?$")  # 1500 | 1500.50
_RE_VIRGULA = re.compile(r"^\d+(,\d+)?$")  # 1500,50


class ValorInvalido(ValueError):
    """Valor não numérico, não finito, zero, negativo ou com mais de 2 casas."""


def parse_valor(texto_ou_numero) -> Decimal:
    """Converte para Decimal positivo com duas casas.

    Aceita ``1500``, ``1500.50``, ``1500,50`` e ``1.500,50`` (prefixo ``R$``
    opcional). Levanta ``ValorInvalido`` caso contrário.
    """
    if isinstance(texto_ou_numero, bool) or texto_ou_numero is None:
        raise ValorInvalido("valor inválido")

    if isinstance(texto_ou_numero, Decimal):
        valor = texto_ou_numero
    elif isinstance(texto_ou_numero, (int, float)):
        try:
            valor = Decimal(str(texto_ou_numero))
        except InvalidOperation:
            raise ValorInvalido("valor inválido") from None
    elif isinstance(texto_ou_numero, str):
        texto = texto_ou_numero.strip()
        if texto.upper().startswith("R$"):
            texto = texto[2:].strip()
        if re.match(r"^\d+\.\d{3}$", texto):
            # "1.500" é ambíguo (milhar ou decimal): rejeitar por segurança.
            raise ValorInvalido("formato ambíguo")
        if _RE_SIMPLES.match(texto) or _RE_VIRGULA.match(texto):
            normalizado = texto.replace(",", ".")
        elif _RE_BR.match(texto):
            normalizado = texto.replace(".", "").replace(",", ".")
        else:
            raise ValorInvalido("valor inválido")
        try:
            valor = Decimal(normalizado)
        except InvalidOperation:
            raise ValorInvalido("valor inválido") from None
    else:
        raise ValorInvalido("valor inválido")

    if not valor.is_finite():
        raise ValorInvalido("valor não finito")
    if valor <= 0:
        raise ValorInvalido("valor deve ser maior que zero")
    if valor != valor.quantize(CENTAVOS):
        raise ValorInvalido("máximo de duas casas decimais")
    return valor.quantize(CENTAVOS)


def formatar_brl(valor: Decimal) -> str:
    """Formata como ``R$ 1.500,50``."""
    v = Decimal(valor).quantize(CENTAVOS)
    negativo = v < 0
    inteiro, centavos = f"{abs(v):.2f}".split(".")
    inteiro = f"{int(inteiro):,}".replace(",", ".")
    return f"{'-' if negativo else ''}R$ {inteiro},{centavos}"
