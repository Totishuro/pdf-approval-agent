import shutil
from pathlib import Path

import pytest

from pdfagent.agent import Config

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture
def cfg(tmp_path: Path) -> Config:
    """Config apontando para uma cópia dos e-mails de exemplo, com dados numa pasta temporária."""
    entrada = tmp_path / "inbox"
    shutil.copytree(RAIZ / "samples" / "inbox", entrada)
    return Config(entrada=entrada, dados=tmp_path / "dados", fornecedores=RAIZ / "samples" / "fornecedores.csv")
