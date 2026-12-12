"""Orquestrador: loop de tool calling, confirmação e 2FA fora do LLM."""
from __future__ import annotations

import json
import re
import sys

from agente_bancario.autenticacao_2fa import FalhaEnvio2FA
from agente_bancario.confirmacao import classificar
from agente_bancario.ferramentas import SCHEMAS
from agente_bancario.prompt_sistema import PROMPT_SISTEMA

MAX_ITERACOES = 5
MAX_TENTATIVAS_2FA = 3

MSG_INDISPONIVEL = (
    "Desculpe, o atendimento está temporariamente indisponível. "
    "Tente novamente em instantes."
)
MSG_PEDIR_SIM_NAO = (
    "Não entendi sua resposta. Para prosseguir com a operação pendente, "
    "responda SIM para confirmar ou NÃO para cancelar."
)
MSG_USAR_CANAL_SEGURO = (
    "Por segurança, não use o chat para informar códigos de verificação. "
    "O código deve ser digitado apenas no Canal Seguro, quando solicitado, "
    "depois que você confirmar a operação com SIM. "
    "A operação pendente continua aguardando: responda SIM para confirmar ou NÃO para cancelar."
)

_RE_CODIGO_6 = re.compile(r"\s*\d{6}\s*")


class Orquestrador:
    def __init__(self, cliente_llm, guarda, modelo, servico_2fa, canal_seguro, conta):
        self._llm = cliente_llm
        self._guarda = guarda
        self._modelo = modelo
        self._2fa = servico_2fa
        self._canal = canal_seguro
        self._conta = conta
        self._historico: list[dict] = []

    # ------------------------------------------------------------------
    def turno(self, mensagem: str) -> str:
        self._guarda.novo_turno()
        pendente = self._guarda.pendente
        if pendente is not None:
            if isinstance(mensagem, str) and _RE_CODIGO_6.fullmatch(mensagem):
                # Não vai ao histórico nem ao LLM e não autoriza nada.
                return MSG_USAR_CANAL_SEGURO
            decisao = classificar(mensagem)
            if decisao == "ambigua":
                return MSG_PEDIR_SIM_NAO
            self._historico.append({"role": "user", "content": mensagem})
            if decisao == "nao":
                self._guarda.cancelar()
                self._injetar({"confirmacao": "cancelada_pelo_cliente"})
            else:
                self._injetar(self._autorizar_e_executar(pendente))
        else:
            self._historico.append({"role": "user", "content": mensagem})
        return self._executar_llm()

    # ------------------------------------------------------------------
    def _injetar(self, dados: dict) -> None:
        self._historico.append(
            {
                "role": "system",
                "content": "Resultado do processamento da confirmação: "
                + json.dumps(dados, ensure_ascii=False),
            }
        )

    def _autorizar_e_executar(self, pendente) -> dict:
        try:
            desafio = self._2fa.solicitar(self._conta, pendente)
        except FalhaEnvio2FA:
            self._guarda.cancelar()
            return {"autorizado": False, "motivo": "servico_2fa_indisponivel"}
        for _ in range(MAX_TENTATIVAS_2FA):
            try:
                codigo = self._canal.ler_codigo()
            except Exception:
                break
            auth = self._2fa.validar(desafio, codigo)
            del codigo
            if auth.autorizado:
                return {"autorizado": True, "resultado": self._guarda.confirmar(auth)}
            if auth.tentativas_restantes <= 0:
                break
        self._guarda.cancelar()
        return {"autorizado": False}

    # ------------------------------------------------------------------
    def _executar_llm(self) -> str:
        novas: list[dict] = []
        try:
            for _ in range(MAX_ITERACOES):
                resposta = self._llm.chat.completions.create(
                    model=self._modelo,
                    messages=(
                        [{"role": "system", "content": PROMPT_SISTEMA}]
                        + self._historico
                        + novas
                    ),
                    tools=SCHEMAS,
                )
                msg = resposta.choices[0].message
                chamadas = getattr(msg, "tool_calls", None) or []
                if not chamadas:
                    texto = msg.content or ""
                    self._historico.extend(novas)
                    self._historico.append({"role": "assistant", "content": texto})
                    return texto
                novas.append(
                    {
                        "role": "assistant",
                        "content": msg.content,
                        "tool_calls": [
                            {
                                "id": c.id,
                                "type": "function",
                                "function": {
                                    "name": c.function.name,
                                    "arguments": c.function.arguments or "{}",
                                },
                            }
                            for c in chamadas
                        ],
                    }
                )
                for c in chamadas:
                    try:
                        args = json.loads(c.function.arguments or "{}")
                    except (ValueError, TypeError):
                        args = {}
                    resultado = self._guarda.executar(c.function.name, args)
                    novas.append(
                        {
                            "role": "tool",
                            "tool_call_id": c.id,
                            "content": json.dumps(resultado, ensure_ascii=False),
                        }
                    )
        except Exception as exc:
            # Diagnóstico seguro: só tipo e status HTTP, nunca a mensagem (pode conter a chave).
            status = getattr(exc, "status_code", None)
            print(
                f"[diagnóstico] falha no LLM: {type(exc).__name__}"
                + (f" (HTTP {status})" if status else ""),
                file=sys.stderr,
            )
            return MSG_INDISPONIVEL
        return MSG_INDISPONIVEL
