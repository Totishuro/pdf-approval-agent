"""Dígitos verificadores brasileiros: CNPJ e linha digitável de boleto bancário."""

from __future__ import annotations

import re
from datetime import date, timedelta

BASE_FATOR = date(1997, 10, 7)
# O fator de vencimento chegou a 9999 em 21/02/2025 e recomeçou em 1000 no dia seguinte.
REINICIO_FATOR = date(2025, 2, 22)


def so_digitos(texto: str | None) -> str:
    return re.sub(r"\D", "", texto or "")


def _dv_cnpj(base: str) -> str:
    for pesos in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
        resto = sum(int(d) * p for d, p in zip(base, pesos)) % 11
        base += "0" if resto < 2 else str(11 - resto)
    return base[-2:]


def cnpj_valido(cnpj: str | None) -> bool:
    c = so_digitos(cnpj)
    if len(c) != 14 or len(set(c)) == 1:
        return False
    return _dv_cnpj(c[:12]) == c[12:]


def gerar_cnpj(base12: str) -> str:
    """Completa 12 dígitos com os verificadores. Usado só para gerar dados de teste."""
    return base12 + _dv_cnpj(base12)


def formatar_cnpj(cnpj: str) -> str:
    c = so_digitos(cnpj)
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}" if len(c) == 14 else cnpj


def brl(valor: float | None) -> str:
    if valor is None:
        return "-"
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _mod10(numero: str) -> int:
    soma = 0
    for i, d in enumerate(reversed(numero)):
        p = int(d) * (2 if i % 2 == 0 else 1)
        soma += p // 10 + p % 10
    return (10 - soma % 10) % 10


def _mod11_barras(numero: str) -> int:
    soma, peso = 0, 2
    for d in reversed(numero):
        soma += int(d) * peso
        peso = 2 if peso == 9 else peso + 1
    dv = 11 - soma % 11
    return 1 if dv in (0, 10, 11) else dv


def fator_vencimento(venc: date) -> int:
    if venc >= REINICIO_FATOR:
        return 1000 + (venc - REINICIO_FATOR).days
    return (venc - BASE_FATOR).days


def data_do_fator(fator: int, referencia: date) -> date:
    """O fator é cíclico: escolhe a data do ciclo mais próximo da data de referência."""
    candidatas = [REINICIO_FATOR + timedelta(days=fator - 1000 + 9000 * k) for k in (-1, 0, 1)]
    candidatas.append(BASE_FATOR + timedelta(days=fator))
    return min(candidatas, key=lambda d: abs((d - referencia).days))


def gerar_linha_digitavel(banco: str, venc: date, valor: float, campo_livre: str) -> str:
    """Monta uma linha digitável válida (47 dígitos). Usado só para gerar dados de teste."""
    assert len(banco) == 3 and len(campo_livre) == 25
    fator = f"{fator_vencimento(venc):04d}"
    valor_str = f"{round(valor * 100):010d}"
    sem_dv = banco + "9" + fator + valor_str + campo_livre
    dv = _mod11_barras(sem_dv)
    barras = sem_dv[:4] + str(dv) + sem_dv[4:]
    c1 = barras[0:4] + barras[19:24]
    c2 = barras[24:34]
    c3 = barras[34:44]
    return c1 + str(_mod10(c1)) + c2 + str(_mod10(c2)) + c3 + str(_mod10(c3)) + barras[4] + barras[5:19]


def ler_linha_digitavel(linha: str | None, referencia: date | None = None) -> dict:
    """Confere a linha digitável e devolve o valor e o vencimento que ela carrega.

    Retorna {"valida": bool, "erro": str|None, "valor": float|None, "vencimento": date|None}.
    """
    d = so_digitos(linha)
    if len(d) != 47:
        return {"valida": False, "erro": "linha digitável não tem 47 dígitos", "valor": None, "vencimento": None}
    campos = [(d[0:9], d[9]), (d[10:20], d[20]), (d[21:31], d[31])]
    for n, (corpo, dv) in enumerate(campos, start=1):
        if _mod10(corpo) != int(dv):
            return {"valida": False, "erro": f"dígito do campo {n} não confere", "valor": None, "vencimento": None}
    barras = d[0:4] + d[32] + d[33:47] + d[4:9] + d[10:20] + d[21:31]
    if _mod11_barras(barras[:4] + barras[5:]) != int(barras[4]):
        return {"valida": False, "erro": "dígito geral do boleto não confere", "valor": None, "vencimento": None}
    fator = int(d[33:37])
    valor = int(d[37:47]) / 100
    venc = data_do_fator(fator, referencia or date.today()) if fator else None
    return {"valida": True, "erro": None, "valor": valor, "vencimento": venc}
