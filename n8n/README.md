# Versão n8n

Dois fluxos para importar no n8n:

- `workflows/agente-pdfs.json`: lê os e-mails, extrai os dados do PDF, confere e gera a planilha e os pedidos de aprovação (`.eml`).
- `workflows/aprovacao.json`: formulário em `http://localhost:5678/form/aprovar-documento` para aprovar ou recusar. Grava a resposta ao remetente como `.eml`.

Nada é enviado de verdade, fica tudo em `arquivos/saida/`.

## Quem lê o PDF

No nó Configuração, campo `provedor`:

- `ollama` (padrão): modelo local `qwen2.5:7b`, grátis. Pesa no PC enquanto roda (uns 5 GB de RAM), então o ideal é uma máquina separada.
- `claude`: API da Anthropic, paga por uso, mais precisa.
- `regras`: sem IA, só regex. Funciona com o layout dos PDFs de exemplo.

Se a IA falhar, cai nas regras e marca o documento para revisar. As conferências (CNPJ, boleto, soma, duplicidade, golpe) são sempre em código.

## Rodando

1. Ollama: instale e rode `ollama pull qwen2.5:7b`. Sem Ollama, use `provedor: regras`.
2. n8n, dentro desta pasta: `docker compose up -d`. Sem Docker dá para usar `npx n8n`, mas aí troque na Configuração a `pasta` para o caminho de `n8n/arquivos` e o `ollama_url` para `http://localhost:11434`.
3. Abra `http://localhost:5678` e importe os dois arquivos de `workflows/`.
4. Ative o fluxo de aprovação.
5. Rode o fluxo do agente. Ele lê os 7 e-mails de `arquivos/entrada/`.
6. Aprove ou recuse pelo formulário.

Com os exemplos: 3 documentos prontos para aprovar, 3 para revisar e 1 e-mail sem anexo ignorado. Rodar de novo não duplica.

E-mail de verdade: ative o nó "Quando chegar e-mail" com uma credencial IMAP de teste. Claude: crie a credencial Anthropic no nó "Perguntar ao Claude" e mude o `provedor`.

## Código

O código dos nós Code fica em `codigo/` e o `build.py` gera os JSON. Depois de mexer:

```bash
python n8n/build.py
node --test n8n/testes/*.test.js
```

Testado no n8n 1.123.
