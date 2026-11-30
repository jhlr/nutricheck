"""Fotos novas: compara as leituras salvas do qwen e do Haiku com exemplos/gabarito_mikael.csv.

Não chama API: lê resultados/fotos_novas/*.json. Uso: python comparar.py
"""

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

import regras

RAIZ = Path(__file__).parent
GABARITO = RAIZ / "exemplos" / "gabarito_mikael.csv"
LEITURAS = RAIZ / "resultados" / "fotos_novas"
MODELOS = ("qwen", "haiku")

# nome na tela: (coluna do gabarito, campo no JSON do qwen, campo no JSON do Haiku)
CAMPOS = {
    "Calorias": ("valor_energetico_kcal", "calories", "calories"),
    "Açúcar total": ("acucares_totais_g", "total_sugars", "total_sugars"),
    "Açúcar adicionado": ("acucares_adicionados_g", "added_sugars", "added_sugars"),
    "Gordura total": ("gorduras_totais_g", "total_fat", "total_fat"),
    "Sódio": ("sodio_mg", "sodium", "sodium_mg"),
    "Proteína": ("proteinas_g", "protein", "protein"),
}


def classificar(lido: float | None, esperado: float) -> str:
    """"nulo_zero": campo em branco onde o rótulo traz zero; não conta como acerto nem erro."""
    if lido is None:
        return "nulo_zero" if esperado == 0 else "erro"
    return "acerto" if abs(lido - esperado) <= max(0.5, 0.05 * abs(esperado)) else "erro"


def _ler(modelo: str, dados: dict[str, Any], campo: str) -> float | None:
    if modelo == "haiku" or campo == "calories":
        return regras.numero(dados.get(campo))
    return regras.nutriente(dados, campo)


def comparar() -> dict[str, dict[str, Counter[str]]]:
    """{modelo: {campo: contagem de acerto, erro e nulo_zero}}."""
    with GABARITO.open(encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    saida: dict[str, dict[str, Counter[str]]] = {}
    for i, modelo in enumerate(MODELOS):
        leituras = json.loads((LEITURAS / f"{modelo}.json").read_text(encoding="utf-8"))
        saida[modelo] = {campo: Counter() for campo in CAMPOS}
        for linha in linhas:
            dados = leituras[linha["arquivo_foto"]]
            for campo, (coluna, *chaves) in CAMPOS.items():
                lido = _ler(modelo, dados, chaves[i])
                saida[modelo][campo][classificar(lido, float(linha[coluna]))] += 1
    return saida


def alarmes() -> dict[str, tuple[int, int]]:
    """qwen: {"com_erro" | "sem_erro": (fotos em que as checagens dispararam, fotos no grupo)}."""
    with GABARITO.open(encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    leituras = json.loads((LEITURAS / "qwen.json").read_text(encoding="utf-8"))
    contagem = {"com_erro": [0, 0], "sem_erro": [0, 0]}
    for linha in linhas:
        dados = leituras[linha["arquivo_foto"]]
        errou = any(
            classificar(_ler("qwen", dados, chave), float(linha[coluna])) == "erro"
            for coluna, chave, _ in CAMPOS.values()
        )
        grupo = contagem["com_erro" if errou else "sem_erro"]
        grupo[0] += bool(regras.inconsistencias(dados))
        grupo[1] += 1
    return {nome: (disparos, fotos) for nome, (disparos, fotos) in contagem.items()}


def total(contagens: dict[str, Counter[str]]) -> Counter[str]:
    return sum(contagens.values(), Counter())


def tabela(resultado: dict[str, dict[str, Counter[str]]]) -> str:
    def celula(c: Counter[str]) -> str:
        return f"{c['acerto']} / {c['erro']} / {c['nulo_zero']}"

    linhas = [
        (
            "| campo | qwen (app): acerto / erro / nulo x zero | "
            "Haiku (comparação): acerto / erro / nulo x zero |"
        ),
        "|---|---|---|",
    ]
    linhas += [
        f"| {campo} | " + " | ".join(celula(resultado[m][campo]) for m in MODELOS) + " |"
        for campo in CAMPOS
    ]
    linhas.append("| total | " + " | ".join(celula(total(resultado[m])) for m in MODELOS) + " |")
    return "\n".join(linhas)


if __name__ == "__main__":
    print(tabela(comparar()))
    print(alarmes())
