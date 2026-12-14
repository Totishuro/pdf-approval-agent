"""Gera os fluxos do n8n (workflows/*.json) a partir do código em codigo/.

O código dos nós Code fica em arquivos .js separados para ser lido, revisado e testado
(npm test em testes/). Rode `python n8n/build.py` depois de mudar qualquer arquivo de codigo/.
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

AQUI = Path(__file__).parent
COD = AQUI / "codigo"
LIB = (COD / "lib.js").read_text(encoding="utf-8").split("// FIM-LIB")[0].rstrip()

CONFIG = {
    "provedor": "ollama",
    "ollama_url": "http://host.docker.internal:11434",
    "ollama_modelo": "qwen2.5:7b",
    "claude_modelo": "claude-opus-5-5",
    "pasta": "/home/node/.n8n-files",
    "aprovador": "aprovacao@empresa-demo.example",
    "remetente": "agente@empresa-demo.example",
    "url_aprovacao": "http://localhost:5678/form/aprovar-documento",
    "fornecedores": {
        "11222333000181": "Papelaria Horizonte Ltda",
        "45781236000140": "Limpeza Total Serviços Ltda",
        "90345612000109": "TechParts Componentes Ltda",
    },
}

PASTA = "{{ $('Configuração').first().json.pasta }}"


def _id(nome: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"pdf-approval-agent/{nome}"))


def codigo(arquivo: str, extra: dict[str, str] | None = None) -> str:
    corpo = (COD / arquivo).read_text(encoding="utf-8")
    for k, v in (extra or {}).items():
        corpo = corpo.replace(k, v)
    return f"{LIB}\n\n// ---------- {arquivo} ----------\n{corpo}"


def no(nome, tipo, versao, pos, params=None, **extra):
    n = {"parameters": params or {}, "id": _id(nome), "name": nome, "type": tipo, "typeVersion": versao, "position": list(pos)}
    n.update(extra)
    return n


def code(nome, arquivo, pos, **extra):
    return no(nome, "n8n-nodes-base.code", 2, pos, {"jsCode": codigo(arquivo, extra.pop("subst", None))}, **extra)


def nota(nome, texto, pos, largura=380, altura=220, cor=None):
    p = {"content": texto, "width": largura, "height": altura}
    if cor:
        p["color"] = cor
    return no(nome, "n8n-nodes-base.stickyNote", 1, pos, p)


def config(pos):
    return no("Configuração", "n8n-nodes-base.set", 3.4, pos, {
        "mode": "raw",
        "jsonOutput": json.dumps(CONFIG, ensure_ascii=False, indent=2),
        "includeOtherFields": True,
        "options": {},
    })


def ler_arquivo(nome, caminho, pos, **extra):
    return no(nome, "n8n-nodes-base.readWriteFile", 1, pos, {"fileSelector": caminho, "options": {}}, **extra)


def gravar(nome, caminho, pos):
    return no(nome, "n8n-nodes-base.readWriteFile", 1, pos, {"operation": "write", "fileName": caminho, "dataPropertyName": "data", "options": {}})


def abrir_json(pos):
    return no("Abrir JSON salvo", "n8n-nodes-base.extractFromFile", 1.1, pos, {"operation": "fromJson", "options": {}},
              executeOnce=True, alwaysOutputData=True, onError="continueRegularOutput")


def ler_salvos(pos):
    return ler_arquivo("Ler lançamentos salvos", f"={PASTA}/saida/lancamentos.json", pos,
                       executeOnce=True, alwaysOutputData=True, onError="continueRegularOutput")


def planilha(pos):
    x, y = pos
    return [
        code("Linhas da planilha", "linhas_planilha.js", (x, y)),
        no("Planilha Excel", "n8n-nodes-base.convertToFile", 1.1, (x + 220, y), {
            "operation": "xlsx", "options": {"fileName": "lancamentos.xlsx", "sheetName": "Lançamentos", "headerRow": True}}),
        gravar("Gravar planilha", f"={PASTA}/saida/lancamentos.xlsx", (x + 440, y)),
    ]


def ligar(*pares):
    con: dict = {}
    for origem, destino, *saida in pares:
        idx = saida[0] if saida else 0
        saidas = con.setdefault(origem, {"main": []})["main"]
        while len(saidas) <= idx:
            saidas.append([])
        saidas[idx].append({"node": destino, "type": "main", "index": 0})
    return con


def condicao(expr):
    return {
        "conditions": {
            "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
            "conditions": [{"id": _id(expr), "leftValue": expr, "rightValue": "",
                            "operator": {"type": "boolean", "operation": "true", "singleValue": True}}],
            "combinator": "and",
        },
        "looseTypeValidation": True,
        "options": {},
    }


def regra_switch(valor, rotulo):
    return {
        "conditions": {
            "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
            "conditions": [{"id": _id(rotulo), "leftValue": "={{ $('Configuração').first().json.provedor }}", "rightValue": valor,
                            "operator": {"type": "string", "operation": "equals"}}],
            "combinator": "and",
        },
        "renameOutput": True,
        "outputKey": rotulo,
    }


def agente() -> dict:
    exemplos = json.loads((AQUI / "arquivos" / "entrada" / "emails.json").read_text(encoding="utf-8"))
    nodes = [
        nota("Nota: como funciona", (
            "## Agente que lê PDFs de e-mail\n"
            "1. Recebe e-mails (IMAP) ou roda com os 7 exemplos fictícios.\n"
            "2. Lê o texto de cada PDF (nota fiscal, pedido, boleto).\n"
            "3. A IA extrai os dados em JSON. **Ollama roda grátis no seu PC**; o Claude é opcional.\n"
            "4. Código confere CNPJ, linha digitável, soma dos itens, duplicidade e sinais de golpe.\n"
            "5. Grava `lancamentos.xlsx` e um pedido de aprovação (.eml) por documento em `saida/`.\n\n"
            "Nada é pago nem respondido antes da aprovação no fluxo **Aprovação de documentos**."),
            (-480, -260), 520, 300),
        nota("Nota: configuração", (
            "### Configure aqui\n`provedor`: `ollama` (grátis), `claude` (pago, mais preciso) ou `regras` (sem IA).\n"
            "Se a IA falhar, o documento é lido por regras e marcado para conferência."),
            (60, -260), 380, 200, 4),
        no("Rodar com os exemplos", "n8n-nodes-base.manualTrigger", 1, (-460, 160)),
        no("Quando chegar e-mail", "n8n-nodes-base.emailReadImap", 2.1, (-460, 0),
           {"mailbox": "INBOX", "postProcessAction": "nothing", "format": "simple", "downloadAttachments": True, "options": {}},
           disabled=True),
        config((-220, 80)),
        no("Veio de e-mail?", "n8n-nodes-base.if", 2.2, (0, 80), condicao("={{ $json.subject !== undefined }}")),
        ler_arquivo("Ler PDFs de exemplo", f"={PASTA}/entrada/*.pdf", (220, 200)),
        code("Montar e-mails de exemplo", "montar_exemplos.js", (440, 200),
             subst={"__EXEMPLOS__": json.dumps(exemplos, ensure_ascii=False, indent=2)}),
        code("Separar anexos PDF", "separar_anexos.js", (660, 80)),
        no("Ler texto do PDF", "n8n-nodes-base.extractFromFile", 1.1, (880, 80),
           {"operation": "pdf", "binaryPropertyName": "pdf", "options": {"keepSource": "both"}}, onError="continueRegularOutput"),
        code("Preparar pedido à IA", "preparar_pedido.js", (1100, 80)),
        no("Qual leitor?", "n8n-nodes-base.switch", 3.2, (1320, 80), {
            "rules": {"values": [regra_switch("ollama", "Ollama (grátis)"), regra_switch("claude", "Claude")]},
            "options": {"fallbackOutput": "extra", "renameFallbackOutput": "Regras (sem IA)"},
        }),
        no("Perguntar ao Ollama", "n8n-nodes-base.httpRequest", 4.2, (1560, -80), {
            "method": "POST",
            "url": "={{ $('Configuração').first().json.ollama_url }}/api/chat",
            "sendBody": True, "specifyBody": "json", "jsonBody": "={{ JSON.stringify($json.pedido) }}",
            "options": {"timeout": 600000},
        }, onError="continueRegularOutput"),
        no("Perguntar ao Claude", "n8n-nodes-base.httpRequest", 4.2, (1560, 80), {
            "method": "POST",
            "url": "https://api.anthropic.com/v1/messages",
            "authentication": "predefinedCredentialType", "nodeCredentialType": "anthropicApi",
            "sendHeaders": True,
            "headerParameters": {"parameters": [
                {"name": "anthropic-version", "value": "2023-06-01"},
                {"name": "anthropic-beta", "value": "server-side-fallback-2026-07-01"},
            ]},
            "sendBody": True, "specifyBody": "json", "jsonBody": "={{ JSON.stringify($json.pedido) }}",
            "options": {"timeout": 600000},
        }, onError="continueRegularOutput"),
        code("Ler resposta e conferir", "conferir.js", (1800, 80)),
        ler_salvos((2020, 80)),
        abrir_json((2240, 80)),
        code("Juntar e numerar", "juntar.js", (2460, 80)),
        gravar("Gravar na pasta de saída", f"={PASTA}/saida/{{{{ $json.arquivo }}}}", (2700, 0)),
        *planilha((2700, 200)),
    ]
    con = ligar(
        ("Rodar com os exemplos", "Configuração"),
        ("Quando chegar e-mail", "Configuração"),
        ("Configuração", "Veio de e-mail?"),
        ("Veio de e-mail?", "Separar anexos PDF", 0),
        ("Veio de e-mail?", "Ler PDFs de exemplo", 1),
        ("Ler PDFs de exemplo", "Montar e-mails de exemplo"),
        ("Montar e-mails de exemplo", "Separar anexos PDF"),
        ("Separar anexos PDF", "Ler texto do PDF"),
        ("Ler texto do PDF", "Preparar pedido à IA"),
        ("Preparar pedido à IA", "Qual leitor?"),
        ("Qual leitor?", "Perguntar ao Ollama", 0),
        ("Qual leitor?", "Perguntar ao Claude", 1),
        ("Qual leitor?", "Ler resposta e conferir", 2),
        ("Perguntar ao Ollama", "Ler resposta e conferir"),
        ("Perguntar ao Claude", "Ler resposta e conferir"),
        ("Ler resposta e conferir", "Ler lançamentos salvos"),
        ("Ler lançamentos salvos", "Abrir JSON salvo"),
        ("Abrir JSON salvo", "Juntar e numerar"),
        ("Juntar e numerar", "Gravar na pasta de saída"),
        ("Juntar e numerar", "Linhas da planilha"),
        ("Linhas da planilha", "Planilha Excel"),
        ("Planilha Excel", "Gravar planilha"),
    )
    return fluxo("Agente de PDFs: e-mail, leitura e conferência", nodes, con)


def aprovacao() -> dict:
    nodes = [
        nota("Nota: aprovação", (
            "## Aprovação de documentos\nPublique (ative) este fluxo e abra o formulário em\n"
            "`http://localhost:5678/form/aprovar-documento`.\n\n"
            "Aprovar ou recusar atualiza `lancamentos.json` e a planilha, e grava a resposta ao remetente "
            "como .eml em `saida/`. Nada é enviado de verdade. Recusa de possível golpe não gera resposta."),
            (-480, -260), 520, 240),
        no("Formulário de aprovação", "n8n-nodes-base.formTrigger", 2.2, (-460, 80), {
            "formTitle": "Aprovar documento",
            "formDescription": "Use o número que veio no pedido de aprovação.",
            "formFields": {"values": [
                {"fieldLabel": "Número do lançamento", "fieldType": "number", "requiredField": True},
                {"fieldLabel": "Decisão", "fieldType": "dropdown", "requiredField": True,
                 "fieldOptions": {"values": [{"option": "Aprovar"}, {"option": "Recusar"}]}},
                {"fieldLabel": "Motivo da recusa", "fieldType": "textarea"},
            ]},
            "responseMode": "lastNode",
            "options": {"path": "aprovar-documento"},
        }, webhookId=_id("form-aprovar")),
        config((-220, 80)),
        ler_salvos((0, 80)),
        abrir_json((220, 80)),
        code("Registrar decisão", "registrar_decisao.js", (440, 80)),
        no("Deu certo?", "n8n-nodes-base.if", 2.2, (660, 80), condicao("={{ $json.ok }}")),
        gravar("Gravar na pasta de saída", f"={PASTA}/saida/{{{{ $json.arquivo }}}}", (900, -40)),
        *planilha((900, 120)),
        no("Resposta ao aprovador", "n8n-nodes-base.form", 1, (1600, 80), {
            "operation": "completion",
            "completionTitle": "Decisão registrada",
            "completionMessage": "={{ $('Registrar decisão').first().json.mensagem }}",
            "options": {},
        }, webhookId=_id("form-resposta")),
    ]
    con = ligar(
        ("Formulário de aprovação", "Configuração"),
        ("Configuração", "Ler lançamentos salvos"),
        ("Ler lançamentos salvos", "Abrir JSON salvo"),
        ("Abrir JSON salvo", "Registrar decisão"),
        ("Registrar decisão", "Deu certo?"),
        ("Deu certo?", "Gravar na pasta de saída", 0),
        ("Deu certo?", "Linhas da planilha", 0),
        ("Deu certo?", "Resposta ao aprovador", 1),
        ("Linhas da planilha", "Planilha Excel"),
        ("Planilha Excel", "Gravar planilha"),
        ("Gravar planilha", "Resposta ao aprovador"),
    )
    return fluxo("Aprovação de documentos", nodes, con)


def fluxo(nome, nodes, con):
    return {"name": nome, "nodes": nodes, "connections": con, "pinData": {}, "active": False,
            "settings": {"executionOrder": "v1"}, "id": re.sub(r"[^a-zA-Z0-9]", "", _id(nome))[:16], "tags": []}


if __name__ == "__main__":
    saida = AQUI / "workflows"
    saida.mkdir(exist_ok=True)
    for arquivo, wf in (("agente-pdfs.json", agente()), ("aprovacao.json", aprovacao())):
        (saida / arquivo).write_text(json.dumps(wf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("gerado", saida / arquivo)
