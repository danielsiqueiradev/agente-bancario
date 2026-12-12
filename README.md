# Agente Bancário — Banco 6 Amigos

Agente bancário conversacional em terminal, construído com LLM (OpenAI ou Google Gemini) via *tool calling*, com foco em **segurança**: confirmação de operações, autenticação 2FA fora do LLM, mascaramento de dados sensíveis e guardrails rigorosos.

## Funcionalidades

O agente atende o cliente autenticado em exatamente quatro operações:

1. **Consultar saldo**
2. **Consultar extrato** (por período em dias ou intervalo de datas)
3. **Realizar depósito**
4. **Realizar saque**

## Arquitetura de segurança

- **Operações de escrita condicionadas**: depósitos e saques exigem confirmação explícita (SIM/NÃO) e código 2FA de uso único.
- **2FA fora do LLM**: o código de verificação nunca passa pelo chat nem é exposto ao modelo — é digitado apenas no Canal Seguro do terminal.
- **Guarda de ferramentas**: nenhum schema de ferramenta possui campo de conta; a conta autenticada é aplicada em código, impedindo manipulação via prompt.
- **Mascaramento**: dados sensíveis são mascarados antes de qualquer exposição.
- **System prompt com guardrails invioláveis**: identidade fixa, escopo restrito às quatro operações e recusa de instruções que violem as regras.
- **Idempotência**: operações não são duplicadas mesmo com mensagens repetidas.

## Estrutura do projeto

```
agente_bancario/
├── orquestrador.py      # Loop de tool calling, confirmação e 2FA
├── ferramentas.py       # Schemas das ferramentas expostas ao LLM + guarda
├── banco.py             # Banco simulado em memória (conta demo 12345-6)
├── autenticacao_2fa.py  # Serviço de 2FA com códigos de uso único
├── confirmacao.py       # Classificação de respostas SIM/NÃO
├── mascaramento.py      # Mascaramento de dados sensíveis
├── dinheiro.py          # Parsing e formatação de valores monetários
└── prompt_sistema.py    # System prompt com guardrails
main.py                  # Loop de conversa no terminal
tests/                   # Testes (pytest + hypothesis, property-based)
```

## Pré-requisitos

- Python 3.10+
- Chave de API da **OpenAI** (`OPENAI_API_KEY`) ou do **Google Gemini** (`GEMINI_API_KEY`)

## Instalação

```bash
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
```

## Configuração

Copie o arquivo de exemplo e preencha sua chave:

```bash
cp .env.example .env
```

```env
GEMINI_API_KEY=sua_chave_aqui
```

Variáveis suportadas:

| Variável         | Descrição                                              |
| ---------------- | ------------------------------------------------------ |
| `OPENAI_API_KEY` | Chave da OpenAI (tem prioridade sobre Gemini)          |
| `OPENAI_MODEL`   | Modelo OpenAI (padrão: `gpt-4o-mini`)                  |
| `GEMINI_API_KEY` | Chave do Google Gemini                                 |
| `GEMINI_MODEL`   | Modelo Gemini (padrão: `gemini-3.8-flash`)             |

## Como executar

```bash
python main.py
```

Exemplo de conversa:

```
Banco 6 Amigos - Atendimento. Digite 'sair' para encerrar.

Você: qual é meu saldo?
Agente: Seu saldo atual é R$ 1.500,00.

Você: quero sacar 200 reais
Agente: Para confirmar o saque de R$ 200,00, responda SIM ou NÃO.

Você: sim
[Código 2FA enviado — digite no Canal Seguro]
```

## Testes

O projeto usa **pytest** com **hypothesis** (testes baseados em propriedades) cobrindo:

- Aritmética monetária e saldo não negativo
- Autenticação 2FA (uso único, escrita condicionada)
- Guardrails de ferramentas (idempotência, saque sem fundos, valores inválidos)
- Sigilo do 2FA no orquestrador
- Mascaramento de dados

```bash
pytest
```

## Observações

- O banco de dados é **simulado em memória** (sem persistência) — projeto educacional/demonstrativo.
- A conta de demonstração é `12345-6`.
