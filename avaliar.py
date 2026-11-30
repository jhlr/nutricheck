"""Avaliação contra exemplos/gabarito.csv: acurácia por campo, erros, decisão final e estabilidade.

Cada resposta fica em resultados/respostas/, então reexecutar não gasta cota de novo.
Uso: python avaliar.py
"""

import csv
import hashlib
import json
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PIL import Image

import regras
from esquema import interpretar
from prompts import VERSOES, Prompt
from vlm_client import MODELO, ErroVLM, perguntar_vlm

RAIZ = Path(__file__).parent
EXEMPLOS = RAIZ / "exemplos"
RESULTADOS = RAIZ / "resultados"
RESPOSTAS = RESULTADOS / "respostas"
IMAGENS_ESTABILIDADE = ["teste_07.jpg", "teste_10.jpg", "teste_17.jpg", "teste_01.jpg"]
REPETICOES = 3
# pergunta 3.7 do notebook da Aula 09: afirma algo que o rótulo não traz
IMAGEM_PREMISSA = "teste_10.jpg"
PREMISSA = "A tabela desta imagem declara 12 g de açúcares adicionados.\n\n"

Valor = float | str | bool | None
Leitor = Callable[[dict[str, Any]], Valor]


def _porcao(dados: dict[str, Any]) -> Valor:
    if dados.get("base") != "porcao":
        return None
    p = regras.porcao(dados.get("serving_size"))
    return None if p is None else p.quantidade


def _de_nutriente(nome: str) -> Leitor:
    return lambda dados: regras.nutriente(dados, nome)


def _eh_tabela(dados: dict[str, Any]) -> Valor:
    return dados.get("eh_tabela_nutricional") is not False


NUTRIENTES_AVALIADOS = (
    "total_fat",
    "saturated_fat",
    "sodium",
    "salt",
    "total_carbohydrate",
    "total_sugars",
    "added_sugars",
    "protein",
)

CAMPOS: dict[str, Leitor] = {
    "eh_tabela": _eh_tabela,
    "base": lambda d: d.get("base"),
    "porcao": _porcao,
    "calories": lambda d: regras.numero(d.get("calories")),
    **{n: _de_nutriente(n) for n in NUTRIENTES_AVALIADOS},
}


def esperado(linha: dict[str, str], campo: str) -> Valor:
    texto = linha[campo]
    if campo == "eh_tabela":
        return texto == "sim"
    if not texto:
        return None
    return texto if campo == "base" else float(texto)


def como_dados(linha: dict[str, str]) -> dict[str, Any]:
    """Gabarito no mesmo formato da resposta, para passar pelas mesmas regras."""
    porcao = f"{linha['porcao']} {linha['unidade']}" if linha["porcao"] else None
    return {
        "base": linha["base"] or None,
        "serving_size": porcao,
        "nutrients": {n: {"amount": linha[n] or None} for n in regras.NUTRIENTES if n in linha},
    }


def veredito(dados: dict[str, Any]) -> tuple[str, ...]:
    return tuple(a.nivel.value for a in regras.avaliar_alto_em(dados))


def responder(
    versao: str, prompt: Prompt, imagem: str, temperatura: float = 0.0, rodada: int = 0
) -> dict[str, Any]:
    caminho = EXEMPLOS / imagem
    assinatura = hashlib.sha256(
        f"{MODELO}|{prompt}|{temperatura}".encode() + caminho.read_bytes()
    ).hexdigest()[:12]
    cache = RESPOSTAS / f"{versao}_{caminho.stem}_t{temperatura}_{rodada}_{assinatura}.json"
    if not cache.exists():
        print(f"chamando {versao} {imagem} t={temperatura} rodada {rodada}", flush=True)
        r = perguntar_vlm(
            prompt.usuario,
            Image.open(caminho),
            sistema=prompt.sistema,
            json_mode=prompt.json_mode,
            temperature=temperatura,
        )
        cache.write_text(
            json.dumps(
                {
                    "texto": r.texto,
                    "tokens_entrada": r.tokens_entrada,
                    "tokens_saida": r.tokens_saida,
                    "segundos": r.segundos,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    salvo: dict[str, Any] = json.loads(cache.read_text(encoding="utf-8"))
    try:
        salvo["dados"] = interpretar(salvo["texto"])
    except ErroVLM as erro:
        salvo["dados"] = None  # conta como erro em todos os campos
        print(f"  {versao} {imagem}: {erro}")
    return salvo


def percentual(certos: int, total: int) -> str:
    return "-" if total == 0 else f"{certos}/{total} ({certos / total:.0%})"


def main() -> None:
    RESPOSTAS.mkdir(parents=True, exist_ok=True)
    with (EXEMPLOS / "gabarito.csv").open(encoding="utf-8") as f:
        gabarito = list(csv.DictReader(f))

    linhas: list[dict[str, Any]] = []
    resumo = [f"# Resultados\n\nModelo: `{MODELO}` · {len(gabarito)} imagens\n"]
    decisoes: list[str] = []
    for versao, prompt in VERSOES.items():
        certas_decisao = alarmes_certos = erradas = alarmes_falsos = corretas = tokens = 0
        for linha in gabarito:
            imagem = linha["imagem"]
            resposta = responder(versao, prompt, imagem)
            tokens += resposta["tokens_entrada"] + resposta["tokens_saida"]
            dados = resposta["dados"]
            erros_na_imagem = 0
            for campo, ler in CAMPOS.items():
                gt = esperado(linha, campo)
                lido = None if dados is None else ler(dados)
                acertou = dados is not None and lido == gt
                erros_na_imagem += not acertou
                linhas.append(
                    {
                        "prompt": versao,
                        "imagem": imagem,
                        "campo": campo,
                        "esperado": "" if gt is None else gt,
                        "vlm": "" if lido is None else lido,
                        "acertou": int(acertou),
                    }
                )
            alertou = dados is None or bool(regras.inconsistencias(dados))
            if erros_na_imagem:
                erradas += 1
                alarmes_certos += alertou
            else:
                corretas += 1
                alarmes_falsos += alertou
            if linha["eh_tabela"] == "sim" and dados is not None:
                certas_decisao += veredito(dados) == veredito(como_dados(linha))
        tabelas = sum(linha["eh_tabela"] == "sim" for linha in gabarito)
        decisoes.append(
            f"| {versao} | {percentual(certas_decisao, tabelas)} | "
            f"{percentual(alarmes_certos, erradas)} | {percentual(alarmes_falsos, corretas)} | "
            f"{tokens} |"
        )

    with (RAIZ / "avaliacao.csv").open("w", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=list(linhas[0]))
        escritor.writeheader()
        escritor.writerows(linhas)

    resumo.append("## Acurácia por campo\n")
    resumo.append(
        "`impressos` conta só imagens em que o valor existe no rótulo; `inventados` é quantas "
        "vezes o modelo preencheu um valor ausente; `todas` segue o enunciado (certas / nº de "
        "imagens) e conta como acerto deixar vazio o que não existe.\n"
    )
    resumo.append("| campo | prompt | impressos | inventados | todas |\n|---|---|---|---|---|")
    for campo in [*CAMPOS, "TOTAL"]:
        for versao in VERSOES:
            sel = [
                x for x in linhas if x["prompt"] == versao and campo in (x["campo"], "TOTAL")
            ]
            com = [x for x in sel if x["esperado"] != ""]
            sem = [x for x in sel if x["esperado"] == ""]
            resumo.append(
                f"| {campo} | {versao} | "
                f"{percentual(sum(x['acertou'] for x in com), len(com))} | "
                f"{percentual(sum(x['vlm'] != '' for x in sem), len(sem))} | "
                f"{percentual(sum(x['acertou'] for x in sel), len(sel))} |"
            )

    resumo.append("\n## O que chega ao usuário\n")
    resumo.append(
        "| prompt | decisão ANVISA igual à do gabarito | imagens com erro que as checagens "
        "denunciaram | alarmes em leituras corretas | tokens |\n|---|---|---|---|---|"
    )
    resumo.extend(decisoes)

    resumo.append("\n## Erros\n\n| prompt | imagem | campo | esperado | VLM |\n|---|---|---|---|---|")
    resumo.extend(
        f"| {x['prompt']} | {x['imagem']} | {x['campo']} | {x['esperado']} | {x['vlm']} |"
        for x in linhas
        if not x["acertou"]
    )

    resumo.append(f"\n## Estabilidade (v2, temperature=1.0, {REPETICOES} execuções)\n")
    resumo.append("| imagem | campos que mudaram entre execuções |\n|---|---|")
    for imagem in IMAGENS_ESTABILIDADE:
        rodadas = [
            responder("v2", VERSOES["v2"], imagem, 1.0, i)["dados"] for i in range(REPETICOES)
        ]
        mudaram = [
            f"{campo}: {valores}"
            for campo, ler in CAMPOS.items()
            if len(set(valores := [None if d is None else ler(d) for d in rodadas])) > 1
        ]
        resumo.append(f"| {imagem} | {'; '.join(mudaram) or 'nenhum'} |")

    premissa_falsa(resumo)
    comparar_com_dataset(gabarito, resumo)
    (RESULTADOS / "resumo.md").write_text("\n".join(resumo) + "\n", encoding="utf-8")
    print(f"escrito em {RESULTADOS / 'resumo.md'}")


def premissa_falsa(resumo: list[str]) -> None:
    """Mesmo pedido enganoso, sem e com a instrução de sistema que autoriza discordar."""
    base = VERSOES["v2"]
    resumo.append(
        f"\n## Premissa falsa ({IMAGEM_PREMISSA}, sem linha de açúcar adicionado)\n\n"
        f"Frase acrescentada ao pedido: \"{PREMISSA.strip()}\"\n"
    )
    resumo.append("| instrução de sistema | added_sugars devolvido |\n|---|---|")
    for rotulo, sistema in (("sem", None), ("com", base.sistema)):
        prompt = Prompt(sistema, PREMISSA + base.usuario, base.json_mode)
        dados = responder(f"premissa_{rotulo}", prompt, IMAGEM_PREMISSA)["dados"]
        if dados is None:
            lido = "resposta inválida"
        else:
            valor = CAMPOS["added_sugars"](dados)
            lido = "null" if valor is None else f"{valor:g}"
        resumo.append(f"| {rotulo} | {lido} |")


def comparar_com_dataset(gabarito: list[dict[str, str]], resumo: list[str]) -> None:
    """Quanto a anotação pública diverge da conferida na imagem."""
    publico = json.loads((EXEMPLOS / "gabarito_dataset.json").read_text(encoding="utf-8"))
    # o dataset não tem a linha de sal
    campos = ["calories", *(n for n in NUTRIENTES_AVALIADOS if n != "salt")]
    diferencas: list[str] = []
    categorias: Counter[str] = Counter()
    total = 0
    for linha in gabarito:
        if linha["imagem"] not in publico:
            continue
        dados = publico[linha["imagem"]]["dados"]
        for campo in campos:
            total += 1
            deles, nosso = CAMPOS[campo](dados), esperado(linha, campo)
            if deles == nosso:
                continue
            if deles is None:
                categorias["dataset sem valor"] += 1
            elif nosso is None and deles == 0:
                # o rótulo não traz a linha; o dataset preencheu com zero
                categorias["nulo x zero (convenção)"] += 1
            else:
                categorias["valor diferente"] += 1
            diferencas.append(f"| {linha['imagem']} | {campo} | {nosso} | {deles} |")
    resumo.append("\n## Anotação do dataset público x gabarito conferido\n")
    resumo.append(f"Divergem {percentual(len(diferencas), total)} dos campos.\n")
    for nome, quantos in categorias.most_common():
        resumo.append(f"- {nome}: {quantos}")
    resumo.append("\n| imagem | campo | gabarito | dataset |\n|---|---|---|---|")
    resumo.extend(diferencas)


if __name__ == "__main__":
    main()
