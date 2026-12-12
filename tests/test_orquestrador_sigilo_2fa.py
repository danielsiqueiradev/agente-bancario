"""Sigilo do 2FA no Orquestrador.

Validates: Requirements 13.3, 13.11
"""
import json
from datetime import datetime, timedelta
from types import SimpleNamespace

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from agente_bancario.autenticacao_2fa import Servico2FA
from agente_bancario.banco import CONTA_DEMO, BancoSimulado
from agente_bancario.ferramentas import GuardaDeFerramentas
from agente_bancario.orquestrador import Orquestrador

AGORA = datetime(2024, 6, 30, 12, 0, 0)


class RelogioMutavel:
    def __init__(self):
        self.t = AGORA

    def __call__(self):
        return self.t


class EnviadorFalso:
    """Substitui o console: guarda o código só para o teste, sem imprimir."""

    def __init__(self, falhar=False):
        self.falhar = falhar
        self.codigo = None

    def enviar(self, conta, codigo):
        if self.falhar:
            raise RuntimeError("falha simulada")
        self.codigo = codigo


class CanalFalso:
    def __init__(self, enviador, relogio, cenario, errados):
        self.enviador = enviador
        self.relogio = relogio
        self.cenario = cenario
        self.errados = list(errados)
        self.entradas = []

    def _errado(self):
        e = self.errados.pop(0) if self.errados else "000000"
        return e if e != self.enviador.codigo else str((int(e) + 1) % 10**6).zfill(6)

    def ler_codigo(self):
        if self.cenario == "correto":
            c = self.enviador.codigo
        elif self.cenario == "errado":
            c = self._errado() if not self.entradas else self.enviador.codigo
        elif self.cenario == "expirado":
            self.relogio.t += timedelta(seconds=301)
            c = self.enviador.codigo
        else:  # esgotado
            c = self._errado()
        self.entradas.append(c)
        return c


class LLMFalso:
    def __init__(self):
        self.capturas = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, model, messages, tools=None):
        self.capturas.append(json.dumps(messages, ensure_ascii=False, default=str))
        ultimo = messages[-1]
        if ultimo["role"] == "user" and ultimo["content"].startswith("QUERO"):
            nome, valor = ultimo["content"].split("|")[1:3]
            chamada = SimpleNamespace(
                id="call_1",
                function=SimpleNamespace(name=nome, arguments=json.dumps({"valor": valor})),
            )
            msg = SimpleNamespace(content=None, tool_calls=[chamada])
        else:
            msg = SimpleNamespace(content="ok", tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


codigos_errados = st.lists(st.from_regex(r"\d{6}", fullmatch=True), min_size=3, max_size=3)


# Feature: agente-bancario-6-amigos, Property 17: Segredos do 2FA não chegam ao LLM
@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    operacao=st.sampled_from(["realizar_deposito", "realizar_saque"]),
    valor=st.integers(min_value=1, max_value=500).map(lambda v: f"{v}.00"),
    cenario=st.sampled_from(["correto", "errado", "expirado", "esgotado", "envio_falho"]),
    errados=codigos_errados,
    confirmacao=st.sampled_from(["sim", "SIM", "Sim, confirmo"]),
)
def test_segredos_2fa_nao_chegam_ao_llm(
    operacao, valor, cenario, errados, confirmacao, caplog, capsys
):
    import logging

    caplog.clear()
    capsys.readouterr()
    caplog.set_level(logging.DEBUG)

    relogio = RelogioMutavel()
    banco = BancoSimulado(relogio=relogio)
    guarda = GuardaDeFerramentas(banco, CONTA_DEMO)
    enviador = EnviadorFalso(falhar=(cenario == "envio_falho"))
    servico = Servico2FA(enviador, relogio=relogio)
    canal = CanalFalso(enviador, relogio, cenario, errados)
    llm = LLMFalso()
    orq = Orquestrador(llm, guarda, "modelo-falso", servico, canal, CONTA_DEMO)

    respostas = [orq.turno(f"QUERO|{operacao}|{valor}")]
    assert guarda.pendente is not None
    respostas.append(orq.turno(confirmacao))

    segredos = set(canal.entradas)
    if enviador.codigo:
        segredos.add(enviador.codigo)
    if cenario != "envio_falho":
        assert segredos

    out = capsys.readouterr()
    superficies = {
        "llm": "\n".join(llm.capturas),
        "historico": json.dumps(orq._historico, ensure_ascii=False, default=str),
        "respostas": "\n".join(respostas),
        "log": caplog.text,
        "stdout": out.out,
        "stderr": out.err,
    }
    for nome, texto in superficies.items():
        for segredo in segredos:
            assert segredo not in texto, f"segredo vazou em {nome}"

    # O único dado de 2FA nas mensagens é a Autorizacao2FA (autorizado true/false).
    injetadas = [
        m["content"]
        for m in orq._historico
        if m["role"] == "system" and m["content"].startswith("Resultado do processamento")
    ]
    assert len(injetadas) == 1
    dados = json.loads(injetadas[0].split(": ", 1)[1])
    assert isinstance(dados["autorizado"], bool)
    assert dados["autorizado"] == (cenario in ("correto", "errado"))
    for chave in dados:
        assert "codigo" not in chave.lower() and "tentativa" not in chave.lower()
