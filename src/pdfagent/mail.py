"""Leitura da caixa de entrada (.eml) e escrita das respostas na caixa de saída.

A caixa de saída é uma pasta de arquivos .eml: nada é enviado de verdade.
Para ligar num servidor real, troque `gravar_na_saida` por um envio SMTP ou pela API do Gmail.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import formatdate, make_msgid, parseaddr
from pathlib import Path


@dataclass
class Anexo:
    nome: str
    conteudo: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.conteudo).hexdigest()


@dataclass
class Email:
    arquivo: str
    message_id: str
    remetente: str
    assunto: str
    corpo: str
    data: str
    pdfs: list[Anexo] = field(default_factory=list)


def ler_eml(caminho: Path) -> Email:
    msg = BytesParser(policy=policy.default).parse(caminho.open("rb"))
    corpo = msg.get_body(preferencelist=("plain", "html"))
    texto = corpo.get_content() if corpo else ""
    pdfs = []
    for parte in msg.iter_attachments():
        nome = parte.get_filename() or "anexo"
        if parte.get_content_type() == "application/pdf" or nome.lower().endswith(".pdf"):
            pdfs.append(Anexo(nome=nome, conteudo=parte.get_content()))
    mid = (msg["Message-ID"] or "").strip() or f"<{hashlib.sha256(caminho.read_bytes()).hexdigest()[:16]}@local>"
    return Email(
        arquivo=caminho.name,
        message_id=mid,
        remetente=parseaddr(msg["From"] or "")[1],
        assunto=str(msg["Subject"] or ""),
        corpo=texto.strip(),
        data=str(msg["Date"] or ""),
        pdfs=pdfs,
    )


def ler_caixa(pasta: Path) -> list[Email]:
    return [ler_eml(p) for p in sorted(pasta.glob("*.eml"))]


def montar_email(
    para: str,
    assunto: str,
    corpo: str,
    remetente: str,
    em_resposta_a: str | None = None,
) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = remetente
    msg["To"] = para
    msg["Subject"] = assunto
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=remetente.split("@")[-1] or "local")
    if em_resposta_a:
        msg["In-Reply-To"] = em_resposta_a
        msg["References"] = em_resposta_a
    msg.set_content(corpo)
    return msg


def gravar_na_saida(msg: EmailMessage, pasta: Path, nome: str) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    seguro = re.sub(r"[^\w.-]+", "_", nome)
    caminho = pasta / f"{seguro}.eml"
    caminho.write_bytes(msg.as_bytes())
    return caminho
