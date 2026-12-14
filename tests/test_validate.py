from datetime import date

from pdfagent.models import Documento, Item
from pdfagent.validate import alertas_do_email, validar

FORN = {"11222333000181": "Papelaria Horizonte Ltda"}
HOJE = date(2026, 12, 14)


def nota(**extra):
    base = dict(tipo="nota_fiscal", emissor_cnpj="11222333000181", numero_documento="1", data_emissao="2026-12-01",
                data_vencimento="2027-01-01", valor_total=100.0, itens=[Item(descricao="x", quantidade=2, valor_unitario=50)])
    base.update(extra)
    return Documento(**base)


def test_nota_ok():
    assert validar(nota(), FORN, hoje=HOJE) == []


def test_total_divergente():
    assert any("Soma dos itens" in p for p in validar(nota(valor_total=120.0), FORN, hoje=HOJE))


def test_fornecedor_desconhecido_e_cnpj_invalido():
    assert any("não cadastrado" in p for p in validar(nota(emissor_cnpj="45781236000140"), FORN, hoje=HOJE))
    assert any("dígito verificador" in p for p in validar(nota(emissor_cnpj="11222333000180"), FORN, hoje=HOJE))


def test_datas_e_duplicidade():
    pend = validar(nota(data_vencimento="2026-11-01"), FORN, ja_existe=True, hoje=HOJE)
    assert any("anterior à emissão" in p for p in pend)
    assert any("duplicidade" in p for p in pend)


def test_campos_incertos_viram_pendencia():
    assert validar(nota(campos_incertos=["valor_total"]), FORN, hoje=HOJE) == ["Conferir: valor_total"]


def test_sinais_de_golpe():
    assert alertas_do_email("URGENTE", "Mudamos de conta bancária")
    assert alertas_do_email("Nota fiscal", "Segue a nota de dezembro.") == []
