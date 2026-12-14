"""Exporta o banco para uma planilha Excel com resumo, lançamentos e pendências."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from .brcodes import formatar_cnpj

ROTULO_TIPO = {"nota_fiscal": "Nota fiscal", "pedido_compra": "Pedido de compra", "boleto": "Boleto", "outro": "Outro"}
ROTULO_STATUS = {
    "aguardando_aprovacao": "Aguardando aprovação",
    "revisar": "Revisar",
    "aprovado": "Aprovado",
    "recusado": "Recusado",
}
COR_STATUS = {"revisar": "FFF2CC", "aprovado": "E2EFDA", "recusado": "F8CBAD"}


def exportar(documentos: list[dict], destino: Path) -> Path:
    wb = Workbook()
    resumo = wb.active
    resumo.title = "Resumo"
    lanc = wb.create_sheet("Lançamentos")
    pend = wb.create_sheet("Pendências")

    cab = ["ID", "Tipo", "Emissor", "CNPJ", "Número", "Emissão", "Vencimento", "Valor (R$)", "Status", "Modo", "Remetente", "Motivo"]
    lanc.append(cab)
    for d in documentos:
        x = d["dados"]
        lanc.append([
            d["id"], ROTULO_TIPO.get(x.get("tipo"), x.get("tipo")), x.get("emissor_nome"),
            formatar_cnpj(x.get("emissor_cnpj") or ""), x.get("numero_documento"), x.get("data_emissao"),
            x.get("data_vencimento"), x.get("valor_total"), ROTULO_STATUS.get(d["status"], d["status"]),
            d["modo"], d["remetente"], d.get("motivo") or "",
        ])
        cor = COR_STATUS.get(d["status"])
        if cor:
            for c in lanc[lanc.max_row]:
                c.fill = PatternFill("solid", start_color=cor)
        lanc.cell(lanc.max_row, 8).number_format = "#,##0.00"

    pend.append(["ID", "Emissor", "Pendência"])
    for d in documentos:
        for p in d["pendencias"]:
            pend.append([d["id"], d["dados"].get("emissor_nome"), p])

    resumo.append(["Status", "Documentos", "Valor (R$)"])
    for chave, rotulo in ROTULO_STATUS.items():
        docs = [d for d in documentos if d["status"] == chave]
        resumo.append([rotulo, len(docs), round(sum(d["dados"].get("valor_total") or 0 for d in docs), 2)])
        resumo.cell(resumo.max_row, 3).number_format = "#,##0.00"

    for ws in (resumo, lanc, pend):
        for c in ws[1]:
            c.font = Font(bold=True)
        ws.freeze_panes = "A2"
        for i, col in enumerate(ws.columns, start=1):
            largura = max(len(str(c.value or "")) for c in col)
            ws.column_dimensions[get_column_letter(i)].width = min(max(10, largura + 2), 60)
    lanc.auto_filter.ref = lanc.dimensions

    destino.parent.mkdir(parents=True, exist_ok=True)
    wb.save(destino)
    return destino
