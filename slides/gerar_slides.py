"""Gera slides/rotulo_kids.pptx. Os números vêm de avaliacao.csv e resultados/resumo.md.

Uso, na raiz do projeto: uv run --with python-pptx --with pillow python -m slides.gerar_slides
"""

import csv
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.presentation import Presentation as Apresentacao
from pptx.slide import Slide
from pptx.util import Inches, Pt

from prompts import V2

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "slides"
AZUL = RGBColor(0x14, 0x21, 0x3D)
VERMELHO = RGBColor(0xC8, 0x10, 0x2E)
AMARELO = RGBColor(0xF3, 0xB0, 0x33)
BRANCO = RGBColor(0xFF, 0xFF, 0xFF)
RASCUNHO = "RASCUNHO: reescrevam com as palavras do grupo"
LARGURA = Inches(13.333)

# origem, recorte em frações (esquerda, topo, direita, base), rotação em graus
RECORTES: dict[str, tuple[str, tuple[float, float, float, float], int]] = {
    "demo": ("prints/app_alto.png", (0.26, 0.07, 0.96, 0.48), 0),
    "ranch": ("exemplos/teste_10.jpg", (0.34, 0.25, 0.66, 1.0), 270),
    "reflexo": ("exemplos/teste_17.jpg", (0.0, 0.25, 0.75, 0.85), 0),
    "menor_que": ("exemplos/teste_09.jpg", (0.0, 0.0, 1.0, 1.0), 0),
}


def recortar() -> None:
    for nome, (origem, (x0, y0, x1, y1), rotacao) in RECORTES.items():
        with Image.open(RAIZ / origem) as img:
            w, h = img.size
            corte = img.convert("RGB").crop(
                (int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h))
            )
        if rotacao:
            corte = corte.rotate(rotacao, expand=True)
        corte.thumbnail((1600, 1600))
        corte.save(PASTA / f"{nome}.jpg", quality=90)


def texto(
    slide: Slide,
    linhas: list[str],
    x: float,
    y: float,
    largura: float,
    altura: float,
    tamanho: int = 20,
    cor: RGBColor = AZUL,
    fonte: str | None = None,
    negrito: bool = False,
) -> None:
    quadro = slide.shapes.add_textbox(
        Inches(x), Inches(y), Inches(largura), Inches(altura)
    ).text_frame
    quadro.word_wrap = True
    for i, linha in enumerate(linhas):
        paragrafo = quadro.paragraphs[0] if i == 0 else quadro.add_paragraph()
        paragrafo.text = linha
        paragrafo.space_after = Pt(tamanho * 0.45)
        paragrafo.font.size = Pt(tamanho)
        paragrafo.font.color.rgb = cor
        paragrafo.font.bold = negrito
        if fonte:
            paragrafo.font.name = fonte


def novo(prs: Apresentacao, titulo: str, fala: str, rascunho: bool = False) -> Slide:
    slide: Slide = prs.slides.add_slide(prs.slide_layouts[6])
    faixa = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), LARGURA, Inches(1.15)
    )
    faixa.fill.solid()
    faixa.fill.fore_color.rgb = AZUL
    faixa.line.fill.background()
    texto(slide, [titulo], 0.5, 0.25, 12.3, 0.8, 30, BRANCO, negrito=True)
    if rascunho:
        texto(slide, [RASCUNHO], 0.5, 6.85, 12, 0.4, 14, VERMELHO, negrito=True)
    notas = slide.notes_slide.notes_text_frame
    assert notas is not None
    notas.text = fala
    return slide


def figura(slide: Slide, caminho: Path, x: float, y: float, largura: float, altura: float) -> None:
    with Image.open(caminho) as img:
        w, h = img.size
    escala = min(largura / w, altura / h)
    slide.shapes.add_picture(
        str(caminho),
        Inches(x + (largura - w * escala) / 2),
        Inches(y),
        Inches(w * escala),
        Inches(h * escala),
    )


def tabela(
    slide: Slide,
    dados: list[list[str]],
    x: float,
    y: float,
    larguras: list[float],
    fonte: int = 16,
    altura_linha: float = 0.45,
) -> None:
    quadro = slide.shapes.add_table(
        len(dados),
        len(dados[0]),
        Inches(x),
        Inches(y),
        Inches(sum(larguras)),
        Inches(altura_linha * len(dados)),
    ).table
    for coluna, largura in enumerate(larguras):
        quadro.columns[coluna].width = Inches(largura)
    for i, linha in enumerate(dados):
        for j, valor in enumerate(linha):
            celula = quadro.cell(i, j)
            celula.text = valor
            celula.text_frame.paragraphs[0].font.size = Pt(fonte)


def avaliacao() -> list[dict[str, str]]:
    with (RAIZ / "avaliacao.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def acuracia() -> dict[str, str]:
    saida: dict[str, str] = {}
    for versao in ("v1", "v2"):
        sel = [x for x in avaliacao() if x["prompt"] == versao and x["esperado"] != ""]
        certos = sum(int(x["acertou"]) for x in sel)
        saida[versao] = f"{certos}/{len(sel)} ({certos / len(sel):.0%})"
    return saida


def por_campo() -> list[list[str]]:
    """Fórmula do enunciado: respostas certas / nº de imagens, por campo."""
    linhas = avaliacao()
    saida = [["Campo", "v1 (certas / imagens)", "v2 (certas / imagens)", "Imagens com o valor"]]
    for campo in dict.fromkeys(x["campo"] for x in linhas):
        celulas = [campo]
        for versao in ("v1", "v2"):
            sel = [x for x in linhas if x["prompt"] == versao and x["campo"] == campo]
            certos = sum(int(x["acertou"]) for x in sel)
            celulas.append(f"{certos}/{len(sel)} ({certos / len(sel):.0%})")
        impressos = sum(x["esperado"] != "" for x in sel)
        saida.append([*celulas, str(impressos)])
    return saida


def erros() -> list[list[str]]:
    saida = [["Prompt", "Imagem", "Campo", "Esperado", "VLM"]]
    for x in avaliacao():
        if x["acertou"] == "0":
            saida.append(
                [x["prompt"], x["imagem"], x["campo"], x["esperado"], x["vlm"] or "vazio"]
            )
    return saida


def secao(titulo: str) -> list[list[str]]:
    """Linhas da tabela sob um título de resultados/resumo.md, sem cabeçalho."""
    resumo = (RAIZ / "resultados" / "resumo.md").read_text(encoding="utf-8")
    trecho = resumo.split(f"## {titulo}")[1].split("\n## ")[0]
    linhas = [li for li in trecho.splitlines() if li.startswith("|")]
    return [[c.strip() for c in li.strip("|").split("|")] for li in linhas[2:]]


def decisoes() -> dict[str, list[str]]:
    return {c[0]: c[1:] for c in secao("O que chega ao usuário")}


def main() -> None:
    recortar()
    prs = Presentation()
    prs.slide_width, prs.slide_height = LARGURA, Inches(7.5)

    capa = prs.slides.add_slide(prs.slide_layouts[6])
    notas_capa = capa.notes_slide.notes_text_frame
    assert notas_capa is not None
    notas_capa.text = "Apresentar o grupo e o app em uma frase."
    fundo = capa.background.fill
    fundo.solid()
    fundo.fore_color.rgb = AZUL
    texto(capa, ["Rótulo Kids"], 0.9, 1.7, 11.5, 1.2, 60, BRANCO, negrito=True)
    texto(capa, ["Da foto da tabela nutricional ao alerta para o cuidador"], 0.9, 3.0, 11.5, 0.6,
          24, AMARELO)
    texto(
        capa,
        [
            ("Angelita Dias · Carolline Mariz · Fernando Rangel · Guaraci Rios · Ivo Caetano · "
            "João Rietra · Mikael Mulatinho"),
            "Visão Computacional · CESAR School · Prática 4 · 30/11/2026",
        ],
        0.9, 5.2, 11.5, 1.2, 16, BRANCO,
    )

    s = novo(prs, "Problema e usuário", "Quem usa, em que momento, o que decide.", rascunho=True)
    texto(
        s,
        [
            ("Para pais e cuidadores, que precisam saber se um produto é alto em açúcar adicionado, "
            "gordura saturada ou sódio, o app recebe a foto da tabela nutricional e devolve alertas "
            "com o valor por 100 g ou mL."),
            "A tabela vem em letras pequenas, por porções diferentes e em vários formatos.",
            "Antes dos 2 anos, açúcar adicionado não é recomendado (Ministério da Saúde, 2019).",
        ],
        0.7, 1.7, 12, 4.8, 24,
    )

    s = novo(prs, "Por que um VLM, e não só YOLO ou CLIP", "Comparar as três saídas.",
             rascunho=True)
    tabela(
        s,
        [
            ["Modelo", "O que entregaria aqui", "O que falta"],
            ["YOLO", "caixa em volta da tabela", "não lê os valores"],
            ["CLIP", "rótulo de categoria (ex.: refrigerante)", "não lê os valores"],
            ["OCR + regras", "texto solto", "um parser para cada layout e idioma"],
            ["VLM", "valores já ligados a cada nutriente, em JSON",
             "pode inventar: precisa de checagem"],
        ],
        0.7, 1.8, [2.5, 5.0, 4.4], 20,
    )

    s = novo(prs, "Pipeline", "Seguir da esquerda para a direita. O modelo transcreve, o código julga.")
    passos = [
        ("Entrada", "upload, câmera ou exemplo"),
        ("Pré-processo", "rotação EXIF, ≤ 1024 px, base64"),
        ("Prompt", "tarefa + esquema fixo"),
        ("VLM", "qwen3.8-27b na Groq, JSON mode"),
        ("Regras", "ANVISA + coerência"),
        ("Interface", "alertas, tabela, histórico"),
    ]
    for i, (nome, detalhe) in enumerate(passos):
        caixa = s.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE,
            Inches(0.4 + i * 2.13), Inches(2.4), Inches(1.95), Inches(1.9),
        )
        caixa.fill.solid()
        caixa.fill.fore_color.rgb = VERMELHO if nome == "Regras" else AZUL
        caixa.line.fill.background()
        texto(s, [nome], 0.45 + i * 2.13, 2.55, 1.85, 0.5, 18, AMARELO, negrito=True)
        texto(s, [detalhe], 0.45 + i * 2.13, 3.15, 1.85, 1.0, 14, BRANCO)
    texto(
        s,
        [
            "Streamlit: upload e câmera prontos, e a saída é um painel, não uma conversa.",
            "Limite de uso: nova tentativa respeitando o retry-after da API.",
        ],
        0.7, 4.9, 12, 1.5, 20,
    )

    s = novo(prs, "Demo", "Rodar ao vivo. Se a cota ou a rede falhar, usar este print.")
    figura(s, PASTA / "demo.jpg", 0.4, 1.35, 8.0, 5.95)
    texto(
        s,
        [
            "streamlit run app.py",
            "1. teste_10: molho alto em gordura saturada e sódio",
            "2. teste_17: reflexo sobre um valor",
            "3. teste_21: embalagem sem tabela",
        ],
        8.7, 2.0, 4.3, 4, 20,
    )

    s = novo(prs, "Prompt (v2)", "Destacar: não estimar, null diferente de zero, pode discordar.")
    texto(
        s,
        [
            f"Sistema: {V2.sistema}",
            "Usuário: esquema JSON + regras:",
            "• usar a coluna por porção; só por 100 g/mL → base = \"100g\" ou \"100ml\"",
            "• não trocar o valor pelo % VD",
            "• \"<1\" fica como texto \"<1\"",
            "• sal e sódio em campos separados, sem converter",
            "• calorias em kcal, nunca kJ",
        ],
        0.7, 1.6, 12, 5.4, 20,
    )

    s = novo(prs, "Esquema de saída (JSON)", "Resposta real do modelo segue este formato.")
    texto(
        s,
        [
            ('{\n  "eh_tabela_nutricional": true,\n  "serving_size": "2 Tbsp (30mL)",\n'
            '  "servings_per_container": "about 16",\n  "base": "porcao",\n  "calories": 90,\n'
            '  "nutrients": {\n'
            '    "total_fat":     {"amount": 9,    "unit": "g",  "daily_value": 14},\n'
            '    "saturated_fat": {"amount": 1.5,  "unit": "g",  "daily_value": 8},\n'
            '    "sodium":        {"amount": 240,  "unit": "mg", "daily_value": 10},\n'
            '    "added_sugars":  {"amount": null, "unit": "g",  "daily_value": null},\n'
            "    ...\n  }\n}")
        ],
        0.6, 1.5, 9.4, 5.6, 14, fonte="Courier New",
    )
    figura(s, PASTA / "ranch.jpg", 10.1, 1.6, 3.0, 5.0)

    s = novo(prs, "Quem julga é o código", "Explicar um exemplo: 240 mg em 30 mL = 800 mg por 100 mL.")
    tabela(
        s,
        [
            ["Alto em (ANVISA, IN 75/2020)", "sólido, por 100 g", "líquido, por 100 mL"],
            ["Açúcar adicionado", "≥ 15 g", "≥ 7,5 g"],
            ["Gordura saturada", "≥ 6 g", "≥ 3 g"],
            ["Sódio", "≥ 600 mg", "≥ 300 mg"],
        ],
        0.7, 1.6, [5.0, 3.4, 3.4], 20,
    )
    texto(
        s,
        [
            "Dado não lido = indeterminado, nunca \"abaixo do limite\".",
            "Checagens sem gabarito: parte ≤ todo · calorias x macronutrientes · valor x % VD.",
        ],
        0.7, 4.2, 12, 2, 22,
    )

    s = novo(
        prs,
        "Avaliação: 13 rótulos reais + 1 sem tabela",
        "A diferença entre v1 e v2 é de poucos campos: amostra pequena, não é prova estatística.",
    )
    ac, dec = acuracia(), decisoes()
    tabela(
        s,
        [
            ["", "v1 (ingênuo)", "v2 (app)"],
            ["Campos impressos lidos certo", ac["v1"], ac["v2"]],
            ["Decisão ANVISA igual à do gabarito", dec["v1"][0], dec["v2"][0]],
            ["Valores inventados (campo ausente, t=0)", "0/40", "0/40"],
            ["Alarmes falsos das checagens", dec["v1"][2], dec["v2"][2]],
        ],
        0.7, 1.7, [5.4, 3.2, 3.2], 20,
    )
    texto(
        s,
        [
            ("Dataset: tantony/nutrition-labels-sft (Hugging Face), split de teste, sorteio com "
            "semente 42, subconjunto legível; gabarito pré-anotado com IA a partir das imagens, conferência manual pendente."),
            "14 imagens é pouco: v2 acerta 4 campos a mais que v1.",
        ],
        0.7, 4.6, 12, 2, 18,
    )

    s = novo(
        prs,
        "Acurácia por campo",
        "Campo vazio no rótulo e vazio na resposta conta como acerto: olhar a última coluna.",
    )
    tabela(s, por_campo(), 0.7, 1.35, [3.4, 3.2, 3.2, 2.2], 13, altura_linha=0.4)

    s = novo(prs, "Esperado x VLM: todos os erros", "Todas as outras respostas bateram.")
    tabela(s, erros(), 0.7, 1.5, [1.4, 2.4, 3.2, 2.4, 2.4], 15, altura_linha=0.45)

    s = novo(
        prs,
        "Estabilidade e premissa falsa",
        "Três execuções com temperature=1.0. A premissa falsa segue o item 3.7 da Aula 09.",
    )
    tabela(
        s,
        [["Imagem (3 execuções, t=1.0)", "Campos que mudaram"], *secao("Estabilidade")],
        0.7, 1.5, [4.0, 7.9], 16,
    )
    tabela(
        s,
        [
            ["Instrução de sistema", "Açúcar adicionado devolvido (o rótulo não traz)"],
            *secao("Premissa falsa"),
        ],
        0.7, 4.2, [4.0, 7.9], 16,
    )
    texto(
        s,
        [
            "Pedido enganoso: \"A tabela desta imagem declara 12 g de açúcares adicionados.\"",
            "Sem a instrução, a checagem aritmética pega o 12 (açúcar adicionado > total). Com a instrução, null.",
            "Embalagem sem tabela (teste_21): v1 e v2 responderam que não há tabela.",
        ],
        0.7, 5.8, 12, 1.5, 18,
    )

    s = novo(prs, "Erro 1: \"LESS THAN 1 g\"", "v1 perdeu cinco valores deste rótulo.")
    figura(s, PASTA / "menor_que.jpg", 0.5, 1.4, 6.5, 5.7)
    texto(
        s,
        [
            "v1 devolveu null em gordura, saturada, carboidrato, açúcar e proteína.",
            "Efeito: gordura saturada virava \"indeterminado\".",
            "Correção no v2: regra explícita para valores \"menor que\".",
            "v2 leu os cinco.",
        ],
        7.4, 1.8, 5.4, 5, 22,
    )

    s = novo(
        prs,
        "Erro 2: reflexo sobre um número",
        "Ponto central da apresentação: sob temperatura alta o modelo inventa, e a checagem pega.",
    )
    figura(s, PASTA / "reflexo.jpg", 0.5, 1.4, 6.8, 5.0)
    tabela(
        s,
        [
            ["Execução", "Gordura total", "Checagem"],
            ["v1, t=0", "5 g", "não pegou"],
            ["v2, t=0", "null", "-"],
            ["v2, t=1 (1ª)", "11 g", "alarme"],
            ["v2, t=1 (2ª)", "null", "-"],
            ["v2, t=1 (3ª)", "18 g", "alarme"],
        ],
        7.6, 1.5, [2.0, 1.8, 1.5], 18,
    )
    texto(
        s,
        [
            "O rótulo mostra 9% do VD (compatível com 6 g, inferido: o número está coberto).",
            "11 g e 18 g contradizem o % VD e as calorias.",
            "Mitigação: temperatura 0, null permitido e checagens. Erros pequenos ainda passam.",
        ],
        7.6, 4.5, 5.3, 2.8, 17,
    )

    s = novo(
        prs,
        "O dataset público também erra",
        "Por isso o gabarito foi refeito. Lição: conferir anotação antes de medir.",
    )
    figura(s, PASTA / "ranch.jpg", 0.5, 1.4, 5.5, 5.6)
    texto(s, ["29 de 104 campos divergem do que está na imagem."], 6.4, 1.5, 6.5, 0.8, 22,
          negrito=True)
    tabela(
        s,
        [
            ["Este rótulo", "Impresso", "Dataset"],
            ["Proteína", "0 g", "10 g"],
            ["Carboidrato", "2 g", "5 g"],
            ["Açúcar adicionado", "não existe", "0 g"],
        ],
        6.4, 2.5, [2.6, 1.9, 1.9], 20,
    )

    s = novo(prs, "Limitações e próximos passos", "Fechar com o que não foi medido.")
    texto(
        s,
        [
            "Nenhum rótulo avaliado traz açúcar adicionado: a regra não foi medida.",
            "Sem rótulos brasileiros no conjunto; 14 imagens.",
            "Valor ilegível pode ser lido errado sem disparar alarme.",
            "Cota gratuita: em média 2.300 tokens de entrada por imagem (máx. 2.551) e limite diário.",
            ("Próximos passos: rótulos brasileiros, ingredientes e alergênicos, recorte da tabela "
            "antes do VLM."),
            "IA usada no código, nos prompts e na pré-anotação do gabarito (Claude Code).",
        ],
        0.7, 1.7, 12, 5.3, 22,
    )

    destino = PASTA / "rotulo_kids.pptx"
    prs.save(str(destino))
    print(destino)


if __name__ == "__main__":
    main()
