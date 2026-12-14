from pdfagent.extract_rules import extrair_por_regras
from pdfagent.mail import ler_eml

from .conftest import RAIZ

INBOX = RAIZ / "samples" / "inbox"


def doc(nome):
    e = ler_eml(INBOX / f"{nome}.eml")
    return extrair_por_regras(e.pdfs[0].conteudo, e.assunto, e.corpo)


def test_nota_fiscal():
    d = doc("01-nota-papelaria")
    assert d.tipo == "nota_fiscal"
    assert d.emissor_cnpj == "11222333000181"
    assert d.numero_documento == "4521"
    assert d.data_emissao == "2026-12-09" and d.data_vencimento == "2027-01-08"
    assert d.valor_total == 1948.90
    assert len(d.itens) == 3 and d.itens[0].quantidade == 40


def test_boleto():
    d = doc("03-boleto-limpeza")
    assert d.tipo == "boleto"
    assert d.valor_total == 2450.00
    assert len(d.linha_digitavel) == 47


def test_pedido():
    d = doc("02-pedido-mercado")
    assert d.tipo == "pedido_compra"
    assert d.emissor_nome == "Mercado Bom Preço Ltda"
    assert d.data_vencimento == "2027-01-20"


def test_email_sem_pdf():
    assert ler_eml(INBOX / "07-sem-anexo.eml").pdfs == []
