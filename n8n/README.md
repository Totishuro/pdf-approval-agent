# Versão n8n do agente de PDFs

O mesmo agente da versão Python, montado em dois fluxos do n8n que você importa e roda no seu próprio PC, de graça.

- **Agente de PDFs** (`workflows/agente-pdfs.json`): lê os e-mails, separa os anexos PDF, extrai os dados com uma IA, confere as regras, grava a planilha `lancamentos.xlsx` e um pedido de aprovação (`.eml`) para cada documento.
- **Aprovação de documentos** (`workflows/aprovacao.json`): um formulário em `http://localhost:5678/form/aprovar-documento`. Aprovar ou recusar atualiza a planilha e grava a resposta ao remetente como `.eml`.

Nada é enviado de verdade: os e-mails ficam como arquivos em `arquivos/saida/` para você revisar.

## Quem lê o PDF

Você escolhe no nó **Configuração**, campo `provedor`:

| provedor | Custo | Como funciona |
|---|---|---|
| `ollama` (padrão) | Grátis | Modelo de IA rodando no seu PC (`qwen2.5:7b`), sem conta e sem internet |
| `claude` | Pago por uso | API da Anthropic (`claude-opus-5-5`), lê o PDF direto, mais preciso |
| `regras` | Grátis | Sem IA: regras de texto que entendem o layout dos PDFs de exemplo |

Se a IA falhar ou estiver desligada, o fluxo cai sozinho no modo `regras` e marca o documento para revisão. Em todos os modos, quem decide é o código: CNPJ com dígito verificador, fornecedor cadastrado, soma dos itens, linha digitável do boleto, vencimento, duplicidade e sinais de golpe no e-mail.

## Rodando em 10 minutos

1. **Instale o Ollama** (https://ollama.com) e baixe o modelo:
   ```bash
   ollama pull qwen2.5:7b
   ```
   Precisa de uns 5 GB livres e 8 GB de RAM. Sem isso, use `provedor: regras`.

2. **Suba o n8n**, de um destes jeitos:
   - Docker (recomendado), dentro desta pasta `n8n/`:
     ```bash
     docker compose up -d
     ```
   - Sem Docker, com Node 20 ou mais novo:
     ```bash
     npx n8n
     ```
     Nesse caso, troque no nó **Configuração** a `pasta` para o caminho completo de `n8n/arquivos` e o `ollama_url` para `http://localhost:11434`.

3. Abra `http://localhost:5678`, crie o usuário local e importe os dois arquivos de `workflows/` (menu **...** > **Import from file**).

4. No fluxo **Aprovação de documentos**, ative o botão **Active** (ou **Publish**, conforme a versão).

5. No fluxo **Agente de PDFs**, clique em **Execute workflow**. Ele lê os 7 e-mails de exemplo em `arquivos/entrada/` e grava tudo em `arquivos/saida/`.

6. Abra `http://localhost:5678/form/aprovar-documento`, informe o número do lançamento e aprove ou recuse.

Resultado esperado com os exemplos: 3 documentos prontos para aprovar, 3 para revisar (soma errada, possível golpe e nota repetida) e 1 e-mail sem anexo ignorado. Rodar de novo não duplica nada.

## Usar com e-mail de verdade (opcional)

1. No nó **Quando chegar e-mail**, crie uma credencial IMAP com uma conta de teste (no Gmail, use uma senha de app).
2. Ative esse nó (botão direito > **Activate**) e ative o fluxo.

O fluxo continua sem enviar nada: as respostas ficam em `.eml` para revisar.

## Usar o Claude (opcional, pago)

1. Crie uma chave em https://console.anthropic.com.
2. No n8n, crie uma credencial **Anthropic** com essa chave e selecione-a no nó **Perguntar ao Claude**.
3. Na **Configuração**, mude `provedor` para `claude`.

## Para quem vai mexer no código

O código dos nós Code fica em `codigo/`, e `build.py` gera os dois JSON de `workflows/`. Depois de editar:

```bash
python n8n/build.py
node --test n8n/testes/*.test.js
```

Testado no n8n 1.123.
