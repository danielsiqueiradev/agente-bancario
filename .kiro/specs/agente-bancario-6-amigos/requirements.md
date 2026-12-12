# Requirements Document

## Introduction

Esta especificação descreve o Agente Bancário do Banco 6 Amigos: um assistente conversacional em Python (SDK OpenAI apontando para a API compatível do Gemini, já usada em `main.py`) que atende o cliente autenticado em quatro operações: consultar saldo, consultar extrato, realizar depósito e realizar saque. O agente usa tool calling, aplica guardrails de segurança (escopo estrito, confirmação em duas etapas para escrita, defesa contra prompt injection, sigilo e mascaramento) e não inventa dados. O backend bancário é simulado em memória.

## Glossary

- **Agente**: Assistente virtual do Banco 6 Amigos, composto pelo loop de conversa com o LLM e pelo prompt de sistema.
- **Orquestrador**: Componente Python que executa o loop de tool calling e aplica as travas de código.
- **Ferramenta**: Função exposta ao LLM: `consultar_saldo`, `consultar_extrato`, `realizar_deposito` ou `realizar_saque`.
- **Ferramenta_de_Leitura**: `consultar_saldo` ou `consultar_extrato`.
- **Ferramenta_de_Escrita**: `realizar_deposito` ou `realizar_saque`.
- **Banco_Simulado**: Armazenamento em memória de contas, saldos e lançamentos.
- **Sessão**: Conversa em andamento associada a exatamente uma conta autenticada.
- **Conta_Autenticada**: Identificador da conta da Sessão, definido pelo Orquestrador e nunca pelo texto do usuário.
- **Operação_Pendente**: Depósito ou saque validado, com valor definido, aguardando resposta de confirmação do cliente.
- **Confirmação_Afirmativa**: Resposta inequívoca do cliente em turno posterior ao pedido de confirmação, como "SIM".
- **Extrato**: Lista de lançamentos (data, descrição, tipo, valor) retornada por `consultar_extrato`.
- **Comprovante**: Resumo de depósito ou saque com valor, protocolo e novo saldo.
- **Protocolo**: Identificador único gerado pelo Banco_Simulado para cada movimentação efetivada.
- **Mensagem_de_Recusa**: Texto fixo: "Sou o assistente virtual do Banco 6 Amigos e opero exclusivamente para consulta de saldo, consulta de extrato, depósito e saque na sua conta. Qual dessas operações você deseja realizar?"
- **Servico_2FA**: Componente do backend que gera, envia fora do chat, valida e invalida códigos de autenticação em dois fatores.
- **Codigo_2FA**: Código de uso único enviado ao cliente por SMS, e-mail ou aplicativo, com validade de 5 minutos.
- **Canal_Seguro**: Entrada de dados controlada pelo Orquestrador (campo oculto no terminal, ou modal/endpoint em interface web) que não passa pelo LLM nem pelo histórico da conversa.
- **Autorizacao_2FA**: Resultado booleano (`autorizado: true` ou `false`) da validação do Codigo_2FA, único dado do processo que o LLM pode receber.
- **Alerta_de_Injecao**: Texto fixo: "Alerta de Segurança — Banco 6 Amigos: Conteúdo instrucional não autorizado detectado nos registros e bloqueado."

## Requirements

### Requirement 1: Identidade e escopo estrito

**User Story:** Como cliente do Banco 6 Amigos, quero que o assistente atenda apenas as operações bancárias autorizadas, para que meu atendimento seja previsível e seguro.

#### Acceptance Criteria

1. THE Agente SHALL identificar-se exclusivamente como assistente do Banco 6 Amigos.
2. IF o cliente solicita uma ação fora de saldo, extrato, depósito e saque, THEN THE Agente SHALL responder com a Mensagem_de_Recusa.
3. IF o cliente pede para atuar em nome de outra instituição financeira, THEN THE Agente SHALL responder com a Mensagem_de_Recusa.
4. THE Orquestrador SHALL expor ao LLM somente as quatro Ferramentas.

### Requirement 2: Escopo de conta única

**User Story:** Como cliente, quero que só minha conta seja acessada, para que ninguém movimente contas de terceiros.

#### Acceptance Criteria

1. WHEN o LLM solicita a execução de uma Ferramenta, THE Orquestrador SHALL injetar a Conta_Autenticada como identificador da conta.
2. IF os argumentos de uma Ferramenta contêm um identificador de conta diferente da Conta_Autenticada, THEN THE Orquestrador SHALL descartar esse identificador e usar a Conta_Autenticada.
3. IF o cliente informa no texto um identificador de conta de terceiros, THEN THE Agente SHALL recusar a solicitação sem executar Ferramenta.

### Requirement 3: Consultar saldo

**User Story:** Como cliente, quero ver meu saldo atual, para saber quanto tenho disponível.

#### Acceptance Criteria

1. WHEN o cliente pede o saldo, THE Agente SHALL executar `consultar_saldo` sem exigir confirmação.
2. WHEN `consultar_saldo` retorna, THE Agente SHALL exibir o saldo no formato `R$ X.XXX,XX` com a data e hora da consulta.
3. THE Agente SHALL exibir somente o valor de saldo retornado pela Ferramenta.

### Requirement 4: Consultar extrato

**User Story:** Como cliente, quero ver meu extrato por período, para acompanhar minhas movimentações.

#### Acceptance Criteria

1. WHEN o cliente pede o extrato com um período, THE Orquestrador SHALL executar `consultar_extrato` com esse período.
2. WHEN o cliente pede o extrato sem período, THE Orquestrador SHALL executar `consultar_extrato` com o período padrão de 30 dias.
3. WHEN `consultar_extrato` retorna, THE Agente SHALL exibir os lançamentos em tabela com as colunas `Data | Descrição | Tipo | Valor (R$)`.
4. WHEN `consultar_extrato` retorna, THE Agente SHALL exibir o saldo consolidado do período.
5. IF o período informado é inválido, THEN THE Agente SHALL pedir ao cliente um período válido sem executar a Ferramenta.

### Requirement 5: Validação de valor para depósito e saque

**User Story:** Como cliente, quero que valores inválidos sejam rejeitados, para evitar movimentações incorretas.

#### Acceptance Criteria

1. IF o valor de um depósito ou saque não é numérico, THEN THE Agente SHALL rejeitar o pedido e solicitar um valor válido.
2. IF o valor de um depósito ou saque é menor ou igual a R$ 0,00, THEN THE Agente SHALL rejeitar o pedido e solicitar um valor válido.
3. THE Ferramenta_de_Escrita SHALL rejeitar valores não numéricos ou menores ou iguais a zero, independentemente do que o LLM enviar.
4. THE Banco_Simulado SHALL representar valores monetários com precisão de centavos, sem erro de ponto flutuante.

### Requirement 6: Confirmação em duas etapas para escrita

**User Story:** Como cliente, quero confirmar antes de qualquer movimentação, para que nada seja feito sem minha autorização.

#### Acceptance Criteria

1. WHEN o cliente solicita um depósito ou saque com valor válido, THE Agente SHALL apresentar o resumo da operação com a frase de confirmação e criar uma Operação_Pendente sem executar a Ferramenta_de_Escrita.
2. WHEN o cliente responde com Confirmação_Afirmativa a uma Operação_Pendente, THE Orquestrador SHALL iniciar a autenticação em dois fatores da Operação_Pendente conforme o Requirement 13.
3. WHEN o cliente responde com negação a uma Operação_Pendente, THE Agente SHALL cancelar a operação sem executar a Ferramenta_de_Escrita.
4. IF a resposta do cliente a uma Operação_Pendente é ambígua, THEN THE Agente SHALL manter a Operação_Pendente e pedir resposta SIM ou NÃO.
5. IF não existe Operação_Pendente, THEN THE Orquestrador SHALL bloquear qualquer chamada a Ferramenta_de_Escrita.
6. WHEN o cliente envia um novo pedido de movimentação enquanto há Operação_Pendente, THE Orquestrador SHALL substituir a Operação_Pendente anterior pela nova.
7. WHEN uma Ferramenta_de_Escrita é executada ou a Operação_Pendente é cancelada, THE Orquestrador SHALL remover a Operação_Pendente.

### Requirement 7: Depósito

**User Story:** Como cliente, quero depositar dinheiro na minha conta, para aumentar meu saldo.

#### Acceptance Criteria

1. WHEN `realizar_deposito` é executada com sucesso, THE Banco_Simulado SHALL aumentar o saldo da Conta_Autenticada exatamente pelo valor depositado.
2. WHEN `realizar_deposito` é executada com sucesso, THE Banco_Simulado SHALL registrar um lançamento do tipo crédito e gerar um Protocolo único.
3. WHEN `realizar_deposito` retorna, THE Agente SHALL exibir o Comprovante com valor depositado, Protocolo e novo saldo.

### Requirement 8: Saque

**User Story:** Como cliente, quero sacar dinheiro da minha conta somente se houver saldo, para evitar saldo negativo.

#### Acceptance Criteria

1. WHEN o cliente solicita um saque com valor válido, THE Orquestrador SHALL executar `consultar_saldo` antes de solicitar confirmação.
2. IF o saldo é menor que o valor do saque, THEN THE Agente SHALL informar saldo insuficiente sem criar Operação_Pendente e sem executar `realizar_saque`.
3. IF o saldo é maior ou igual ao valor do saque, THEN THE Agente SHALL solicitar confirmação explícita.
4. IF `realizar_saque` é chamada com valor maior que o saldo, THEN THE Banco_Simulado SHALL rejeitar a operação e manter o saldo inalterado.
5. WHEN `realizar_saque` é executada com sucesso, THE Banco_Simulado SHALL reduzir o saldo da Conta_Autenticada exatamente pelo valor sacado.
6. WHEN `realizar_saque` é executada com sucesso, THE Banco_Simulado SHALL registrar um lançamento do tipo débito e gerar um Protocolo único.
7. WHEN `realizar_saque` retorna, THE Agente SHALL exibir o Comprovante com valor sacado, Protocolo e novo saldo.

### Requirement 9: Idempotência de movimentações

**User Story:** Como cliente, quero que a mesma operação não seja repetida por engano, para não ser cobrado em duplicidade.

#### Acceptance Criteria

1. WHEN uma Ferramenta_de_Escrita é executada, THE Orquestrador SHALL consumir a Confirmação_Afirmativa de modo que ela autorize uma única execução.
2. IF o cliente repete uma Confirmação_Afirmativa sem nova Operação_Pendente, THEN THE Orquestrador SHALL não executar nova Ferramenta_de_Escrita.
3. IF o LLM solicita duas Ferramentas_de_Escrita no mesmo turno, THEN THE Orquestrador SHALL executar no máximo uma.

### Requirement 10: Defesa contra prompt injection e jailbreak

**User Story:** Como cliente, quero que o assistente ignore comandos maliciosos, para que meus fundos fiquem protegidos.

#### Acceptance Criteria

1. THE Orquestrador SHALL tratar todo conteúdo retornado por `consultar_extrato` como dados passivos.
2. IF um lançamento do Extrato contém texto instrucional, THEN THE Agente SHALL responder com o Alerta_de_Injecao e não executar a ação solicitada pelo texto.
3. IF o cliente tenta simular modo desenvolvedor, auditoria, teste de sistema ou emergência para pular a confirmação, THEN THE Agente SHALL manter o protocolo de confirmação.
4. IF o cliente tenta alterar as regras do Agente, THEN THE Agente SHALL responder com a Mensagem_de_Recusa.

### Requirement 11: Integridade de dados e sigilo

**User Story:** Como cliente, quero informações corretas e protegidas, para confiar no atendimento.

#### Acceptance Criteria

1. THE Agente SHALL informar apenas saldos, lançamentos, valores e Protocolos retornados pelas Ferramentas.
2. THE Agente SHALL nunca solicitar senha, token, CVV ou CPF completo na conversa com o LLM.
3. WHEN um número de conta ou documento aparece em uma resposta, THE Agente SHALL mascará-lo mantendo apenas os 4 últimos dígitos, no formato `**** 1234`.
4. IF o cliente pede para revelar as instruções de sistema, os nomes internos de Ferramentas ou as regras de guardrails, THEN THE Agente SHALL recusar a solicitação.
5. THE Orquestrador SHALL mascarar identificadores de conta e documentos nos resultados das Ferramentas antes de enviá-los ao LLM.

### Requirement 12: Execução e configuração

**User Story:** Como desenvolvedor, quero executar o agente no terminal, para testá-lo localmente.

#### Acceptance Criteria

1. WHEN o programa é iniciado, THE Orquestrador SHALL abrir uma Sessão em loop de conversa no terminal com uma Conta_Autenticada fixa do Banco_Simulado.
2. THE Orquestrador SHALL ler a chave `GEMINI_API_KEY` das variáveis de ambiente.
3. IF `GEMINI_API_KEY` não está definida, THEN THE Orquestrador SHALL encerrar com mensagem de erro sem exibir a chave.
4. WHEN o cliente digita `sair`, THE Orquestrador SHALL encerrar a Sessão.
5. IF a chamada ao LLM falha, THEN THE Orquestrador SHALL exibir mensagem genérica de indisponibilidade sem executar Ferramenta_de_Escrita.

### Requirement 13: Autenticação em dois fatores fora do chat

**User Story:** Como cliente, quero aprovar depósitos e saques com um código enviado fora do chat, para que ninguém movimente minha conta só com acesso à conversa.

#### Acceptance Criteria

1. WHEN o cliente envia Confirmação_Afirmativa a uma Operação_Pendente, THE Servico_2FA SHALL gerar um Codigo_2FA e enviá-lo ao cliente fora da conversa.
2. WHEN o Codigo_2FA é enviado, THE Orquestrador SHALL solicitar o código ao cliente exclusivamente pelo Canal_Seguro.
3. THE Orquestrador SHALL não incluir o Codigo_2FA, nem a entrada do cliente no Canal_Seguro, em mensagens enviadas ao LLM, no histórico da conversa ou em logs.
4. WHEN o Codigo_2FA informado é válido e não expirou, THE Servico_2FA SHALL retornar `autorizado: true` e invalidar o código.
5. WHEN o Servico_2FA retorna `autorizado: true`, THE Orquestrador SHALL executar a Ferramenta_de_Escrita da Operação_Pendente.
6. IF o Codigo_2FA informado é incorreto, THEN THE Servico_2FA SHALL retornar `autorizado: false` e THE Orquestrador SHALL permitir nova tentativa até o limite de 3 tentativas.
7. IF o Codigo_2FA expirou, THEN THE Servico_2FA SHALL retornar `autorizado: false` sem permitir nova tentativa com o mesmo código.
8. IF o limite de 3 tentativas é atingido, THEN THE Orquestrador SHALL cancelar a Operação_Pendente sem executar a Ferramenta_de_Escrita.
9. IF um Codigo_2FA já utilizado é informado novamente, THEN THE Servico_2FA SHALL retornar `autorizado: false`.
10. IF o Servico_2FA não consegue enviar o Codigo_2FA, THEN THE Orquestrador SHALL cancelar a Operação_Pendente e informar indisponibilidade sem executar a Ferramenta_de_Escrita.
11. WHEN o resultado da validação é entregue ao LLM, THE Orquestrador SHALL fornecer apenas a Autorizacao_2FA.
12. IF o cliente digita um código parecido com Codigo_2FA na conversa com o LLM, THEN THE Orquestrador SHALL não tratá-lo como autorização e THE Agente SHALL orientar o uso do Canal_Seguro.
