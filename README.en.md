# PDF approval agent: email → spreadsheet → approval

[Versão em português](README.md)

A Python agent for accounts payable and receivable inboxes. It opens the PDF attached to each email (Brazilian invoice, purchase order or *boleto* bank slip), extracts the data with Claude, checks it against business rules, records it in a spreadsheet and asks a person to approve before replying to the sender.

It automates a routine many finance teams still do by hand: open the email, download the PDF, type it into a spreadsheet, check the tax ID, forward it to a manager and reply to the supplier.

> All data is fictitious. The companies don't exist, emails use the reserved `.example` domain, and the CNPJs (Brazilian company IDs) and boleto codes were generated only so their check digits are valid.

## How it works

```mermaid
flowchart LR
    A[Inbox<br>.eml with PDF] --> B[Extraction<br>Claude or rules]
    B --> C[Validation<br>tax ID, boleto, totals,<br>duplicates, scams]
    C --> D[(SQLite +<br>Excel sheet)]
    D --> E[Approval request<br>to manager]
    E --> F{Dashboard<br>approve / reject}
    F --> G[Reply to<br>sender]
```

1. **Reads** `.eml` files from a folder and pulls out the PDF attachments. Emails without a PDF are logged and skipped.
2. **Extracts** type, issuer, CNPJ, number, dates, amount, line items and boleto code:
   - `--modo ia`: sends the whole PDF to Claude (`claude-opus-5-5`) and gets JSON validated against a Pydantic schema (structured outputs). Works with scanned PDFs and unseen layouts.
   - `--modo regras`: regex over the PDF text. Free, offline, deterministic.
   - `--modo auto` (default): AI when credentials exist, rules as a fallback without losing the document.
3. **Checks** with code, not AI: CNPJ check digits, known supplier list, line items vs. total, dates, the boleto code (check digits plus the amount and due date encoded in it), duplicates, and scam signals in the email text ("we changed banks", "pay today").
4. **Records** to SQLite and `lancamentos.xlsx` (Summary, Entries and Issues sheets).
5. **Requests approval** by writing an email to the approver with a summary and what to check.
6. **Replies** to the sender only after a decision on the dashboard, threaded to the original email.

Nothing is actually sent: messages land in `dados/saida/` as `.eml` files. Plugging in SMTP or the Gmail API means swapping one function (`mail.gravar_na_saida`).

## Quick start

```bash
git clone https://github.com/Totishuro/pdf-approval-agent.git
cd pdf-approval-agent
python -m venv .venv && source .venv/bin/activate
pip install -e .

pdfagent processar --modo regras --limpar   # process the 7 sample emails
pdfagent listar                             # list entries and issues
pdfagent painel                             # dashboard at http://localhost:8000
```

With AI: `ant auth login` (or set `ANTHROPIC_API_KEY`), then `pdfagent processar --modo ia --limpar`.

## Design choices

- **AI reads, code decides.** The model only turns PDFs into data. Whether a document moves on is decided by tested rules, and nothing is paid or answered without human approval.
- **One schema.** The same Pydantic model is Claude's output schema and the rules extractor's output, so the rest of the pipeline doesn't care who extracted.
- **Email text is untrusted.** The model is told to rely on the PDF only and flag odd requests; validation looks for boleto-scam signals on its own, and rejecting a suspected scam sends no reply.
- **Fallback.** No credentials, no network or a model refusal: `auto` mode uses the rules and flags the document for review.
- **Idempotent.** PDFs are keyed by hash, so re-running never duplicates entries.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q   # 24 tests, AI calls mocked
```

## n8n version

The same pipeline also ships as two importable n8n workflows in [`n8n/`](n8n/README.md), with an approval form and a free local model (Ollama) by default; Claude is optional.

## Author

Leonardo Alves · Business Analyst and automation specialist · Belo Horizonte, Brazil

MIT License.
