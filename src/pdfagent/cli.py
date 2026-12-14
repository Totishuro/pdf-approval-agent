"""Linha de comando: pdfagent processar | painel | aprovar | recusar | listar."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from .agent import Config, _brl, decidir, processar
from .export import ROTULO_STATUS, ROTULO_TIPO
from . import store


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="pdfagent", description="Agente que lê PDFs de e-mails e pede aprovação.")
    p.add_argument("--entrada", type=Path, default=Path("samples/inbox"), help="pasta com arquivos .eml")
    p.add_argument("--dados", type=Path, default=Path("dados"), help="pasta de trabalho (banco, planilha, saída)")
    p.add_argument("--fornecedores", type=Path, default=Path("samples/fornecedores.csv"))
    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("processar", help="lê a caixa de entrada e lança os documentos")
    pr.add_argument("--modo", choices=["auto", "ia", "regras"], default="auto")
    pr.add_argument("--limpar", action="store_true", help="apaga a pasta de dados antes (útil na demonstração)")
    pn = sub.add_parser("painel", help="abre o painel de aprovação no navegador")
    pn.add_argument("--porta", type=int, default=8000)
    ap = sub.add_parser("aprovar")
    ap.add_argument("id", type=int)
    rc = sub.add_parser("recusar")
    rc.add_argument("id", type=int)
    rc.add_argument("--motivo", required=True)
    sub.add_parser("listar")

    a = p.parse_args(argv)
    cfg = Config(entrada=a.entrada, dados=a.dados, fornecedores=a.fornecedores)

    if a.cmd == "processar":
        if a.limpar and cfg.dados.exists():
            shutil.rmtree(cfg.dados)
        r = processar(cfg, modo=a.modo)
        print(
            f"{r['novos']} documento(s) lançado(s), {r['revisar']} para revisar, "
            f"{r['repetidos']} repetido(s), {r['ignorados']} e-mail(s) sem PDF."
        )
        print(f"Planilha: {cfg.planilha}\nPedidos de aprovação em: {cfg.saida}")
    elif a.cmd == "painel":
        from .web import servir

        servir(cfg, a.porta)
    elif a.cmd in ("aprovar", "recusar"):
        try:
            doc = decidir(cfg, a.id, aprovar=a.cmd == "aprovar", motivo=getattr(a, "motivo", ""))
        except (KeyError, ValueError) as e:
            print(f"Erro: {e}")
            return 1
        resposta = cfg.saida / f"{a.id:03d}_resposta_{doc['status']}.eml"
        detalhe = f"Resposta ao remetente em {resposta}." if resposta.exists() else "Remetente não respondido (possível golpe)."
        print(f"Documento {a.id}: {ROTULO_STATUS[doc['status']]}. {detalhe}")
    elif a.cmd == "listar":
        for d in store.Banco(cfg.banco).listar():
            x = d["dados"]
            print(
                f"#{d['id']:<3} {ROTULO_TIPO.get(x.get('tipo'), ''):<17} {(x.get('emissor_nome') or '-')[:30]:<30} "
                f"{_brl(x.get('valor_total')):>13}  {ROTULO_STATUS[d['status']]}"
            )
            for pend in d["pendencias"]:
                print(f"       ! {pend}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
