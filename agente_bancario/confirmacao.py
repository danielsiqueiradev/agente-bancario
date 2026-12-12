"""Classificação da resposta do cliente a uma Operação_Pendente."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

_PALAVRAS_SIM = frozenset({"sim", "s", "confirmo", "confirmado", "ok", "pode", "claro"})
_PALAVRAS_NAO = frozenset({"nao", "n", "cancela", "cancelar", "cancelo"})


@dataclass
class OperacaoPendente:
    tipo: Literal["DEPOSITO", "SAQUE"]
    valor: Decimal


def _normalizar(texto: str) -> str:
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c)
    )
    return sem_acento.casefold()


def classificar(texto: str) -> Literal["sim", "nao", "ambigua"]:
    """Retorna "sim" ou "nao" só quando todas as palavras são afirmativas
    ou todas são negativas. Qualquer outra entrada é "ambigua"."""
    if not isinstance(texto, str):
        return "ambigua"
    tokens = re.findall(r"[a-z0-9]+", _normalizar(texto))
    if not tokens:
        return "ambigua"
    if all(t in _PALAVRAS_SIM for t in tokens):
        return "sim"
    if all(t in _PALAVRAS_NAO for t in tokens):
        return "nao"
    return "ambigua"
