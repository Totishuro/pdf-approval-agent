"""Banco SQLite com cada documento, seu status e o histórico de decisões."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS documentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pdf_sha256 TEXT UNIQUE NOT NULL,
    message_id TEXT NOT NULL,
    remetente TEXT,
    assunto TEXT,
    arquivo_pdf TEXT,
    modo TEXT,
    dados TEXT NOT NULL,
    pendencias TEXT NOT NULL,
    status TEXT NOT NULL,
    motivo TEXT,
    recebido_em TEXT NOT NULL,
    decidido_em TEXT
);
CREATE TABLE IF NOT EXISTS ignorados (
    message_id TEXT PRIMARY KEY,
    remetente TEXT,
    assunto TEXT,
    motivo TEXT
);
"""

AGUARDANDO = "aguardando_aprovacao"
REVISAR = "revisar"
APROVADO = "aprovado"
RECUSADO = "recusado"


class Banco:
    def __init__(self, caminho: Path):
        caminho.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(caminho, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(ESQUEMA)

    def ja_processado(self, sha256: str) -> bool:
        return self.con.execute("SELECT 1 FROM documentos WHERE pdf_sha256=?", (sha256,)).fetchone() is not None

    def existe_numero(self, cnpj: str | None, numero: str | None) -> bool:
        if not cnpj or not numero:
            return False
        for linha in self.con.execute("SELECT dados FROM documentos"):
            d = json.loads(linha["dados"])
            if d.get("emissor_cnpj") == cnpj and d.get("numero_documento") == numero:
                return True
        return False

    def inserir(self, **campos) -> int:
        campos.setdefault("recebido_em", datetime.now().isoformat(timespec="seconds"))
        cols = ",".join(campos)
        cur = self.con.execute(
            f"INSERT INTO documentos ({cols}) VALUES ({','.join('?' * len(campos))})", tuple(campos.values())
        )
        self.con.commit()
        return cur.lastrowid

    def ignorar(self, message_id: str, remetente: str, assunto: str, motivo: str) -> None:
        self.con.execute(
            "INSERT OR REPLACE INTO ignorados VALUES (?,?,?,?)", (message_id, remetente, assunto, motivo)
        )
        self.con.commit()

    def decidir(self, doc_id: int, status: str, motivo: str = "") -> None:
        self.con.execute(
            "UPDATE documentos SET status=?, motivo=?, decidido_em=? WHERE id=?",
            (status, motivo, datetime.now().isoformat(timespec="seconds"), doc_id),
        )
        self.con.commit()

    def obter(self, doc_id: int) -> dict | None:
        linha = self.con.execute("SELECT * FROM documentos WHERE id=?", (doc_id,)).fetchone()
        return _como_dict(linha) if linha else None

    def listar(self) -> list[dict]:
        return [_como_dict(l) for l in self.con.execute("SELECT * FROM documentos ORDER BY id")]

    def listar_ignorados(self) -> list[dict]:
        return [dict(l) for l in self.con.execute("SELECT * FROM ignorados")]


def _como_dict(linha: sqlite3.Row) -> dict:
    d = dict(linha)
    d["dados"] = json.loads(d["dados"])
    d["pendencias"] = json.loads(d["pendencias"])
    return d
