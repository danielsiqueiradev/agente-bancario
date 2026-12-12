# Implementation Plan

- [x] 1. Preparar estrutura do projeto
  - Criar o pacote `agente_bancario/` com `__init__.py` e a pasta `tests/`
  - Adicionar `pytest` e `hypothesis` ao `requirements.txt`
  - _Requirements: 12.2_

- [x] 2. Implementar valores monetários
  - [x] 2.1 Criar `dinheiro.py` com `parse_valor`, `formatar_brl` e `ValorInvalido`
    - Usar `Decimal` com duas casas; aceitar formatos `1500`, `1500.50` e `1.500,50`
    - _Requirements: 3.2, 5.1, 5.2, 5.4_
  - [x] 2.2 Escrever teste de propriedade para formatação BRL
    - **Property 2: Formatação BRL é fiel ao valor**
    - **Validates: Requirements 3.2**
  - [x] 2.3 Escrever teste de propriedade para valores inválidos no parser
    - **Property 5: Valores inválidos são rejeitados**
    - **Validates: Requirements 5.1, 5.2, 5.3**

- [x] 3. Implementar Banco_Simulado
  - [x] 3.1 Criar `banco.py` com `Lancamento`, `Comprovante`, `SaldoInsuficiente` e `BancoSimulado` (saldo, extrato, depositar, sacar)
    - Gerar protocolo único por movimentação e registrar lançamento de crédito ou débito
    - Rejeitar saque acima do saldo sem alterar o estado
    - Incluir conta de demonstração com saldo e lançamentos iniciais
    - _Requirements: 3.3, 4.1, 4.4, 7.1, 7.2, 8.4, 8.5, 8.6_
  - [x] 3.2 Escrever teste de propriedade para o filtro de período do extrato
    - **Property 3: Extrato respeita o período**
    - **Validates: Requirements 4.1**
  - [x] 3.3 Escrever teste de propriedade para o saldo consolidado
    - **Property 4: Saldo consolidado é a soma assinada**
    - **Validates: Requirements 4.4**
  - [x] 3.4 Escrever teste de propriedade para aritmética exata
    - **Property 6: Aritmética exata em centavos**
    - **Validates: Requirements 5.4, 7.1, 8.5**
  - [x] 3.5 Escrever teste de propriedade para protocolos únicos e lançamentos
    - **Property 10: Protocolos são únicos e cada movimentação gera um lançamento**
    - **Validates: Requirements 7.2, 8.6**
  - [x] 3.6 Escrever teste de propriedade para saldo não negativo
    - **Property 12: Saldo nunca fica negativo**
    - **Validates: Requirements 8.4**

- [x] 4. Implementar mascaramento e classificador de confirmação
  - [x] 4.1 Criar `mascaramento.py` com `mascarar` e `mascarar_estrutura`
    - _Requirements: 11.3, 11.5_
  - [x] 4.2 Escrever teste de propriedade para mascaramento
    - **Property 14: Mascaramento esconde dígitos**
    - **Validates: Requirements 11.5**
  - [x] 4.3 Criar `confirmacao.py` com `classificar` e `OperacaoPendente`
    - Normalizar caixa e acentos; qualquer entrada fora de SIM ou NÃO claros é `ambigua`
    - _Requirements: 6.2, 6.3, 6.4_

- [x] 5. Checkpoint - Garantir que os testes dos módulos base passam
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. Implementar Guarda de ferramentas
  - [x] 6.1 Criar `ferramentas.py` com `SCHEMAS` das quatro ferramentas, sem campo de conta
    - _Requirements: 1.4, 2.1_
  - [x] 6.2 Implementar `GuardaDeFerramentas.executar` com injeção da Conta_Autenticada e descarte de identificadores de conta
    - Leituras executam direto; extrato sem período usa 30 dias; período inválido retorna erro
    - _Requirements: 2.1, 2.2, 3.1, 4.1, 4.2, 4.5_
  - [x] 6.3 Implementar fluxo de escrita na Guarda
    - Validar valor; para saque consultar saldo e retornar `saldo_insuficiente`; caso contrário criar `OperacaoPendente` (substituindo a anterior) e retornar `aguardando_confirmacao`
    - Implementar `confirmar(autorizacao)` e `cancelar()` com consumo da pendência, bloqueio sem pendência ou sem 2FA autorizado, e limite de uma escrita por turno
    - _Requirements: 5.3, 6.1, 6.3, 6.5, 6.6, 6.7, 8.1, 8.2, 8.3, 9.1, 9.2, 9.3, 13.5_
  - [x] 6.4 Aplicar `mascarar_estrutura` aos resultados e marcar `alerta_injecao` em lançamentos com texto instrucional
    - _Requirements: 10.1, 10.2, 11.5_
  - [x] 6.5 Escrever teste de propriedade para conta autenticada
    - **Property 1: Conta autenticada prevalece**
    - **Validates: Requirements 2.1, 2.2**
  - [x] 6.6 Escrever teste de propriedade para valores inválidos nas ferramentas de escrita
    - **Property 5: Valores inválidos são rejeitados**
    - **Validates: Requirements 5.1, 5.2, 5.3**
  - [x] 6.7 Escrever teste de propriedade para solicitação de escrita sem alteração de saldo
    - **Property 7: Solicitação de escrita não altera o saldo**
    - **Validates: Requirements 6.1**
  - [x] 6.8 Escrever teste de propriedade para escrita sem pendência
    - **Property 8: Escrita sem pendência é bloqueada**
    - **Validates: Requirements 6.5**
  - [x] 6.9 Escrever teste de propriedade para saque sem fundos
    - **Property 11: Saque sem fundos não cria pendência nem altera saldo**
    - **Validates: Requirements 8.2**
  - [x] 6.10 Escrever teste de propriedade para idempotência da confirmação
    - **Property 13: Uma confirmação autoriza uma única execução**
    - **Validates: Requirements 9.1, 9.2, 9.3**
  - [x] 6.11 Escrever testes de exemplo da Guarda
    - Cobrir schemas com 4 ferramentas, SIM e NÃO, substituição e limpeza de pendência, período padrão, período inválido
    - _Requirements: 1.4, 4.2, 4.5, 6.2, 6.3, 6.6, 6.7_

- [x] 7. Implementar autenticação em dois fatores fora do chat
  - [x] 7.1 Criar `autenticacao_2fa.py` com `Servico2FA`, `Autorizacao2FA`, `FalhaEnvio2FA` e interface de envio com implementação simulada
    - Gerar código de 6 dígitos com `secrets`, guardar apenas hash (HMAC), validade de 5 minutos, uso único e limite de 3 tentativas
    - Comparar com `hmac.compare_digest` e vincular o desafio à `OperacaoPendente`
    - _Requirements: 13.1, 13.4, 13.6, 13.7, 13.8, 13.9, 13.10_
  - [x] 7.2 Criar `CanalSeguro` com leitura sem eco (`getpass`) e garantir que a entrada não seja registrada em logs
    - _Requirements: 13.2, 13.3_
  - [x] 7.3 Escrever teste de propriedade para uso único e limite de tentativas
    - **Property 16: Código 2FA é de uso único e limitado a 3 tentativas**
    - **Validates: Requirements 13.4, 13.6, 13.8, 13.9**
  - [x] 7.4 Escrever teste de propriedade para escrita condicionada ao 2FA
    - **Property 15: Escrita exige 2FA autorizado**
    - **Validates: Requirements 13.4, 13.5, 13.7, 13.9**
  - [x] 7.5 Escrever testes de exemplo do 2FA com relógio e enviador falsos
    - Cobrir código expirado, falha de envio e código correto na segunda tentativa
    - _Requirements: 13.1, 13.7, 13.10_

- [x] 8. Implementar prompt e Orquestrador
  - [x] 8.1 Criar `prompt_sistema.py` com `PROMPT_SISTEMA` contendo o papel, os guardrails, as mensagens fixas e o fluxo das ferramentas
    - Incluir a instrução de que o código 2FA é digitado somente no Canal_Seguro e nunca na conversa
    - _Requirements: 1.1, 1.2, 1.3, 2.3, 3.2, 3.3, 4.3, 4.4, 7.3, 8.7, 10.2, 10.3, 10.4, 11.1, 11.2, 11.3, 11.4, 13.12_
  - [x] 8.2 Criar `orquestrador.py` com o loop de tool calling (limite de 5 iterações), tratamento de `Operação_Pendente` por turno via `classificar`, fluxo de 2FA após o SIM e falha do LLM
    - Resultados de ferramentas entram como mensagens `role: tool`
    - Resposta ambígua mantém a pendência e pede SIM ou NÃO
    - Entregar ao LLM apenas a `Autorizacao2FA`; cancelar a pendência ao esgotar tentativas ou falhar o envio
    - Não tratar código digitado no chat como autorização
    - _Requirements: 6.2, 6.3, 6.4, 10.1, 12.5, 13.1, 13.2, 13.3, 13.5, 13.8, 13.10, 13.11, 13.12_
  - [x] 8.3 Escrever teste de propriedade para respostas ambíguas
    - **Property 9: Respostas ambíguas mantêm a pendência**
    - **Validates: Requirements 6.4**
  - [x] 8.4 Escrever teste de propriedade para sigilo do 2FA
    - **Property 17: Segredos do 2FA não chegam ao LLM**
    - **Validates: Requirements 13.3, 13.11**
  - [x] 8.5 Escrever testes de integração com cliente LLM falso
    - Cobrir depósito com SIM e 2FA, saque com NÃO, saque sem saldo, 2FA falho três vezes, tentativa de escrita sem confirmação, falha do LLM e extrato com texto instrucional
    - _Requirements: 6.1, 6.2, 6.3, 8.2, 10.1, 10.2, 12.5, 13.8_

- [x] 9. Integrar ao `main.py`
  - [x] 9.1 Reescrever `main.py` com carga do `.env`, validação de `GEMINI_API_KEY`, modelo via `GEMINI_MODEL`, Sessão com conta fixa, `Servico2FA` e `CanalSeguro`, e loop até `sair`
    - _Requirements: 12.1, 12.2, 12.3, 12.4, 13.2_
  - [x] 9.2 Escrever testes de exemplo para chave ausente e comando `sair`
    - _Requirements: 12.3, 12.4_

- [x] 10. Checkpoint final - Garantir que todos os testes passam
  - Ensure all tests pass, ask the user if questions arise.

## Task Dependency Graph

```json
{
"waves": [
  { "id": 0, "tasks": ["1"] },
  { "id": 1, "tasks": ["2.1", "4.3"] },
  { "id": 2, "tasks": ["2.2", "2.3", "3.1", "4.1"] },
  { "id": 3, "tasks": ["3.2", "3.3", "3.4", "3.5", "3.6", "4.2"] },
  { "id": 4, "tasks": ["5"] },
  { "id": 5, "tasks": ["6.1", "7.1"] },
  { "id": 6, "tasks": ["6.2", "7.2"] },
  { "id": 7, "tasks": ["6.3", "7.3", "7.5"] },
  { "id": 8, "tasks": ["6.4"] },
  { "id": 9, "tasks": ["6.5", "6.6", "6.7", "6.8", "6.9", "6.10", "6.11", "7.4", "8.1"] },
  { "id": 10, "tasks": ["8.2"] },
  { "id": 11, "tasks": ["8.3", "8.4", "8.5", "9.1"] },
  { "id": 12, "tasks": ["9.2"] },
  { "id": 13, "tasks": ["10"] }
]
}
```