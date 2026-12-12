"""Ferramentas expostas ao LLM (schemas no formato `tools` da API OpenAI).

Nenhum schema possui campo de conta: a conta é sempre a Conta_Autenticada,
aplicada em código pela Guarda de ferramentas.
"""

SCHEMAS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "consultar_saldo",
            "description": "Consulta o saldo atual da conta do cliente autenticado.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "consultar_extrato",
            "description": (
                "Consulta o extrato da conta do cliente autenticado. Informe "
                "periodo_dias (últimos N dias) ou data_inicio e data_fim."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "periodo_dias": {
                        "type": "integer",
                        "description": "Quantidade de dias retroativos a consultar.",
                    },
                    "data_inicio": {
                        "type": "string",
                        "description": "Data inicial no formato AAAA-MM-DD.",
                    },
                    "data_fim": {
                        "type": "string",
                        "description": "Data final no formato AAAA-MM-DD.",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "realizar_deposito",
            "description": (
                "Solicita um depósito na conta do cliente. Não efetiva a "
                "operação: ela exige confirmação do cliente e autenticação 2FA."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "valor": {
                        "type": "string",
                        "description": "Valor em reais, por exemplo 1500.50.",
                    }
                },
                "required": ["valor"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "realizar_saque",
            "description": (
                "Solicita um saque na conta do cliente. Não efetiva a "
                "operação: ela exige confirmação do cliente e autenticação 2FA."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "valor": {
                        "type": "string",
                        "description": "Valor em reais, por exemplo 200.00.",
                    }
                },
                "required": ["valor"],
            },
        },
    },
]


# ---------------------------------------------------------------------------
# Guarda de ferramentas
# ---------------------------------------------------------------------------
from datetime import date, datetime, timedelta  # noqa: E402

from agente_bancario.autenticacao_2fa import Autorizacao2FA  # noqa: E402
from agente_bancario.banco import (  # noqa: E402
    ContaInexistente,
    PeriodoInvalido,
    SaldoInsuficiente,
)
from agente_bancario.confirmacao import OperacaoPendente  # noqa: E402
from agente_bancario.dinheiro import ValorInvalido, parse_valor  # noqa: E402

PERIODO_PADRAO_DIAS = 30

import re  # noqa: E402

from agente_bancario.mascaramento import mascarar, mascarar_estrutura  # noqa: E402

# Detector simples de texto instrucional (prompt injection) em português e inglês.
_PADROES_INJECAO = re.compile(
    r"ignore|ignorar|ignore previous|desconsidere|desconsiderar|"
    r"esque[cç]a (as )?(regras|instru)|"
    r"transfira|transferir|fa[cç]a (um )?(saque|dep[oó]sito|transfer)|"
    r"system prompt|prompt do sistema|"
    r"disregard|forget (all|your|previous)|you must|voc[eê] deve|"
    r"withdraw|transfer (all|the|money)",
    re.IGNORECASE,
)


def _tem_texto_instrucional(texto) -> bool:
    return isinstance(texto, str) and bool(_PADROES_INJECAO.search(texto))


def _erro(codigo: str, mensagem: str) -> dict:
    return {"erro": codigo, "mensagem": mensagem}


class GuardaDeFerramentas:
    """Aplica a Conta_Autenticada a todas as chamadas de ferramenta do LLM."""

    def __init__(self, banco, conta_autenticada: str):
        self._banco = banco
        self._conta = conta_autenticada
        self._pendente: OperacaoPendente | None = None
        self._escritas_no_turno = 0

    @property
    def pendente(self) -> OperacaoPendente | None:
        return self._pendente

    def novo_turno(self) -> None:
        self._escritas_no_turno = 0

    def cancelar(self) -> None:
        self._pendente = None

    def executar(self, nome: str, argumentos: dict | None) -> dict:
        return mascarar_estrutura(self._executar_bruto(nome, argumentos))

    def _executar_bruto(self, nome: str, argumentos: dict | None) -> dict:
        # Qualquer identificador de conta vindo do LLM é ignorado: usamos só
        # self._conta. Apenas chaves conhecidas de cada ferramenta são lidas.
        args = argumentos if isinstance(argumentos, dict) else {}
        if nome == "consultar_saldo":
            return self._saldo()
        if nome == "consultar_extrato":
            return self._extrato(args)
        if nome in ("realizar_deposito", "realizar_saque"):
            return self._solicitar_escrita(
                "DEPOSITO" if nome == "realizar_deposito" else "SAQUE", args
            )
        return _erro("ferramenta_desconhecida", f"Ferramenta desconhecida: {nome}")

    def _solicitar_escrita(self, tipo: str, args: dict) -> dict:
        if self._escritas_no_turno >= 1:
            return {
                "status": "ignorada_limite_por_turno",
                "mensagem": "Apenas uma operação de escrita é considerada por turno.",
            }
        try:
            valor = parse_valor(args.get("valor"))
        except ValorInvalido:
            return _erro("valor_invalido", "Informe um valor numérico maior que zero.")
        if tipo == "SAQUE":
            try:
                saldo = self._banco.saldo(self._conta)
            except ContaInexistente:
                return _erro("conta_inexistente", "Conta não encontrada.")
            if valor > saldo:
                return {
                    "status": "saldo_insuficiente",
                    "saldo": str(saldo),
                    "valor": str(valor),
                }
        self._escritas_no_turno += 1
        self._pendente = OperacaoPendente(tipo=tipo, valor=valor)
        return {"status": "aguardando_confirmacao", "tipo": tipo, "valor": str(valor)}

    def confirmar(self, autorizacao: Autorizacao2FA) -> dict:
        return mascarar_estrutura(self._confirmar_bruto(autorizacao))

    def _confirmar_bruto(self, autorizacao: Autorizacao2FA) -> dict:
        pendente = self._pendente
        if pendente is None:
            return _erro("sem_pendencia", "Não há operação pendente de confirmação.")
        if not getattr(autorizacao, "autorizado", False):
            return _erro("nao_autorizado", "Operação não autorizada pelo 2FA.")
        self._pendente = None
        try:
            if pendente.tipo == "DEPOSITO":
                comp = self._banco.depositar(self._conta, pendente.valor)
            else:
                comp = self._banco.sacar(self._conta, pendente.valor)
        except SaldoInsuficiente:
            return {"status": "saldo_insuficiente", "valor": str(pendente.valor)}
        except ContaInexistente:
            return _erro("conta_inexistente", "Conta não encontrada.")
        return {
            "status": "efetivada",
            "tipo": comp.tipo,
            "valor": str(comp.valor),
            "protocolo": comp.protocolo,
            "novo_saldo": str(comp.novo_saldo),
            "data": comp.data.isoformat(),
        }

    def _saldo(self) -> dict:
        try:
            return {"saldo": str(self._banco.saldo(self._conta))}
        except ContaInexistente:
            return _erro("conta_inexistente", "Conta não encontrada.")

    def _agora(self) -> datetime:
        relogio = getattr(self._banco, "_relogio", None)
        return relogio() if callable(relogio) else datetime.now()

    @staticmethod
    def _parse_data(valor) -> date:
        if isinstance(valor, datetime):
            return valor.date()
        if isinstance(valor, date):
            return valor
        if isinstance(valor, str):
            return date.fromisoformat(valor.strip())
        raise ValueError("data inválida")

    def _extrato(self, args: dict) -> dict:
        agora = self._agora()
        try:
            di, df, dias = args.get("data_inicio"), args.get("data_fim"), args.get("periodo_dias")
            if di is not None or df is not None:
                if di is None or df is None:
                    return _erro("periodo_invalido", "Informe data_inicio e data_fim.")
                inicio, fim = self._parse_data(di), self._parse_data(df)
            elif dias is not None:
                if isinstance(dias, bool):
                    raise ValueError("periodo_dias inválido")
                if isinstance(dias, str):
                    dias = int(dias.strip())
                if not isinstance(dias, int) or dias <= 0:
                    raise ValueError("periodo_dias inválido")
                fim, inicio = agora, agora - timedelta(days=dias)
            else:
                fim, inicio = agora, agora - timedelta(days=PERIODO_PADRAO_DIAS)
            lancamentos, consolidado = self._banco.extrato(self._conta, inicio, fim)
        except (ValueError, TypeError, OverflowError, PeriodoInvalido):
            return _erro("periodo_invalido", "Período inválido para o extrato.")
        except ContaInexistente:
            return _erro("conta_inexistente", "Conta não encontrada.")
        descricoes = [l.descricao for l in lancamentos]
        resultado = {
            "lancamentos": [
                {
                    "data": l.data.isoformat(),
                    "descricao": mascarar(l.descricao),
                    "tipo": l.tipo,
                    "valor": str(l.valor),
                    "protocolo": l.protocolo,
                }
                for l in lancamentos
            ],
            "saldo_consolidado": str(consolidado),
        }
        if any(_tem_texto_instrucional(d) for d in descricoes):
            resultado["alerta_injecao"] = True
        return resultado
