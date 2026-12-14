import threading
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer

from pdfagent.agent import processar
from pdfagent.web import criar_handler


def test_painel_aprova(cfg):
    processar(cfg, modo="regras")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), criar_handler(cfg))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    try:
        pagina = urllib.request.urlopen(base + "/").read().decode()
        assert "Papelaria Horizonte Ltda" in pagina and "possível golpe" in pagina
        assert urllib.request.urlopen(base + "/pdf/1").read().startswith(b"%PDF")
        dados = urllib.parse.urlencode({"acao": "aprovar"}).encode()
        urllib.request.urlopen(base + "/decidir/2", data=dados)
        assert "Aprovado" in urllib.request.urlopen(base + "/").read().decode()
        assert (cfg.saida / "002_resposta_aprovado.eml").exists()
    finally:
        srv.shutdown()
