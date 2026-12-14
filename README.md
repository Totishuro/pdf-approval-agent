# pdf-approval-agent

Agente que lê e-mails com nota fiscal, pedido ou boleto em PDF, tira os dados do PDF, confere, joga numa planilha e pede aprovação antes de responder o fornecedor.

Fiz porque é uma rotina que muita área financeira ainda faz na mão: abrir e-mail, baixar PDF, digitar na planilha, conferir CNPJ, mandar pro gestor aprovar e responder.

Os dados de exemplo são fictícios (empresas inventadas, domínio `.example`).

## Como funciona

1. Lê os `.eml` de uma pasta e separa os anexos PDF.
2. Extrai os dados com o Claude (`--modo ia`) ou com regex (`--modo regras`, grátis e offline). No `--modo auto`, se a IA falhar, cai para as regras.
3. Confere em código: dígito do CNPJ, fornecedor cadastrado, soma dos itens, linha digitável do boleto, nota repetida e e-mail com cara de golpe ("mudamos de conta, pague hoje").
4. Grava em SQLite e em `lancamentos.xlsx`.
5. Gera o pedido de aprovação e, depois da decisão no painel, a resposta ao remetente.

Nada é enviado de verdade, os e-mails ficam em `dados/saida/` como `.eml`.

A ideia principal: a IA só lê o PDF, quem decide se o documento segue é o código. E se o documento for marcado como possível golpe, a recusa não responde o remetente.

## Rodando

```bash
git clone https://github.com/Totishuro/pdf-approval-agent.git
cd pdf-approval-agent
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .

pdfagent processar --modo regras --limpar   # lê os 7 e-mails de exemplo
pdfagent listar
pdfagent painel                             # http://localhost:8000
```

Com os exemplos, ele lança 6 documentos e marca 3 para revisar: um boleto suspeito, uma nota com a soma errada e uma nota repetida.

Para usar a IA: `ant auth login` (ou `ANTHROPIC_API_KEY`) e depois `pdfagent processar --modo ia --limpar`.

## Versão n8n

Em [`n8n/`](n8n/README.md) tem o mesmo fluxo para importar no n8n, com formulário de aprovação. Por padrão usa um modelo local (Ollama), então roda sem custo.

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest -q
node --test n8n/testes/*.test.js
```

## Próximos passos

- Ler direto do Gmail ou Outlook em vez de uma pasta
- Enviar a resposta por SMTP depois da aprovação
- Lançar no ERP por API

Leonardo Alves · Belo Horizonte · Licença MIT
