"""Regras determinísticas: o VLM só transcreve; todo julgamento é feito aqui, em código.

Fontes dos limites:
- "Alto em" (rotulagem frontal): ANVISA, RDC 429/2020 e IN 75/2020 (Anexo XV).
- Açúcar antes dos 2 anos: Ministério da Saúde, Guia Alimentar para Crianças Brasileiras
  Menores de 2 Anos (2019).
- % de valor diário de referência: FDA 21 CFR 101.9 (atual e anterior a 2016), IN 75/2020,
  Austrália/Nova Zelândia (ingestão de 8700 kJ) e União Europeia (Reg. 1169/2011).
- Sal para sódio: sódio = sal / 2,5 (Reg. 1169/2011).
"""

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any


@dataclass(frozen=True)
class Nutriente:
    rotulo: str
    unidade: str
    vd: tuple[float, ...] = ()


NUTRIENTES: dict[str, Nutriente] = {
    "total_fat": Nutriente("Gorduras totais", "g", (78, 65, 70)),
    "saturated_fat": Nutriente("Gorduras saturadas", "g", (20, 24, 22)),
    "trans_fat": Nutriente("Gorduras trans", "g"),
    "cholesterol": Nutriente("Colesterol", "mg", (300,)),
    "sodium": Nutriente("Sódio", "mg", (2300, 2400, 2000)),
    "total_carbohydrate": Nutriente("Carboidratos", "g", (275, 300, 310, 260)),
    "dietary_fiber": Nutriente("Fibra", "g", (28, 25)),
    "total_sugars": Nutriente("Açúcares totais", "g"),
    "added_sugars": Nutriente("Açúcares adicionados", "g", (50,)),
    # sem % VD de referência: o % de proteína é corrigido pela qualidade e não se confere
    "protein": Nutriente("Proteína", "g"),
    "salt": Nutriente("Sal", "g"),
}


@dataclass(frozen=True)
class Limite:
    solido: float
    liquido: float


# por 100 g (sólido) ou 100 mL (líquido)
ALTO_EM: dict[str, Limite] = {
    "added_sugars": Limite(15, 7.5),
    "saturated_fat": Limite(6, 3),
    "sodium": Limite(600, 300),
}


class Nivel(str, Enum):
    ALTO = "alto"
    OK = "abaixo do limite"
    INDETERMINADO = "indeterminado"


@dataclass(frozen=True)
class Avaliacao:
    nutriente: str
    nivel: Nivel
    por_100: float | None
    limite: float
    motivo: str = ""


@dataclass(frozen=True)
class Porcao:
    quantidade: float
    unidade: str  # "g" ou "ml"


# separador seguido de exatamente 3 dígitos é milhar ("2,400 mg", "1.000 mL"), não decimal
_NUMERO = r"[1-9]\d{0,2}(?:[.,]\d{3})+(?!\d)|\d+(?:[.,]\d+)?"


def _converter(texto: str) -> float:
    if re.fullmatch(r"[1-9]\d{0,2}(?:[.,]\d{3})+", texto):
        return float(re.sub(r"[.,]", "", texto))
    return float(texto.replace(",", "."))


def numero(valor: Any) -> float | None:
    """Converte "<1", "2,5 g" ou 3 em número. "<1" vira 1 (teto), a leitura conservadora."""
    if isinstance(valor, bool) or valor is None:
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    achado = re.search(_NUMERO, str(valor))
    return _converter(achado.group()) if achado else None


def nutriente(dados: dict[str, Any], nome: str, chave: str = "amount") -> float | None:
    nutrientes = dados.get("nutrients")
    item = nutrientes.get(nome) if isinstance(nutrientes, dict) else None
    return numero(item.get(chave)) if isinstance(item, dict) else None


def sodio_mg(dados: dict[str, Any]) -> float | None:
    """Sódio declarado ou, em rótulos europeus que só trazem sal, convertido do sal."""
    sodio = nutriente(dados, "sodium")
    if sodio is not None:
        return sodio
    sal = nutriente(dados, "salt")
    return None if sal is None else sal * 400


def base_da_tabela(dados: dict[str, Any]) -> Porcao | None:
    """A que quantidade os valores transcritos se referem: a porção ou 100 g/mL."""
    base = dados.get("base")
    if base == "100g":
        return Porcao(100, "g")
    if base == "100ml":
        return Porcao(100, "ml")
    return porcao(dados.get("serving_size"))


def porcao(texto: Any) -> Porcao | None:
    """Extrai a massa ou o volume métrico de textos como "1/2 cup (123g)"."""
    if not isinstance(texto, str):
        return None
    achado = re.search(rf"({_NUMERO})\s*(g|ml)(?![a-zA-Z])", texto, re.IGNORECASE)
    if not achado:
        return None
    quantidade = _converter(achado.group(1))
    return Porcao(quantidade, achado.group(2).lower()) if quantidade > 0 else None


def avaliar_alto_em(dados: dict[str, Any], liquido: bool | None = None) -> list[Avaliacao]:
    """Compara cada nutriente crítico por 100 g/mL. Dado faltante nunca vira "ok"."""
    p = base_da_tabela(dados)
    eh_liquido = liquido if liquido is not None else (p is not None and p.unidade == "ml")
    saida: list[Avaliacao] = []
    for nome, limites in ALTO_EM.items():
        limite = limites.liquido if eh_liquido else limites.solido
        valor = sodio_mg(dados) if nome == "sodium" else nutriente(dados, nome)
        if p is None:
            saida.append(Avaliacao(nome, Nivel.INDETERMINADO, None, limite, "porção sem g ou mL"))
        elif valor is None:
            saida.append(Avaliacao(nome, Nivel.INDETERMINADO, None, limite, "valor não lido"))
        else:
            # decide sobre o mesmo valor arredondado que a tela mostra
            por_100 = round(valor * 100 / p.quantidade, 1)
            nivel = Nivel.ALTO if por_100 >= limite else Nivel.OK
            saida.append(Avaliacao(nome, nivel, por_100, limite))
    return saida


def alerta_idade(dados: dict[str, Any], idade_anos: float) -> str | None:
    if idade_anos >= 2:
        return None
    adicionado = nutriente(dados, "added_sugars")
    if adicionado is None:
        return "Menor de 2 anos: açúcar adicionado não foi lido. Confira a lista de ingredientes."
    if adicionado > 0:
        return "Menor de 2 anos: o produto declara açúcar adicionado, não recomendado nessa idade."
    return None


def inconsistencias(dados: dict[str, Any]) -> list[str]:
    """Checagens aritméticas que denunciam leitura errada do VLM sem precisar de gabarito."""
    falhas: list[str] = []

    def maior(parte: tuple[str, ...], todo: str) -> None:
        valores = [nutriente(dados, n) for n in parte]
        total = nutriente(dados, todo)
        soma = sum(v for v in valores if v is not None)
        # 1 g de folga cobre o arredondamento de cada linha do rótulo
        if total is not None and soma > total + 1:
            nomes = " + ".join(NUTRIENTES[n].rotulo for n in parte)
            falhas.append(f"{nomes} ({soma:g}) maior que {NUTRIENTES[todo].rotulo} ({total:g}).")

    maior(("saturated_fat", "trans_fat"), "total_fat")
    maior(("added_sugars",), "total_sugars")
    maior(("total_sugars",), "total_carbohydrate")

    kcal = numero(dados.get("calories"))
    gordura = nutriente(dados, "total_fat")
    carbo = nutriente(dados, "total_carbohydrate")
    proteina = nutriente(dados, "protein")
    if kcal is not None and gordura is not None and carbo is not None and proteina is not None:
        fibra = nutriente(dados, "dietary_fiber") or 0
        macros = 9 * gordura + 4 * carbo + 4 * proteina
        # fibra dentro do carboidrato (EUA) reduz a energia; fora dele (UE) soma 2 kcal/g
        minimo = macros - 4 * min(fibra, carbo)
        maximo = macros + 2 * fibra
        folga = max(25.0, 0.2 * maximo)
        if not minimo - folga <= kcal <= maximo + folga:
            falhas.append(
                f"Calorias ({kcal:g}) não batem com os macronutrientes "
                f"({minimo:.0f} a {maximo:.0f} kcal)."
            )

    for nome, n in NUTRIENTES.items():
        valor = nutriente(dados, nome)
        vd = nutriente(dados, nome, "daily_value")
        if valor is None or vd is None or not n.vd:
            continue
        # folga: o % é calculado sobre o valor antes do arredondamento da linha
        passo = 5.0 if n.unidade == "mg" else 1.0
        if not any(
            (valor - passo) / ref * 100 - 2 <= vd <= (valor + passo) / ref * 100 + 2 for ref in n.vd
        ):
            falhas.append(f"{n.rotulo}: {valor:g} {n.unidade} não corresponde a {vd:g}% do VD.")
    return falhas
