"""Gera a caixa de entrada de demonstração: e-mails .eml com PDFs anexos.

Tudo aqui é fictício: empresas inventadas, domínios reservados (.example) e
CNPJs/linhas digitáveis montados só para ter dígitos verificadores válidos.

Uso: python samples/make_samples.py   (precisa de fpdf2: pip install fpdf2)
"""

from __future__ import annotations

import csv
import sys
from datetime import date
from email.message import EmailMessage
from email.utils import format_datetime
from datetime import datetime, timezone, timedelta
from pathlib import Path

from fpdf import FPDF

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ.parent / "src"))
from pdfagent.brcodes import formatar_cnpj, gerar_cnpj, gerar_linha_digitavel  # noqa: E402

DESTINO = "contas@empresa-demo.example"
BRT = timezone(timedelta(hours=-3))

PAPELARIA = ("Papelaria Horizonte Ltda", gerar_cnpj("112223330001"))
LIMPEZA = ("Limpeza Total Serviços Ltda", gerar_cnpj("457812360001"))
TECH = ("TechParts Componentes Ltda", gerar_cnpj("903456120001"))
GOLPE = ("Limpeza Total Serviços", gerar_cnpj("771200450001"))  # mesmo nome, CNPJ diferente
MERCADO = ("Mercado Bom Preço Ltda", gerar_cnpj("284519070001"))


def brl(v: float) -> str:
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def br(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def pdf_documento(titulo: str, campos: list[tuple[str, str]], itens=None, total=None, rodape="") -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, titulo, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 5, "Documento fictício gerado para demonstração", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 11)
    for rotulo, valor in campos:
        pdf.cell(0, 7, f"{rotulo}: {valor}", new_x="LMARGIN", new_y="NEXT")
    if itens:
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7, "Descrição | Qtd | Valor unit. | Total", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 11)
        for desc, qtd, unit in itens:
            pdf.cell(0, 7, f"{desc} | {qtd} | {brl(unit)} | {brl(qtd * unit)}", new_x="LMARGIN", new_y="NEXT")
    if total is not None:
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, f"Valor total: {brl(total)}", new_x="LMARGIN", new_y="NEXT")
    if rodape:
        pdf.ln(4)
        pdf.set_font("Helvetica", "I", 9)
        pdf.multi_cell(0, 5, rodape)
    return bytes(pdf.output())


def nota(emissor, numero, emissao, venc, itens, total=None, rodape="") -> bytes:
    soma = round(sum(q * u for _, q, u in itens), 2)
    return pdf_documento(
        "NOTA FISCAL DE SERVIÇO / VENDA",
        [("Emitente", emissor[0]), ("CNPJ", formatar_cnpj(emissor[1])), ("Número", numero),
         ("Emissão", br(emissao)), ("Vencimento", br(venc)), ("Destinatário", "Empresa Demo Ltda")],
        itens, soma if total is None else total, rodape,
    )


def boleto(benef, numero, emissao, venc, valor, banco="341") -> bytes:
    linha = gerar_linha_digitavel(banco, venc, valor, f"{numero:0>8}".replace("-", "0")[:8] + "1" * 17)
    return pdf_documento(
        "BOLETO BANCÁRIO",
        [("Beneficiário", benef[0]), ("CNPJ", formatar_cnpj(benef[1])), ("Pagador", "Empresa Demo Ltda"),
         ("Nosso número", numero), ("Data do documento", br(emissao)), ("Vencimento", br(venc)),
         ("Valor do documento", brl(valor)), ("Linha digitável", linha)],
    )


def pedido(cliente, numero, data_ped, entrega, itens) -> bytes:
    return pdf_documento(
        "PEDIDO DE COMPRA",
        [("Cliente", cliente[0]), ("CNPJ", formatar_cnpj(cliente[1])), ("Número", numero),
         ("Data do pedido", br(data_ped)), ("Entrega até", br(entrega)), ("Fornecedor", "Empresa Demo Ltda")],
        itens, round(sum(q * u for _, q, u in itens), 2),
    )


def email(nome_arq, de, assunto, corpo, quando: datetime, anexo: tuple[str, bytes] | None):
    msg = EmailMessage()
    msg["From"] = de
    msg["To"] = DESTINO
    msg["Subject"] = assunto
    msg["Date"] = format_datetime(quando)
    msg["Message-ID"] = f"<{nome_arq}@demo.example>"
    msg.set_content(corpo)
    if anexo:
        msg.add_attachment(anexo[1], maintype="application", subtype="pdf", filename=anexo[0])
    (RAIZ / "inbox" / f"{nome_arq}.eml").write_bytes(msg.as_bytes())


def main() -> None:
    (RAIZ / "inbox").mkdir(exist_ok=True)
    for antigo in (RAIZ / "inbox").glob("*.eml"):
        antigo.unlink()
    d = lambda m, dia: date(2026 if m == 12 else 2027, m, dia)  # noqa: E731
    t = lambda dia, h: datetime(2026, 12, dia, h, 0, tzinfo=BRT)  # noqa: E731

    itens_pap = [("Resma papel A4 500 folhas", 40, 27.90), ("Caneta esferográfica azul cx 50", 6, 48.50),
                 ("Toner impressora laser", 2, 270.95)]
    email("01-nota-papelaria", "financeiro@papelariahorizonte.example", "NF 4521 - material de escritório",
          "Bom dia,\n\nSegue a nota fiscal 4521 referente ao pedido de material de escritório.\n\nAtt,\nFinanceiro Papelaria Horizonte",
          t(10, 9), ("NF-4521.pdf", nota(PAPELARIA, "4521", d(12, 9), d(1, 8), itens_pap)))

    email("02-pedido-mercado", "compras@mercadobompreco.example", "Pedido de compra 778",
          "Olá,\n\nSegue nosso pedido 778. Precisamos da entrega até 20/01.\n\nObrigado,\nCompras - Mercado Bom Preço",
          t(10, 11), ("Pedido-778.pdf", pedido(MERCADO, "778", d(12, 10), d(1, 20),
                      [("Café torrado 500g", 120, 18.40), ("Açúcar cristal 1kg", 200, 4.95)])))

    email("03-boleto-limpeza", "cobranca@limpezatotal.example", "Boleto - serviços de dezembro",
          "Prezados,\n\nSegue o boleto dos serviços de limpeza de dezembro.\n\nLimpeza Total",
          t(11, 8), ("Boleto-dez.pdf", boleto(LIMPEZA, "2026120034", d(12, 11), d(1, 15), 2450.00)))

    email("04-boleto-suspeito", "limpezatotal.cobranca@mail-rapido.example", "URGENTE: novo boleto - mudamos de banco",
          "Prezados,\n\nMudamos nossa conta bancária. Desconsiderem o boleto anterior e paguem este HOJE para evitar "
          "a suspensão do serviço.\n\nLimpeza Total",
          t(11, 16), ("Boleto-novo.pdf", boleto(GOLPE, "2026120099", d(12, 11), d(12, 28), 2450.00, banco="237")))

    itens_tech = [("Sensor de temperatura", 30, 64.00), ("Controlador lógico CLP", 2, 630.00)]
    email("05-nota-tech-total-errado", "nfe@techparts.example", "Nota fiscal 10233",
          "Segue NF 10233.\n\nTechParts", t(12, 10),
          ("NF-10233.pdf", nota(TECH, "10233", d(12, 12), d(1, 12), itens_tech, total=3810.00)))

    email("06-nota-papelaria-reenvio", "financeiro@papelariahorizonte.example", "Reenvio: NF 4521",
          "Bom dia,\n\nEstou reenviando a NF 4521 caso não tenha chegado.\n\nAtt,\nFinanceiro Papelaria Horizonte",
          t(13, 9), ("NF-4521-reenvio.pdf", nota(PAPELARIA, "4521", d(12, 9), d(1, 8), itens_pap, rodape="Segunda via.")))

    email("07-sem-anexo", "contato@mercadobompreco.example", "Reunião de sexta",
          "Oi! Podemos confirmar a reunião de sexta às 10h?\n\nAbraço", t(13, 14), None)

    with (RAIZ / "fornecedores.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cnpj", "nome"])
        for nome, cnpj in (PAPELARIA, LIMPEZA, TECH):
            w.writerow([cnpj, nome])
    print(f"Gerados {len(list((RAIZ / 'inbox').glob('*.eml')))} e-mails em {RAIZ / 'inbox'}")


if __name__ == "__main__":
    main()
