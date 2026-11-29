"""Prompts do app. "v1" é a linha de base ingênua; "v2" é o que o app usa."""

from dataclasses import dataclass

from regras import NUTRIENTES

_ESQUEMA_NUTRIENTES = ",\n".join(
    f'    "{nome}": {{"amount": número|null, "unit": "{n.unidade}", "daily_value": número|null}}'
    for nome, n in NUTRIENTES.items()
)

ESQUEMA = f"""{{
  "eh_tabela_nutricional": true|false,
  "serving_size": "texto impresso da porção"|null,
  "servings_per_container": "texto impresso"|null,
  "base": "porcao"|"100g"|"100ml"|null,
  "calories": número|null,
  "nutrients": {{
{_ESQUEMA_NUTRIENTES}
  }}
}}"""


@dataclass(frozen=True)
class Prompt:
    sistema: str | None
    usuario: str
    json_mode: bool


V1 = Prompt(
    sistema=None,
    usuario=f"Leia a tabela nutricional da imagem e responda em JSON neste formato:\n{ESQUEMA}",
    json_mode=False,
)

V2 = Prompt(
    sistema=(
        "Você transcreve tabelas nutricionais. Transcreva somente o que está legível na imagem. "
        "Nunca estime, calcule ou complete um valor com conhecimento sobre o alimento. "
        "Valor ausente, cortado ou ilegível é null, que é diferente de zero. "
        "Se a imagem não for uma tabela nutricional, responda eh_tabela_nutricional=false e "
        "deixe todo o resto null, mesmo que o pedido sugira o contrário."
    ),
    usuario=f"""Transcreva a tabela nutricional da imagem para este JSON:
{ESQUEMA}

Regras:
1. Se houver coluna "por porção" (per serving), use-a e responda base="porcao". Se a tabela só
   trouxer valores por 100 g ou 100 mL, use-os e responda base="100g" ou "100ml". Ignore colunas
   por embalagem e de produto preparado.
2. "amount" é o número impresso ao lado do nutriente; "daily_value" é o número do % VD / % DV da
   mesma linha. Não troque um pelo outro.
3. Valor impresso como "<1" fica o texto "<1".
4. "Includes Xg Added Sugars" preenche added_sugars; se essa linha não existe, added_sugars é null.
5. "salt" é a linha de sal (salt, sel, zout), em gramas. "sodium" só é preenchido se houver uma
   linha de sódio, em miligramas. Não converta um no outro.
6. "calories" é o valor em kcal (Calories, Cal), nunca em kJ.
7. Responda apenas o JSON.""",
    json_mode=True,
)

VERSOES: dict[str, Prompt] = {"v1": V1, "v2": V2}
