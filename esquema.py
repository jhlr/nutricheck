"""Valida a resposta do modelo contra o esquema fixo pedido em prompts.py."""

from typing import Any, Literal

from pydantic import (
    BaseModel,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    ValidationError,
    field_validator,
)

from regras import NUTRIENTES
from vlm_client import ErroVLM, extrair_json

Valor = StrictInt | StrictFloat | StrictStr | None


class _Item(BaseModel):
    amount: Valor
    unit: StrictStr | None
    daily_value: Valor


class _Tabela(BaseModel):
    eh_tabela_nutricional: StrictBool
    serving_size: StrictStr | None
    servings_per_container: Valor
    base: Literal["porcao", "100g", "100ml"] | None
    calories: Valor
    # linha ausente no rótulo vem como null (regra 4 do prompt)
    nutrients: dict[str, _Item | None]

    @field_validator("nutrients")
    @classmethod
    def todos_os_nutrientes(cls, itens: dict[str, _Item | None]) -> dict[str, _Item | None]:
        faltando = [nome for nome in NUTRIENTES if nome not in itens]
        if faltando:
            raise ValueError(f"faltam {', '.join(faltando)}")
        return itens


def interpretar(texto: str) -> dict[str, Any]:
    """Texto do modelo -> dicionário no esquema; fora do esquema é erro, nunca "não lido"."""
    dados = extrair_json(texto)
    try:
        _Tabela.model_validate(dados)
    except ValidationError as erro:
        campos = "; ".join(
            f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in erro.errors()[:3]
        )
        raise ErroVLM(f"Resposta do modelo fora do esquema ({campos}).") from erro
    return dados
