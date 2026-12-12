"""Testes de exemplo de main.py. Validates: Requirements 12.3, 12.4"""
import sys
import types

import pytest

try:
    import dotenv  # noqa: F401
except ImportError:  # pragma: no cover
    _d = types.ModuleType("dotenv")
    _d.load_dotenv = lambda *a, **k: False
    sys.modules["dotenv"] = _d

import main as main_mod

SEGREDO = "chave-super-secreta-123"


def test_validar_chave_ausente_levanta():
    with pytest.raises(main_mod.ChaveAusente) as exc:
        main_mod.validar_chave({})
    assert "GEMINI_API_KEY" in str(exc.value)


def test_validar_chave_vazia_levanta():
    with pytest.raises(main_mod.ChaveAusente):
        main_mod.validar_chave({"GEMINI_API_KEY": "   "})


def test_validar_chave_presente_retorna():
    assert main_mod.validar_chave({"GEMINI_API_KEY": SEGREDO}) == SEGREDO


def test_mensagem_nao_expoe_chave():
    with pytest.raises(main_mod.ChaveAusente) as exc:
        main_mod.validar_chave({"GEMINI_API_KEY": "", "OUTRA": SEGREDO})
    assert SEGREDO not in str(exc.value)


def test_main_sem_chave_retorna_1(monkeypatch, capsys):
    monkeypatch.setattr(main_mod, "load_dotenv", lambda *a, **k: False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert main_mod.main() == 1
    assert "GEMINI_API_KEY" in capsys.readouterr().err


def test_comando_sair_encerra_loop(monkeypatch, capsys):
    monkeypatch.setattr(main_mod, "load_dotenv", lambda *a, **k: False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", SEGREDO)

    fake_openai = types.ModuleType("openai")
    fake_openai.OpenAI = lambda **kw: object()
    monkeypatch.setitem(sys.modules, "openai", fake_openai)

    turnos = []

    class OrqFalso:
        def __init__(self, *a, **k):
            pass

        def turno(self, msg):
            turnos.append(msg)
            return "ok"

    monkeypatch.setattr(main_mod, "Orquestrador", OrqFalso)

    entradas = iter(["", "olá", "SAIR", "nunca lida"])
    monkeypatch.setattr("builtins.input", lambda *_: next(entradas))

    assert main_mod.main() == 0
    assert turnos == ["olá"]
    out = capsys.readouterr().out
    assert "Atendimento encerrado" in out
    assert SEGREDO not in out


def test_openai_tem_prioridade_e_usa_endpoint_padrao():
    chave, base_url, modelo = main_mod.configurar_provedor(
        {"OPENAI_API_KEY": "sk-a", "GEMINI_API_KEY": "g-b"}
    )
    assert (chave, base_url, modelo) == ("sk-a", None, main_mod.MODELO_PADRAO_OPENAI)


def test_openai_modelo_configuravel():
    _, _, modelo = main_mod.configurar_provedor(
        {"OPENAI_API_KEY": "sk-a", "OPENAI_MODEL": "gpt-4.1-mini"}
    )
    assert modelo == "gpt-4.1-mini"


def test_gemini_usado_sem_openai():
    chave, base_url, modelo = main_mod.configurar_provedor({"GEMINI_API_KEY": "g-b"})
    assert chave == "g-b"
    assert base_url == main_mod.BASE_URL_GEMINI
    assert modelo == main_mod.MODELO_PADRAO