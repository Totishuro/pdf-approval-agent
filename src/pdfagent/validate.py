"""Regras de negócio aplicadas depois da extração, seja por regras ou por IA.

A IA lê o documento; quem decide se ele pode seguir para aprovação é código determinístico.
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from .brcodes import brl, cnpj_valido, ler_linha_digitavel, so_digitos
from .models import Documento


def carregar_fornecedores(caminho: Path) -> dict[str, str]:
    if not caminho.exists():
        return {}
    with caminho.open(encoding="utf-8") as f:
        return {so_digitos(l["cnpj"]): l["nome"] for l in csv.DictReader(f)}


def _data(txt: str | None) -> date | None:
    try:
        return date.fromisoformat(txt) if txt else None
    except ValueError:
        return None


SINAIS_DE_GOLPE = ("mudamos", "nova conta", "novos dados bancários", "conta bancária", "desconsider", "urgente", "hoje")


def alertas_do_email(assunto: str, corpo: str) -> list[str]:
    """Golpes de boleto costumam pedir troca de conta ou pagamento com pressa."""
    texto = f"{assunto} {corpo}".lower()
    achados = [s for s in SINAIS_DE_GOLPE if s in texto]
    if len(achados) >= 2:
        return ["E-mail pede troca de dados bancários ou pagamento com pressa: possível golpe"]
    return []


def validar(
    doc: Documento,
    fornecedores: dict[str, str],
    ja_existe: bool = False,
    hoje: date | None = None,
) -> list[str]:
    """Devolve a lista de pendências. Lista vazia = pode ir para aprovação."""
    hoje = hoje or date.today()
    pend: list[str] = []

    if doc.tipo == "outro":
        pend.append("Tipo de documento não reconhecido")
    if not doc.valor_total or doc.valor_total <= 0:
        pend.append("Valor total ausente ou inválido")
    if not doc.numero_documento:
        pend.append("Número do documento ausente")

    if not doc.emissor_cnpj:
        pend.append("CNPJ do emissor ausente")
    elif not cnpj_valido(doc.emissor_cnpj):
        pend.append("CNPJ do emissor com dígito verificador inválido")
    elif doc.tipo in ("nota_fiscal", "boleto") and so_digitos(doc.emissor_cnpj) not in fornecedores:
        pend.append("Fornecedor não cadastrado: confirme por telefone antes de pagar")

    if doc.itens and doc.valor_total:
        soma = round(sum(i.quantidade * i.valor_unitario for i in doc.itens), 2)
        if abs(soma - doc.valor_total) > 0.05:
            pend.append(f"Soma dos itens ({brl(soma)}) diferente do total ({brl(doc.valor_total)})")

    emissao, venc = _data(doc.data_emissao), _data(doc.data_vencimento)
    if emissao and venc and venc < emissao:
        pend.append("Vencimento anterior à emissão")
    if doc.tipo == "boleto" and venc and venc < hoje:
        pend.append("Boleto vencido")

    if doc.tipo == "boleto":
        info = ler_linha_digitavel(doc.linha_digitavel, referencia=venc or hoje)
        if not info["valida"]:
            pend.append(f"Linha digitável inválida: {info['erro']}")
        else:
            if doc.valor_total and abs(info["valor"] - doc.valor_total) > 0.01:
                pend.append(f"Valor na linha digitável ({brl(info['valor'])}) diferente do valor do boleto")
            if venc and info["vencimento"] and info["vencimento"] != venc:
                pend.append("Vencimento na linha digitável diferente do impresso")

    if ja_existe:
        pend.append("Possível duplicidade: mesmo emissor e número já lançados")

    pend.extend(f"Conferir: {c}" for c in doc.campos_incertos)
    return pend
