from datetime import date

from pdfagent.brcodes import (
    cnpj_valido, data_do_fator, fator_vencimento, gerar_cnpj, gerar_linha_digitavel, ler_linha_digitavel,
)


def test_cnpj():
    assert cnpj_valido("11.222.333/0001-81")
    assert not cnpj_valido("11.222.333/0001-80")
    assert not cnpj_valido("00000000000000")
    assert cnpj_valido(gerar_cnpj("457812360001"))


def test_linha_digitavel_ida_e_volta():
    linha = gerar_linha_digitavel("341", date(2027, 1, 15), 2450.00, "1" * 25)
    info = ler_linha_digitavel(linha, referencia=date(2026, 12, 14))
    assert info == {"valida": True, "erro": None, "valor": 2450.00, "vencimento": date(2027, 1, 15)}


def test_linha_digitavel_adulterada():
    linha = gerar_linha_digitavel("341", date(2027, 1, 15), 2450.00, "1" * 25)
    trocada = linha[:-5] + "99999"  # muda o valor sem recalcular o dígito geral
    assert not ler_linha_digitavel(trocada)["valida"]
    assert not ler_linha_digitavel("123")["valida"]


def test_fator_reinicia_em_2025():
    assert fator_vencimento(date(2025, 2, 21)) == 9999
    assert fator_vencimento(date(2025, 2, 22)) == 1000
    assert data_do_fator(1000, date(2025, 3, 1)) == date(2025, 2, 22)
