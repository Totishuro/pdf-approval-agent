"""Painel de aprovação: uma página local, sem dependências além da biblioteca padrão."""

from __future__ import annotations

import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from . import store
from .agent import Config, _brl, decidir
from .brcodes import formatar_cnpj
from .export import ROTULO_STATUS, ROTULO_TIPO

CSS = """
body{font-family:system-ui,sans-serif;margin:0;background:#f5f6f8;color:#1d2433}
header{background:#1d2433;color:#fff;padding:18px 28px}header h1{margin:0;font-size:20px}
header p{margin:4px 0 0;opacity:.75;font-size:14px}main{padding:24px 28px;max-width:1200px}
.cards{display:flex;gap:12px;margin-bottom:20px;flex-wrap:wrap}
.card{background:#fff;border-radius:10px;padding:14px 18px;min-width:180px;box-shadow:0 1px 2px #0001}
.card b{display:block;font-size:22px}.card span{font-size:13px;color:#5b6475}
table{width:100%;border-collapse:collapse;background:#fff;border-radius:10px;overflow:hidden;box-shadow:0 1px 2px #0001}
th,td{padding:10px 12px;text-align:left;font-size:14px;border-bottom:1px solid #eceef2;vertical-align:top}
th{background:#fafbfc;font-weight:600}.num{text-align:right;white-space:nowrap}
.tag{display:inline-block;padding:2px 8px;border-radius:99px;font-size:12px;font-weight:600}
.aguardando_aprovacao{background:#e8f0fe;color:#1a56c4}.revisar{background:#fff4d6;color:#8a5a00}
.aprovado{background:#e3f5e8;color:#1e7a3a}.recusado{background:#fde4e1;color:#a3261a}
ul{margin:6px 0 0;padding-left:18px;color:#8a5a00;font-size:13px}
form{display:flex;gap:6px;align-items:center;flex-wrap:wrap}input[type=text]{padding:6px;border:1px solid #ccd;border-radius:6px;width:160px}
button{padding:6px 12px;border:0;border-radius:6px;cursor:pointer;font-weight:600}
.ok{background:#1e7a3a;color:#fff}.no{background:#fff;color:#a3261a;border:1px solid #a3261a}
a{color:#1a56c4}.erro{background:#fde4e1;color:#a3261a;padding:10px 14px;border-radius:8px;margin-bottom:14px}
"""


def pagina(cfg: Config, erro: str = "") -> str:
    docs = store.Banco(cfg.banco).listar()
    e = html.escape
    cards = []
    for chave, rotulo in ROTULO_STATUS.items():
        sel = [d for d in docs if d["status"] == chave]
        total = sum(d["dados"].get("valor_total") or 0 for d in sel)
        cards.append(f'<div class="card"><span>{rotulo}</span><b>{len(sel)}</b><span>{_brl(total)}</span></div>')

    linhas = []
    for d in docs:
        x = d["dados"]
        pend = "".join(f"<li>{e(p)}</li>" for p in d["pendencias"])
        if d["status"] in (store.AGUARDANDO, store.REVISAR):
            acao = (
                f'<form method="post" action="/decidir/{d["id"]}">'
                f'<button class="ok" name="acao" value="aprovar">Aprovar</button>'
                f'<input type="text" name="motivo" placeholder="Motivo da recusa">'
                f'<button class="no" name="acao" value="recusar">Recusar</button></form>'
            )
        else:
            acao = e(d.get("motivo") or "") or "-"
        linhas.append(
            f'<tr id="doc-{d["id"]}"><td>{d["id"]}</td>'
            f'<td>{e(ROTULO_TIPO.get(x.get("tipo"), str(x.get("tipo"))))}<br><a href="/pdf/{d["id"]}" target="_blank">ver PDF</a></td>'
            f'<td><b>{e(x.get("emissor_nome") or "-")}</b><br><small>{e(formatar_cnpj(x.get("emissor_cnpj") or ""))}</small>'
            f'{f"<ul>{pend}</ul>" if pend else ""}</td>'
            f'<td>{e(x.get("numero_documento") or "-")}</td><td>{e(x.get("data_vencimento") or "-")}</td>'
            f'<td class="num">{_brl(x.get("valor_total"))}</td>'
            f'<td><span class="tag {d["status"]}">{ROTULO_STATUS.get(d["status"], d["status"])}</span><br><small>{e(d["modo"])}</small></td>'
            f"<td>{acao}</td></tr>"
        )
    vazio = '<tr><td colspan="8">Nenhum documento ainda. Rode <code>pdfagent processar</code>.</td></tr>'
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Agente de PDFs: aprovações</title><style>{CSS}</style></head><body>
<header><h1>Agente de PDFs: aprovações</h1><p>Notas, pedidos e boletos lidos dos e-mails. Nada segue sem a sua decisão.
· <a style="color:#9cf" href="/planilha">baixar planilha</a></p></header><main>
{f'<div class="erro">{e(erro)}</div>' if erro else ''}
<div class="cards">{''.join(cards)}</div>
<table><tr><th>#</th><th>Tipo</th><th>Emissor</th><th>Número</th><th>Vencimento</th><th class="num">Valor</th><th>Status</th><th>Decisão</th></tr>
{''.join(linhas) or vazio}</table></main></body></html>"""


def criar_handler(cfg: Config):
    class Handler(BaseHTTPRequestHandler):
        def _enviar(self, codigo: int, corpo: bytes, tipo: str, extra: dict | None = None):
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(corpo)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                return self._enviar(200, pagina(cfg).encode(), "text/html; charset=utf-8")
            if self.path.startswith("/pdf/"):
                doc = store.Banco(cfg.banco).obter(int(self.path.split("/")[-1] or 0)) if self.path.split("/")[-1].isdigit() else None
                if doc and Path(doc["arquivo_pdf"]).exists():
                    return self._enviar(200, Path(doc["arquivo_pdf"]).read_bytes(), "application/pdf")
            if self.path == "/planilha" and cfg.planilha.exists():
                return self._enviar(
                    200, cfg.planilha.read_bytes(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    {"Content-Disposition": 'attachment; filename="lancamentos.xlsx"'},
                )
            self._enviar(404, b"nao encontrado", "text/plain")

        def do_POST(self):
            partes = self.path.strip("/").split("/")
            if len(partes) != 2 or partes[0] != "decidir" or not partes[1].isdigit():
                return self._enviar(404, b"nao encontrado", "text/plain")
            tamanho = int(self.headers.get("Content-Length") or 0)
            form = parse_qs(self.rfile.read(tamanho).decode())
            acao = (form.get("acao") or [""])[0]
            motivo = (form.get("motivo") or [""])[0]
            try:
                decidir(cfg, int(partes[1]), aprovar=acao == "aprovar", motivo=motivo)
            except (KeyError, ValueError) as err:
                return self._enviar(400, pagina(cfg, str(err)).encode(), "text/html; charset=utf-8")
            self._enviar(303, b"", "text/plain", {"Location": f"/#doc-{partes[1]}"})

        def log_message(self, *args):  # silencia o log padrão
            pass

    return Handler


def servir(cfg: Config, porta: int = 8000) -> None:
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), criar_handler(cfg))
    print(f"Painel em http://localhost:{porta} (Ctrl+C para sair)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
