# Agente de PDFs: e-mail → planilha → aprovação

[English version](README.en.md)

Agente em Python que lê os e-mails de contas a pagar e a receber, abre o PDF anexo (nota fiscal, pedido de compra ou boleto), extrai os dados com o Claude, confere tudo com regras de negócio, lança numa planilha e pede aprovação a uma pessoa antes de responder ao remetente.

É a rotina que muita equipe financeira ainda faz à mão: abrir o e-mail, baixar o PDF, digitar na planilha, conferir o CNPJ, encaminhar para o gestor aprovar e responder o fornecedor.

> Todos os dados são fictícios. As empresas não existem, os e-mails usam o domínio reservado `.example` e os CNPJs e linhas digitáveis foram gerados só para ter dígitos verificadores válidos.

## Como funciona

```mermaid
flowchart LR
    A[Caixa de entrada<br>.eml com PDF] --> B[Extração<br>Claude ou regras]
    B --> C[Validação<br>CNPJ, boleto, totais,<br>duplicidade, golpe]
    C --> D[(SQLite +<br>planilha Excel)]
    D --> E[Pedido de aprovação<br>ao gestor]
    E --> F{Painel<br>aprovar / recusar}
    F --> G[Resposta ao<br>remetente]
```

1. **Lê** arquivos `.eml` de uma pasta (formato padrão, exportável do Outlook ou Gmail) e separa os PDFs anexos. E-mail sem PDF é registrado e ignorado.
2. **Extrai** tipo, emissor, CNPJ, número, datas, valor, itens e linha digitável, de dois jeitos:
   - `--modo ia`: envia o PDF inteiro ao Claude (`claude-opus-5-5`) e recebe um JSON validado por um esquema Pydantic (saída estruturada). Lê também PDF escaneado e layouts novos.
   - `--modo regras`: lê o texto do PDF com expressões regulares. Grátis, offline e previsível.
   - `--modo auto` (padrão): usa a IA quando há credencial e, se a chamada falhar, cai para as regras sem perder o documento.
3. **Confere** com código, não com IA: dígitos do CNPJ, fornecedor cadastrado, soma dos itens contra o total, datas, linha digitável do boleto (dígitos, valor e vencimento codificados nela), duplicidade e sinais de golpe no texto do e-mail ("mudamos de conta", "pague hoje").
4. **Lança** em SQLite e numa planilha `lancamentos.xlsx` com abas Resumo, Lançamentos e Pendências.
5. **Pede aprovação**: grava um e-mail para o aprovador com o resumo e o que conferir.
6. **Responde** ao remetente só depois da decisão no painel, com a resposta encadeada ao e-mail original (`In-Reply-To`).

Nada é enviado de verdade: as mensagens ficam em `dados/saida/` como `.eml`. Ligar num SMTP ou na API do Gmail é trocar uma função (`mail.gravar_na_saida`).

## Rodando em 1 minuto

```bash
git clone https://github.com/Totishuro/pdf-approval-agent.git
cd pdf-approval-agent
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .

pdfagent processar --modo regras --limpar   # lê os 7 e-mails de exemplo
pdfagent listar                             # mostra o que foi lançado e as pendências
pdfagent painel                             # abre http://localhost:8000 para aprovar
```

Saída esperada:

```
6 documento(s) lançado(s), 3 para revisar, 0 repetido(s), 1 e-mail(s) sem PDF.

#1   Nota fiscal       Papelaria Horizonte Ltda         R$ 1.948,90  Aguardando aprovação
#2   Pedido de compra  Mercado Bom Preço Ltda           R$ 3.198,00  Aguardando aprovação
#3   Boleto            Limpeza Total Serviços Ltda      R$ 2.450,00  Aguardando aprovação
#4   Boleto            Limpeza Total Serviços           R$ 2.450,00  Revisar
       ! Fornecedor não cadastrado: confirme por telefone antes de pagar
       ! E-mail pede troca de dados bancários ou pagamento com pressa: possível golpe
#5   Nota fiscal       TechParts Componentes Ltda       R$ 3.810,00  Revisar
       ! Soma dos itens (R$ 3.180,00) diferente do total (R$ 3.810,00)
#6   Nota fiscal       Papelaria Horizonte Ltda         R$ 1.948,90  Revisar
       ! Possível duplicidade: mesmo emissor e número já lançados
```

Também dá para decidir pela linha de comando: `pdfagent aprovar 1` ou `pdfagent recusar 4 --motivo "CNPJ diferente do cadastro"`.

### Com IA

```bash
ant auth login            # ou: export ANTHROPIC_API_KEY=...
pdfagent processar --modo ia --limpar
```

Variáveis opcionais: `PDFAGENT_MODELO` (padrão `claude-opus-5-5`), `PDFAGENT_ESFORCO` (padrão `low`, suficiente para extração), `PDFAGENT_APROVADOR`, `PDFAGENT_REMETENTE` e `PDFAGENT_PAINEL`.

## Decisões de projeto

- **A IA lê, o código decide.** O modelo só transforma PDF em dados. Se um documento pode seguir é definido por regras testáveis, e nenhum pagamento ou resposta sai sem uma pessoa aprovar.
- **Saída estruturada.** O mesmo modelo Pydantic (`models.Documento`) é o esquema da resposta do Claude e o formato do extrator por regras, então o resto do fluxo não sabe quem extraiu.
- **O e-mail não é confiável.** As instruções dizem ao modelo para usar só o PDF e marcar pedidos estranhos; a validação procura sinais de golpe de boleto por conta própria.
- **Golpista não recebe resposta.** Recusar um documento marcado como possível golpe não gera e-mail ao remetente, para não confirmar que o endereço funciona.
- **Plano B.** Sem credencial, sem rede ou com recusa do modelo, o modo `auto` usa as regras e marca o documento para conferência.
- **Idempotente.** Cada PDF é identificado pelo hash: rodar de novo não duplica lançamentos.

## Estrutura

```
src/pdfagent/
  mail.py           leitura de .eml e caixa de saída
  extract_ai.py     extração com Claude (PDF + saída estruturada)
  extract_rules.py  extração por regras (pypdf + regex)
  validate.py       regras de negócio
  brcodes.py        CNPJ e linha digitável (módulos 10 e 11)
  store.py          SQLite
  export.py         planilha Excel
  agent.py          o fluxo completo e a decisão
  web.py            painel de aprovação (biblioteca padrão)
samples/            e-mails e PDFs fictícios + gerador
tests/              24 testes, sem chamar a API
```

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

Os testes de IA usam um cliente falso, então rodam sem chave e sem custo.

## Versão n8n (sem código e com IA grátis)

O mesmo fluxo também existe em n8n, em [`n8n/`](n8n/README.md): dois fluxos para importar, um formulário de aprovação e IA rodando no seu PC com o Ollama, sem conta e sem custo. O Claude fica como opção.

## Próximos passos

- Ler direto do Gmail ou do Outlook (Microsoft Graph) em vez de uma pasta.
- Enviar a resposta por SMTP depois da aprovação.
- Lançar no ERP por API em vez da planilha.

## Autor

Leonardo Alves · Analista de Negócios e especialista em automação · Belo Horizonte

Licença MIT.
