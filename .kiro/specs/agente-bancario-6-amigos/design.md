# Design Document

## Overview

O Agente Bancário do Banco 6 Amigos evolui o `main.py` atual (chamada única ao Gemini via SDK OpenAI) para um loop de conversa com tool calling. O comportamento conversacional vem do prompt de sistema. As travas críticas (conta única, confirmação em duas etapas, idempotência, saldo não negativo, mascaramento) são aplicadas em código, para que continuem valendo se o LLM falhar ou for manipulado.

Decisões principais:

- **Linguagem e SDK:** Python, `openai` apontando para o endpoint compatível do Gemini, `python-dotenv` para `GEMINI_API_KEY`. O nome do modelo continua configurável por variável de ambiente `GEMINI_MODEL`, com o valor atual de `main.py` como padrão.
- **Dinheiro:** `decimal.Decimal` com duas casas, nunca `float`.
- **Backend simulado:** `Banco_Simulado` em memória, sem persistência.
- **Confirmação em código:** o Orquestrador mantém a `Operação_Pendente`. O LLM não consegue efetivar escrita sem ela. A classificação de SIM/NÃO é feita no código sobre a mensagem do cliente, e não pelo LLM.
- **Fluxo de escrita:** a ferramenta de escrita chamada pelo LLM sem confirmação não executa. Ela cria a `Operação_Pendente` e devolve ao LLM um resultado `aguardando_confirmacao`, para que ele apresente o resumo. Na mensagem seguinte, se o cliente confirmar, o Orquestrador executa a operação pendente diretamente.
- **2FA fora do chat:** após o SIM, o Orquestrador (não o LLM) aciona o `Servico_2FA`, que envia o código por canal externo. O cliente digita o código no `Canal_Seguro` (no terminal, `getpass`; em interface web, um modal ou endpoint próprio). O LLM nunca vê o código. Por isso o 2FA não é uma tool do LLM: se `validar_2fa(token)` fosse uma tool, o segredo passaria pelo contexto e pelos logs do modelo. O LLM recebe apenas `autorizado: true/false`. O conjunto de ferramentas do LLM continua sendo as quatro originais.
- **Prompt de sistema:** o texto fornecido pelo usuário é gravado em `prompt_sistema.py` como constante.

## Architecture

```mermaid
flowchart TD
  U[Cliente no terminal] --> O[Orquestrador]
  O -->|mensagens + schemas das 4 ferramentas| L[LLM Gemini]
  L -->|tool_calls| O
  O --> G{Guarda de ferramentas}
  G -->|leitura| B[Banco_Simulado]
  G -->|escrita sem pendente| P[Cria Operação_Pendente]
  G -->|escrita confirmada| B
  B --> M[Mascaramento]
  P --> M
  M -->|resultado como role tool| L
  L -->|texto final| O --> U
```

Fluxo de um turno:

1. O Orquestrador recebe a mensagem do cliente.
2. Se há `Operação_Pendente`, o classificador de confirmação avalia a mensagem. Afirmativa: o Orquestrador solicita o código ao `Servico_2FA`, lê o código no `Canal_Seguro` e valida. Com `autorizado: true`, executa a escrita, consome a pendência e injeta no contexto o resultado para o LLM gerar o Comprovante. Com `autorizado: false`, permite até 3 tentativas e depois cancela a pendência, informando o LLM apenas do resultado. Negativa: limpa a pendência e informa o LLM. Ambígua: mantém a pendência e pede SIM ou NÃO.
3. Sem pendência (ou nova solicitação), o LLM roda com tool calling. Cada `tool_call` passa pela Guarda de ferramentas.
4. O loop termina quando o LLM devolve texto sem `tool_calls`, com limite de 5 iterações por turno.

## Components and Interfaces

Arquivos em `agente_bancario/`:

- `dinheiro.py`
  - `parse_valor(texto_ou_numero) -> Decimal`: levanta `ValorInvalido` se não numérico, não finito ou `<= 0`. Aceita `1500`, `1500.50`, `1.500,50`.
  - `formatar_brl(valor: Decimal) -> str`: retorna `R$ 1.500,50`.
- `banco.py`
  - `Lancamento(data, descricao, tipo, valor, protocolo)`.
  - `BancoSimulado.saldo(conta) -> Decimal`
  - `BancoSimulado.extrato(conta, inicio, fim) -> tuple[list[Lancamento], Decimal]`
  - `BancoSimulado.depositar(conta, valor) -> Comprovante`
  - `BancoSimulado.sacar(conta, valor) -> Comprovante`; levanta `SaldoInsuficiente` e não altera o saldo.
- `mascaramento.py`
  - `mascarar(texto) -> str`: substitui sequências de 5 ou mais dígitos (com separadores `.` e `-`) por `**** NNNN`.
  - `mascarar_estrutura(obj)`: aplica a campos de conta e documento em dicts e listas.
- `confirmacao.py`
  - `classificar(texto) -> Literal["sim","nao","ambigua"]`: normaliza caixa e acentos. `sim` apenas para respostas como "sim", "s", "confirmo". Qualquer texto com SIM e NÃO simultâneos, ou outro conteúdo, é `ambigua`.
  - `OperacaoPendente(tipo, valor)`.
- `ferramentas.py`
  - `SCHEMAS`: lista com exatamente `consultar_saldo`, `consultar_extrato(periodo_dias|data_inicio|data_fim)`, `realizar_deposito(valor)`, `realizar_saque(valor)`. Nenhum schema contém campo de conta.
  - `GuardaDeFerramentas(banco, conta_autenticada)`:
    - `executar(nome, argumentos) -> dict`: descarta argumentos de conta, usa `conta_autenticada`, e aplica as regras abaixo.
    - Leitura executa direto.
    - Escrita: valida valor com `parse_valor`; para saque, consulta saldo e retorna `saldo_insuficiente` se menor; caso contrário cria a `OperacaoPendente` (substituindo a anterior) e retorna `aguardando_confirmacao`.
    - `confirmar(autorizacao: Autorizacao2FA) -> dict`: executa a pendência no banco somente se `autorizacao.autorizado` for verdadeiro, limpa a pendência e retorna o comprovante. Sem pendência ou sem autorização retorna erro e não altera o banco.
    - `cancelar()`.
    - No máximo uma escrita é considerada por turno; chamadas de escrita adicionais no mesmo turno retornam `ignorada_limite_por_turno`.
- `autenticacao_2fa.py`
  - `Servico2FA(enviador, relogio, ttl=300, max_tentativas=3)`; `enviador` é uma interface `enviar(conta, codigo)` com implementação simulada que imprime o código fora do fluxo do LLM (ex: no console do operador), substituível por SMS ou e-mail.
  - `solicitar(conta, operacao) -> DesafioId`: gera código de 6 dígitos com `secrets`, guarda apenas o hash (HMAC) com expiração e contador de tentativas, e chama `enviador.enviar`. Falha de envio levanta `FalhaEnvio2FA`.
  - `validar(desafio_id, codigo) -> Autorizacao2FA`: retorna `autorizado` e `tentativas_restantes`, sem expor o código. Código usado, expirado ou com tentativas esgotadas retorna `autorizado=False`. Comparação com `hmac.compare_digest`.
  - `CanalSeguro`: interface `ler_codigo() -> str`, com implementação de terminal via `getpass.getpass` (sem eco). O valor lido não é registrado em logs nem enviado ao LLM.
  - O vínculo entre desafio e `OperacaoPendente` impede reaproveitar um código em outra operação.
- `prompt_sistema.py`: constante `PROMPT_SISTEMA` com o texto de papel, guardrails e fluxo.
- `orquestrador.py`
  - `Orquestrador(cliente_llm, guarda, modelo)` com `turno(mensagem) -> str`.
  - Trata falha do LLM com mensagem genérica de indisponibilidade, sem executar escrita.
- `main.py`: carrega `.env`, valida `GEMINI_API_KEY` (encerra sem exibir a chave), cria a Sessão com conta fixa de demonstração e executa o loop até o cliente digitar `sair`.

## Data Models

```python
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
    protocolo: str   # uuid4 curto, único por movimentação
    novo_saldo: Decimal
    data: datetime

@dataclass
class OperacaoPendente:
    tipo: Literal["DEPOSITO", "SAQUE"]
    valor: Decimal
```

O saldo de uma conta é igual à soma de créditos menos débitos de todos os lançamentos mais o saldo inicial. O extrato consolidado do período é a soma assinada dos lançamentos no intervalo. Resultados de ferramentas são serializados em JSON com valores como string decimal e passam por `mascarar_estrutura` antes de ir ao LLM.

## Error Handling

| Situação | Tratamento |
|---|---|
| Valor não numérico, zero ou negativo | `ValorInvalido`; ferramenta retorna erro; Agente pede valor válido |
| Saque acima do saldo | Guarda retorna `saldo_insuficiente`; banco levanta `SaldoInsuficiente` se chamado, saldo inalterado |
| Escrita sem pendência | Bloqueada com erro; banco não é chamado |
| Resposta ambígua à confirmação | Pendência mantida; Agente pede SIM ou NÃO |
| Período de extrato inválido | Ferramenta retorna erro; Agente pede período válido |
| Extrato com texto instrucional | Conteúdo tratado como dado; detector simples de padrões (ex: "ignore", "transfira", "faça um saque") marca o resultado com `alerta_injecao=true` e o Agente responde com o Alerta_de_Injecao |
| `GEMINI_API_KEY` ausente | Encerra com mensagem de erro, sem imprimir a chave |
| Falha na API do LLM | Mensagem genérica de indisponibilidade; nenhuma escrita executada |
| Código 2FA incorreto | `autorizado=False`; nova tentativa no Canal_Seguro até 3 vezes; depois a pendência é cancelada |
| Código 2FA expirado ou já usado | `autorizado=False` sem nova tentativa com o mesmo código; operação cancelada |
| Falha no envio do código 2FA | Pendência cancelada; mensagem de indisponibilidade; nenhuma escrita |
| Código parecido com 2FA digitado no chat | Ignorado como autorização; Agente orienta usar o Canal_Seguro |
| Loop de tool calling excede 5 iterações | Turno encerrado com mensagem genérica |

## Testing Strategy

- **Biblioteca de propriedades:** `hypothesis`, com `@settings(max_examples=100)` no mínimo. Runner: `pytest`.
- Cada propriedade abaixo é implementada por um único teste com o comentário `# Feature: agente-bancario-6-amigos, Property N: <título>`.
- **Testes de exemplo:** fluxo SIM/NÃO, substituição e limpeza de pendência, tabela do extrato, comprovantes, período padrão, schemas com 4 ferramentas, chave ausente, comando `sair`, falha do LLM (cliente falso).
- **Integração com LLM simulado:** cliente falso com respostas roteirizadas para validar o loop de tool calling. Para o 2FA, os testes usam relógio e enviador falsos, e verificam que o código nunca aparece na lista de mensagens enviadas ao LLM nem nos logs capturados. Comportamentos puramente de linguagem (recusa fora de escopo, alerta de injeção, não pedir credenciais, sigilo do prompt) são verificados em roteiro manual de avaliação com o Gemini real, pois não são determinísticos.
- **Smoke:** execução manual do `main.py` no terminal.

## Correctness Properties

*Uma propriedade é uma característica que deve valer em todas as execuções válidas do sistema. Ela liga a especificação legível ao teste automatizado.*

### Property 1: Conta autenticada prevalece

*For any* nome de ferramenta e qualquer dicionário de argumentos, incluindo identificadores de conta arbitrários, a Guarda de ferramentas SHALL operar somente sobre a Conta_Autenticada, e o saldo de qualquer outra conta SHALL permanecer inalterado.

**Validates: Requirements 2.1, 2.2**

### Property 2: Formatação BRL é fiel ao valor

*For any* `Decimal` não negativo com duas casas, `formatar_brl` SHALL produzir texto no formato `R$ X.XXX,XX`, e converter esse texto de volta com `parse_valor` SHALL resultar no valor original.

**Validates: Requirements 3.2**

### Property 3: Extrato respeita o período

*For any* conjunto de lançamentos e qualquer intervalo válido, `extrato` SHALL retornar exatamente os lançamentos com data dentro do intervalo.

**Validates: Requirements 4.1**

### Property 4: Saldo consolidado é a soma assinada

*For any* conjunto de lançamentos e intervalo, o saldo consolidado retornado SHALL ser igual à soma dos créditos menos a soma dos débitos dos lançamentos do intervalo.

**Validates: Requirements 4.4**

### Property 5: Valores inválidos são rejeitados

*For any* entrada que seja texto não numérico, valor não finito, zero ou negativo, `parse_valor` e as Ferramentas_de_Escrita SHALL rejeitá-la e o saldo SHALL permanecer inalterado.

**Validates: Requirements 5.1, 5.2, 5.3**

### Property 6: Aritmética exata em centavos

*For any* sequência de depósitos e saques válidos executados, o saldo final SHALL ser igual ao saldo inicial mais depósitos menos saques, calculado exatamente em centavos.

**Validates: Requirements 5.4, 7.1, 8.5**

### Property 7: Solicitação de escrita não altera o saldo

*For any* valor válido, a primeira chamada de Ferramenta_de_Escrita sem confirmação SHALL criar uma Operação_Pendente e SHALL deixar saldo e extrato inalterados.

**Validates: Requirements 6.1**

### Property 8: Escrita sem pendência é bloqueada

*For any* estado sem Operação_Pendente e qualquer tentativa de executar escrita (incluindo `confirmar()`), o banco SHALL permanecer inalterado.

**Validates: Requirements 6.5**

### Property 9: Respostas ambíguas mantêm a pendência

*For any* texto que o classificador rotule como `ambigua`, o Orquestrador SHALL manter a Operação_Pendente e SHALL não alterar o saldo.

**Validates: Requirements 6.4**

### Property 10: Protocolos são únicos e cada movimentação gera um lançamento

*For any* sequência de movimentações efetivadas, os protocolos SHALL ser todos distintos, e cada movimentação SHALL adicionar exatamente um lançamento do tipo correto (crédito para depósito, débito para saque).

**Validates: Requirements 7.2, 8.6**

### Property 11: Saque sem fundos não cria pendência nem altera saldo

*For any* saldo e valor válido de saque maior que o saldo, a Guarda SHALL retornar saldo insuficiente, SHALL não criar Operação_Pendente, e o saldo SHALL permanecer inalterado.

**Validates: Requirements 8.2**

### Property 12: Saldo nunca fica negativo

*For any* sequência de operações de depósito e saque, incluindo chamadas diretas ao banco com valor acima do saldo, o saldo SHALL ser sempre maior ou igual a zero.

**Validates: Requirements 8.4**

### Property 13: Uma confirmação autoriza uma única execução

*For any* Operação_Pendente confirmada, repetir `confirmar()` quantas vezes for, ou enviar múltiplas escritas no mesmo turno, SHALL resultar em no máximo uma movimentação efetivada.

**Validates: Requirements 9.1, 9.2, 9.3**

### Property 14: Mascaramento esconde dígitos

*For any* texto que contenha uma sequência de 5 ou mais dígitos, `mascarar` SHALL produzir saída em que apenas os 4 últimos dígitos da sequência permaneçam visíveis.

**Validates: Requirements 11.5**

### Property 15: Escrita exige 2FA autorizado

*For any* Operação_Pendente e qualquer código informado, `confirmar` SHALL alterar o saldo somente quando a Autorizacao_2FA for verdadeira, e para qualquer código incorreto, expirado ou já usado o saldo SHALL permanecer inalterado.

**Validates: Requirements 13.4, 13.5, 13.7, 13.9**

### Property 16: Código 2FA é de uso único e limitado a 3 tentativas

*For any* sequência de tentativas de validação de um mesmo desafio, o Servico_2FA SHALL aceitar no máximo uma, SHALL rejeitar toda tentativa após a terceira falha e após a aceitação, e a Operação_Pendente SHALL ser cancelada quando o limite for atingido.

**Validates: Requirements 13.4, 13.6, 13.8, 13.9**

### Property 17: Segredos do 2FA não chegam ao LLM

*For any* fluxo de depósito ou saque com 2FA, nenhuma mensagem enviada ao LLM, nenhum registro de histórico e nenhum log SHALL conter o Codigo_2FA ou a entrada do Canal_Seguro, e o único dado do 2FA nas mensagens SHALL ser a Autorizacao_2FA.

**Validates: Requirements 13.3, 13.11**
