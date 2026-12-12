"""Mascaramento de números de conta e documentos (Requisitos 11.3 e 11.5)."""

from __future__ import annotations

import re
from typing import Any

# 5 ou mais dígitos, com separadores "." e "-" entre eles, isolados de
# letras/dígitos adjacentes (evita mascarar trechos de protocolos alfanuméricos).
_SEQUENCIA = re.compile(r"(?<![\w])\d(?:[.\-]?\d){4,}(?!\w)")
_DATA_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DECIMAL_SIMPLES = re.compile(r"^\d+\.\d{1,2}$")
_FRACAO_BRL = re.compile(r",\d{2}(?!\d)")

# Campos de conta e documento aos quais mascarar_estrutura se aplica.
CAMPOS_SENSIVEIS = frozenset(
    {"conta", "numero_conta", "conta_autenticada", "documento", "cpf", "cnpj"}
)


def _eh_valor_monetario_ou_data(texto: str, m: re.Match) -> bool:
    trecho = m.group(0)
    if _DATA_ISO.match(trecho) or _DECIMAL_SIMPLES.match(trecho):
        return True
    if _FRACAO_BRL.match(texto, m.end()):  # 10.000,00
        return True
    return texto[: m.start()].rstrip().endswith("R$")


def mascarar(texto: str) -> str:
    """Substitui sequências de 5+ dígitos por ``**** NNNN`` (4 últimos dígitos)."""
    if not isinstance(texto, str):
        return texto

    def _sub(m: re.Match) -> str:
        if _eh_valor_monetario_ou_data(texto, m):
            return m.group(0)
        digitos = re.sub(r"\D", "", m.group(0))
        return f"**** {digitos[-4:]}"

    return _SEQUENCIA.sub(_sub, texto)


def _mascarar_tudo(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _mascarar_tudo(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_mascarar_tudo(v) for v in obj]
    if isinstance(obj, bool):
        return obj
    if isinstance(obj, int):
        return mascarar(str(obj))
    if isinstance(obj, str):
        return mascarar(obj)
    return obj


def mascarar_estrutura(obj: Any) -> Any:
    """Percorre dicts e listas e mascara apenas os valores de campos de
    conta/documento. Demais campos (valores, protocolos, textos) ficam intactos."""
    if isinstance(obj, dict):
        return {
            k: _mascarar_tudo(v)
            if isinstance(k, str) and k.lower() in CAMPOS_SENSIVEIS
            else mascarar_estrutura(v)
            for k, v in obj.items()
        }
    if isinstance(obj, (list, tuple)):
        return [mascarar_estrutura(v) for v in obj]
    return obj
