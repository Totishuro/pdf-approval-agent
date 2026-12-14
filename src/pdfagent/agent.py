"""O fluxo do agente: e-mail → PDF → dados → validação → planilha → pedido de aprovação → resposta."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from . import store
from .brcodes import brl, formatar_cnpj, so_digitos
from .export import ROTULO_TIPO, exportar
from .extract_ai import ErroIA, extrair_com_ia, ia_disponivel
from .extract_rules import extrair_por_regras
from .mail import Email, gravar_na_saida, ler_caixa, montar_email
from .models import Documento
from .validate import alertas_do_email, carregar_fornecedores, validar


@dataclass
class Config:
    entrada: Path = Path("samples/inbox")
    dados: Path = Path("dados")
    fornecedores: Path = Path("samples/fornecedores.csv")
    aprovador: str = field(default_factory=lambda: os.getenv("PDFAGENT_APROVADOR", "aprovacao@empresa-demo.example"))
    remetente: str = field(default_factory=lambda: os.getenv("PDFAGENT_REMETENTE", "agente@empresa-demo.example"))
    painel_url: str = field(default_factory=lambda: os.getenv("PDFAGENT_PAINEL", "http://localhost:8000"))

    @property
    def banco(self) -> Path:
        return self.dados / "agente.db"

    @property
    def saida(self) -> Path:
        return self.dados / "saida"

    @property
    def pdfs(self) -> Path:
        return self.dados / "pdfs"

    @property
    def planilha(self) -> Path:
        return self.dados / "lancamentos.xlsx"


_brl = brl


def extrair(pdf: bytes, email: Email, modo: str, client=None) -> tuple[Documento, str]:
    """modo: 'regras', 'ia' ou 'auto' (IA se houver credencial, com regras como plano B)."""
    if modo == "regras" or (modo == "auto" and not ia_disponivel() and client is None):
        return extrair_por_regras(pdf, email.assunto, email.corpo), "regras"
    try:
        return extrair_com_ia(pdf, email.assunto, email.corpo, client=client), "ia"
    except ErroIA as e:
        if modo == "ia":
            raise
        doc = extrair_por_regras(pdf, email.assunto, email.corpo)
        doc.campos_incertos.append(f"IA indisponível ({e}); lido por regras")
        return doc, "regras"


def resumo_documento(doc: dict) -> str:
    x = doc["dados"]
    linhas = [
        f"Tipo: {ROTULO_TIPO.get(x.get('tipo'), x.get('tipo'))}",
        f"Emissor: {x.get('emissor_nome') or '-'} ({formatar_cnpj(x.get('emissor_cnpj') or '')})",
        f"Número: {x.get('numero_documento') or '-'}",
        f"Vencimento: {x.get('data_vencimento') or '-'}",
        f"Valor: {_brl(x.get('valor_total'))}",
    ]
    if doc["pendencias"]:
        linhas.append("\nPontos para conferir:")
        linhas += [f"- {p}" for p in doc["pendencias"]]
    return "\n".join(linhas)


def processar(cfg: Config, modo: str = "auto", client=None) -> dict:
    banco = store.Banco(cfg.banco)
    fornecedores = carregar_fornecedores(cfg.fornecedores)
    rel = {"novos": 0, "repetidos": 0, "ignorados": 0, "revisar": 0}

    for email in ler_caixa(cfg.entrada):
        if not email.pdfs:
            banco.ignorar(email.message_id, email.remetente, email.assunto, "e-mail sem PDF anexo")
            rel["ignorados"] += 1
            continue
        for anexo in email.pdfs:
            if banco.ja_processado(anexo.sha256):
                rel["repetidos"] += 1
                continue
            doc, modo_usado = extrair(anexo.conteudo, email, modo, client)
            doc.emissor_cnpj = so_digitos(doc.emissor_cnpj) or None
            duplicado = banco.existe_numero(doc.emissor_cnpj, doc.numero_documento)
            pend = validar(doc, fornecedores, ja_existe=duplicado) + alertas_do_email(email.assunto, email.corpo)
            status = store.REVISAR if pend else store.AGUARDANDO

            cfg.pdfs.mkdir(parents=True, exist_ok=True)
            arquivo = cfg.pdfs / f"{anexo.sha256[:12]}_{Path(anexo.nome).name}"
            arquivo.write_bytes(anexo.conteudo)

            doc_id = banco.inserir(
                pdf_sha256=anexo.sha256, message_id=email.message_id, remetente=email.remetente,
                assunto=email.assunto, arquivo_pdf=str(arquivo), modo=modo_usado,
                dados=doc.model_dump_json(), pendencias=json.dumps(pend, ensure_ascii=False), status=status,
            )
            registro = banco.obter(doc_id)
            _pedir_aprovacao(cfg, registro)
            rel["novos"] += 1
            rel["revisar"] += status == store.REVISAR

    exportar(banco.listar(), cfg.planilha)
    return rel


def _pedir_aprovacao(cfg: Config, doc: dict) -> None:
    alerta = "[CONFERIR] " if doc["pendencias"] else ""
    corpo = (
        f"Chegou um documento de {doc['remetente']} que precisa da sua aprovação.\n\n"
        f"{resumo_documento(doc)}\n\n"
        f"Aprove ou recuse no painel: {cfg.painel_url}/#doc-{doc['id']}\n"
        "Nada é pago nem respondido ao remetente antes da sua decisão."
    )
    msg = montar_email(cfg.aprovador, f"{alerta}Aprovação #{doc['id']}: {doc['assunto']}", corpo, cfg.remetente)
    gravar_na_saida(msg, cfg.saida, f"{doc['id']:03d}_pedido_aprovacao")


def decidir(cfg: Config, doc_id: int, aprovar: bool, motivo: str = "") -> dict:
    banco = store.Banco(cfg.banco)
    doc = banco.obter(doc_id)
    if doc is None:
        raise KeyError(f"documento {doc_id} não existe")
    if doc["status"] in (store.APROVADO, store.RECUSADO):
        raise ValueError(f"documento {doc_id} já foi decidido ({doc['status']})")
    if not aprovar and not motivo.strip():
        raise ValueError("informe o motivo da recusa")

    banco.decidir(doc_id, store.APROVADO if aprovar else store.RECUSADO, motivo.strip())
    doc = banco.obter(doc_id)
    x = doc["dados"]
    artigo = "a" if x.get("tipo") == "nota_fiscal" else "o"
    ref = f"{artigo} {ROTULO_TIPO.get(x.get('tipo'), 'documento').lower()} {x.get('numero_documento') or ''}".strip()
    if aprovar:
        corpo = (
            f"Olá,\n\nRecebemos e aprovamos {ref}, no valor de {_brl(x.get('valor_total'))}"
            + (f", com vencimento em {x['data_vencimento']}" if x.get("data_vencimento") else "")
            + ".\n\nObrigado."
        )
    else:
        corpo = f"Olá,\n\nNão conseguimos aprovar {ref}.\nMotivo: {doc['motivo']}\n\nPode nos enviar a correção?\n\nObrigado."
    if not aprovar and any("golpe" in p for p in doc["pendencias"]):
        # Responder a um possível golpista só confirma que o endereço funciona.
        exportar(banco.listar(), cfg.planilha)
        return doc
    msg = montar_email(doc["remetente"], f"Re: {doc['assunto']}", corpo, cfg.remetente, em_resposta_a=doc["message_id"])
    gravar_na_saida(msg, cfg.saida, f"{doc_id:03d}_resposta_{doc['status']}")
    exportar(banco.listar(), cfg.planilha)
    return doc
