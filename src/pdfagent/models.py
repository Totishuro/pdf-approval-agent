"""Esquema dos dados extraídos de cada PDF.

O mesmo modelo serve para o extrator por regras e para o extrator com IA:
no modo IA ele vira o JSON Schema da saída estruturada do Claude.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

TipoDocumento = Literal["nota_fiscal", "pedido_compra", "boleto", "outro"]


class Item(BaseModel):
    descricao: str
    quantidade: float
    valor_unitario: float


class Documento(BaseModel):
    tipo: TipoDocumento = Field(description="Tipo do documento no PDF")
    emissor_nome: Optional[str] = Field(None, description="Razão social de quem emitiu o documento")
    emissor_cnpj: Optional[str] = Field(None, description="CNPJ do emissor, só dígitos")
    numero_documento: Optional[str] = Field(None, description="Número da nota, do pedido ou do boleto")
    data_emissao: Optional[str] = Field(None, description="Data de emissão no formato AAAA-MM-DD")
    data_vencimento: Optional[str] = Field(None, description="Vencimento ou prazo de entrega, AAAA-MM-DD")
    valor_total: Optional[float] = Field(None, description="Valor total em reais")
    linha_digitavel: Optional[str] = Field(None, description="Linha digitável do boleto, só dígitos")
    itens: list[Item] = Field(default_factory=list)
    campos_incertos: list[str] = Field(
        default_factory=list,
        description="Campos que não estavam claros no documento e precisam de conferência humana",
    )
