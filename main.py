"""Agente Bancário do Banco 6 Amigos: loop de conversa no terminal."""
import os
import sys

from dotenv import load_dotenv

from agente_bancario.autenticacao_2fa import (
    CanalSeguroTerminal,
    EnviadorConsole,
    Servico2FA,
)
from agente_bancario.banco import CONTA_DEMO, BancoSimulado
from agente_bancario.ferramentas import GuardaDeFerramentas
from agente_bancario.orquestrador import Orquestrador

BASE_URL_GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai/"
MODELO_PADRAO = "gemini-3.8-flash"
MODELO_PADRAO_OPENAI = "gpt-4o-mini"
MSG_CHAVE_AUSENTE = (
    "Erro: defina OPENAI_API_KEY ou GEMINI_API_KEY no ambiente ou no arquivo .env "
    "e execute novamente."
)


class ChaveAusente(Exception):
    """Nenhuma chave de API (OPENAI_API_KEY ou GEMINI_API_KEY) definida."""


def configurar_provedor(env=None) -> tuple[str, str | None, str]:
    """Retorna (chave, base_url, modelo). OPENAI_API_KEY tem prioridade sobre GEMINI_API_KEY.

    Levanta ChaveAusente sem expor valores.
    """
    env = os.environ if env is None else env
    chave = (env.get("OPENAI_API_KEY") or "").strip()
    if chave:
        return chave, None, (env.get("OPENAI_MODEL") or MODELO_PADRAO_OPENAI)
    chave = (env.get("GEMINI_API_KEY") or "").strip()
    if chave:
        return chave, BASE_URL_GEMINI, (env.get("GEMINI_MODEL") or MODELO_PADRAO)
    raise ChaveAusente(MSG_CHAVE_AUSENTE)


def validar_chave(env=None) -> str:
    """Retorna a chave da API ou levanta ChaveAusente (sem expor valores)."""
    return configurar_provedor(env)[0]


def main() -> int:
    load_dotenv()
    try:
        chave, base_url, modelo = configurar_provedor()
    except ChaveAusente as e:
        print(e, file=sys.stderr)
        return 1

    from openai import OpenAI  # import tardio: validar_chave não depende do SDK

    parametros = {"api_key": chave}
    if base_url:
        parametros["base_url"] = base_url
    cliente = OpenAI(**parametros)

    banco = BancoSimulado()
    guarda = GuardaDeFerramentas(banco, CONTA_DEMO)
    servico_2fa = Servico2FA(EnviadorConsole())
    orquestrador = Orquestrador(
        cliente, guarda, modelo, servico_2fa, CanalSeguroTerminal(), CONTA_DEMO
    )

    print("Banco 6 Amigos - Atendimento. Digite 'sair' para encerrar.")
    while True:
        try:
            mensagem = input("\nVocê: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if mensagem.lower() == "sair":
            break
        if not mensagem:
            continue
        print(f"\nAgente: {orquestrador.turno(mensagem)}")
    print("Atendimento encerrado. Obrigado por escolher o Banco 6 Amigos!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
