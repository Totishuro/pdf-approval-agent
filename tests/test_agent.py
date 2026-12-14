from email import policy
from email.parser import BytesParser

import pytest

from pdfagent import store
from pdfagent.agent import decidir, processar


def status(cfg):
    return {d["id"]: d["status"] for d in store.Banco(cfg.banco).listar()}


def test_processa_caixa_de_exemplo(cfg):
    r = processar(cfg, modo="regras")
    assert r == {"novos": 6, "repetidos": 0, "ignorados": 1, "revisar": 3}
    assert status(cfg) == {1: "aguardando_aprovacao", 2: "aguardando_aprovacao", 3: "aguardando_aprovacao",
                           4: "revisar", 5: "revisar", 6: "revisar"}
    assert cfg.planilha.exists()
    assert len(list(cfg.saida.glob("*_pedido_aprovacao.eml"))) == 6


def test_rodar_de_novo_nao_duplica(cfg):
    processar(cfg, modo="regras")
    r = processar(cfg, modo="regras")
    assert r["novos"] == 0 and r["repetidos"] == 6


def test_aprovar_responde_ao_remetente(cfg):
    processar(cfg, modo="regras")
    decidir(cfg, 1, aprovar=True)
    resp = cfg.saida / "001_resposta_aprovado.eml"
    msg = BytesParser(policy=policy.default).parse(resp.open("rb"))
    assert msg["To"] == "financeiro@papelariahorizonte.example"
    assert msg["In-Reply-To"] == "<01-nota-papelaria@demo.example>"
    assert "R$ 1.948,90" in msg.get_content()


def test_recusa_exige_motivo_e_decisao_unica(cfg):
    processar(cfg, modo="regras")
    with pytest.raises(ValueError):
        decidir(cfg, 4, aprovar=False)
    decidir(cfg, 4, aprovar=False, motivo="CNPJ diferente do cadastro")
    assert status(cfg)[4] == "recusado"
    assert not (cfg.saida / "004_resposta_recusado.eml").exists()  # suspeita de golpe: não responde
    with pytest.raises(ValueError):
        decidir(cfg, 4, aprovar=True)
    with pytest.raises(KeyError):
        decidir(cfg, 99, aprovar=True)


def test_recusa_normal_responde(cfg):
    processar(cfg, modo="regras")
    decidir(cfg, 5, aprovar=False, motivo="Total diferente da soma dos itens")
    assert "Total diferente" in (cfg.saida / "005_resposta_recusado.eml").read_text()
