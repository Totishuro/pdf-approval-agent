"""Extrator por regras: grátis, offline e determinístico.

Entende o layout dos PDFs de exemplo (rótulos como "CNPJ:", "Vencimento:").
Serve de linha de base e de plano B quando a IA não está disponível.
"""

from __future__ import annotations

import io
import re
from datetime import datetime

from pypdf import PdfReader

from .brcodes import so_digitos
from .models import Documento, Item


def texto_do_pdf(conteudo: bytes) -> str:
    leitor = PdfReader(io.BytesIO(conteudo))
    return "\n".join((p.extract_text() or "") for p in leitor.pages)


def _valor_br(texto: str) -> float | None:
    t = texto.strip().replace("R$", "").replace(" ", "")
    if not re.fullmatch(r"-?[\d.]*\d(,\d{1,2})?", t):
        return None
    return float(t.replace(".", "").replace(",", "."))


def _data_iso(texto: str) -> str | None:
    m = re.search(r"(\d{2})/(\d{2})/(\d{4})", texto)
    if not m:
        return None
    try:
        return datetime(int(m[3]), int(m[2]), int(m[1])).date().isoformat()
    except ValueError:
        return None


def _campo(texto: str, rotulos: str) -> str | None:
    m = re.search(rf"(?im)^\s*(?:{rotulos})\s*:\s*(.+?)\s*$", texto)
    return m[1] if m else None


def extrair_por_regras(conteudo_pdf: bytes, assunto: str = "", corpo: str = "") -> Documento:
    texto = texto_do_pdf(conteudo_pdf)
    cabecalho = texto[:400].upper()
    if "BOLETO" in cabecalho or "LINHA DIGIT" in cabecalho:
        tipo = "boleto"
    elif "NOTA FISCAL" in cabecalho:
        tipo = "nota_fiscal"
    elif "PEDIDO" in cabecalho:
        tipo = "pedido_compra"
    else:
        tipo = "outro"

    incertos: list[str] = []
    itens: list[Item] = []
    # Linhas de item: "<descrição> | <qtd> | <valor unitário> | <total>"
    for m in re.finditer(r"(?m)^\s*(.+?)\s*\|\s*([\d.,]+)\s*\|\s*([\d.,]+)\s*\|\s*([\d.,]+)\s*$", texto):
        qtd, unit = _valor_br(m[2]), _valor_br(m[3])
        if qtd is not None and unit is not None and not m[1].lower().startswith("descri"):
            itens.append(Item(descricao=m[1], quantidade=qtd, valor_unitario=unit))

    doc = Documento(
        tipo=tipo,
        emissor_nome=_campo(texto, "Emitente|Cedente|Beneficiário|Beneficiario|Cliente"),
        emissor_cnpj=so_digitos(_campo(texto, "CNPJ")) or None,
        numero_documento=_campo(texto, "Número|Numero|N[ºo°]|Nosso número|Nosso numero"),
        data_emissao=_data_iso(_campo(texto, "Emissão|Emissao|Data do documento|Data do pedido") or ""),
        data_vencimento=_data_iso(_campo(texto, "Vencimento|Entrega até|Entrega ate|Prazo de entrega") or ""),
        valor_total=_valor_br(_campo(texto, "Valor total|Valor do documento|Total") or ""),
        linha_digitavel=so_digitos(_campo(texto, "Linha digitável|Linha digitavel")) or None,
        itens=itens,
    )
    for nome in ("emissor_cnpj", "numero_documento", "valor_total"):
        if getattr(doc, nome) in (None, ""):
            incertos.append(nome)
    if not texto.strip():
        incertos.append("pdf sem texto (provavelmente escaneado): use o modo IA")
    doc.campos_incertos = incertos
    return doc
