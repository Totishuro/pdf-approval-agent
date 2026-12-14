from types import SimpleNamespace

import pytest

from pdfagent import extract_ai
from pdfagent.agent import extrair
from pdfagent.extract_ai import ErroIA, extrair_com_ia
from pdfagent.mail import Email
from pdfagent.models import Documento


class ClienteFalso:
    """Imita client.beta.messages.parse sem chamar a API."""

    def __init__(self, resposta=None, erro=None):
        self.chamadas = []
        self.resposta, self.erro = resposta, erro
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _parse(self, **kwargs):
        self.chamadas.append(kwargs)
        if self.erro:
            raise self.erro
        return self.resposta


DOC = Documento(tipo="boleto", emissor_cnpj="45781236000140", numero_documento="9", valor_total=10.0)
EMAIL = Email(arquivo="x.eml", message_id="<x>", remetente="a@b.example", assunto="Boleto", corpo="segue", data="")


def test_envia_pdf_com_esquema_e_reserva():
    cli = ClienteFalso(SimpleNamespace(stop_reason="end_turn", parsed_output=DOC))
    assert extrair_com_ia(b"%PDF-1.4 teste", "Boleto", "segue", client=cli) == DOC
    req = cli.chamadas[0]
    assert req["model"] == "claude-opus-5-5"
    assert req["output_format"] is Documento
    assert req["fallbacks"] == "default"
    assert req["messages"][0]["content"][0]["type"] == "document"


def test_recusa_vira_erro():
    cli = ClienteFalso(SimpleNamespace(stop_reason="refusal", parsed_output=None))
    with pytest.raises(ErroIA):
        extrair_com_ia(b"%PDF", client=cli)


def test_modo_auto_cai_para_regras(monkeypatch):
    def falha(*a, **k):
        raise ErroIA("sem conexão")

    monkeypatch.setattr("pdfagent.agent.extrair_com_ia", falha)
    from pdfagent.mail import ler_eml
    from .conftest import RAIZ

    e = ler_eml(RAIZ / "samples" / "inbox" / "03-boleto-limpeza.eml")
    doc, modo = extrair(e.pdfs[0].conteudo, e, "auto", client=object())
    assert modo == "regras" and doc.valor_total == 2450.00
    assert any("IA indisponível" in c for c in doc.campos_incertos)
    with pytest.raises(ErroIA):
        extrair(e.pdfs[0].conteudo, e, "ia", client=object())


def test_sem_credencial_usa_regras(monkeypatch):
    for var in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    assert not extract_ai.ia_disponivel()
