"""Gera slides/rotulo_kids.pptx. Os números vêm de avaliacao.csv e resultados/resumo.md.

Uso, na raiz do projeto: uv run --with python-pptx --with pillow python -m slides.gerar_slides
"""

import csv
import re
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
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
VERDE = RGBColor(0x1E, 0x7B, 0x3A)
FUNDO = RGBColor(0xF3, 0xF5, 0xF9)
LISTRA = RGBColor(0xE6, 0xEA, 0xF2)
BORDA = RGBColor(0xC9, 0xD0, 0xDE)
CINZA = RGBColor(0x5B, 0x64, 0x78)
# [TODO] grupo reescreve os slides 2 e 3 e remove este aviso
RASCUNHO = "RASCUNHO: reescrevam com as palavras do grupo"
LARGURA = Inches(13.333)
MARGEM = 0.6
CONTEUDO = 12.13  # largura útil entre as margens
TOPO = 1.5  # primeiro y livre abaixo do título

# origem, recorte em frações (esquerda, topo, direita, base), rotação em graus
RECORTES: dict[str, tuple[str, tuple[float, float, float, float], int]] = {
    "demo": ("prints/app_alto.png", (0.26, 0.07, 0.96, 0.484), 0),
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
    centro: bool = False,
    alinhamento: PP_ALIGN | None = None,
) -> None:
    quadro = slide.shapes.add_textbox(
        Inches(x), Inches(y), Inches(largura), Inches(altura)
    ).text_frame
    quadro.word_wrap = True
    if centro:
        quadro.vertical_anchor = MSO_ANCHOR.MIDDLE
    for i, linha in enumerate(linhas):
        paragrafo = quadro.paragraphs[0] if i == 0 else quadro.add_paragraph()
        paragrafo.text = linha
        paragrafo.space_after = Pt(tamanho * 0.5)
        paragrafo.font.size = Pt(tamanho)
        paragrafo.font.color.rgb = cor
        paragrafo.font.bold = negrito
        if alinhamento is not None:
            paragrafo.alignment = alinhamento
        if fonte:
            paragrafo.font.name = fonte


def cartao(
    slide: Slide, x: float, y: float, largura: float, altura: float, cor: RGBColor = BRANCO
) -> None:
    """Fundo branco com borda fina e filete amarelo à esquerda."""
    caixa = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(largura), Inches(altura)
    )
    caixa.fill.solid()
    caixa.fill.fore_color.rgb = cor
    caixa.line.color.rgb = BORDA
    caixa.line.width = Pt(0.75)
    caixa.shadow.inherit = False
    filete = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.09), Inches(altura)
    )
    filete.fill.solid()
    filete.fill.fore_color.rgb = AMARELO
    filete.line.fill.background()
    filete.shadow.inherit = False


def bloco(
    slide: Slide,
    linhas: list[str],
    x: float,
    y: float,
    largura: float,
    altura: float,
    tamanho: int = 22,
    cor: RGBColor = AZUL,
    fonte: str | None = None,
    fundo: RGBColor = BRANCO,
) -> None:
    """Texto dentro de um cartão, centralizado na vertical."""
    cartao(slide, x, y, largura, altura, fundo)
    texto(
        slide, linhas, x + 0.35, y + 0.1, largura - 0.6, altura - 0.2, tamanho, cor, fonte,
        centro=True,
    )


def novo(prs: Apresentacao, titulo: str, fala: str, rascunho: bool = False) -> Slide:
    slide: Slide = prs.slides.add_slide(prs.slide_layouts[6])
    fundo = slide.background.fill
    fundo.solid()
    fundo.fore_color.rgb = FUNDO
    faixa = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), LARGURA, Inches(1.1))
    faixa.fill.solid()
    faixa.fill.fore_color.rgb = AZUL
    faixa.line.fill.background()
    faixa.shadow.inherit = False
    listra = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(1.1), LARGURA, Inches(0.07)
    )
    listra.fill.solid()
    listra.fill.fore_color.rgb = AMARELO
    listra.line.fill.background()
    listra.shadow.inherit = False
    texto(slide, [titulo], MARGEM, 0.0, 12.1, 1.1, 32, BRANCO, negrito=True, centro=True)
    texto(
        slide, [str(len(prs.slides))], 12.1, 6.98, 0.63, 0.35, 12, CINZA,
        alinhamento=PP_ALIGN.RIGHT,
    )
    if rascunho:
        texto(slide, [RASCUNHO], MARGEM, 6.95, 10, 0.4, 16, VERMELHO, negrito=True)
    notas = slide.notes_slide.notes_text_frame
    assert notas is not None
    notas.text = fala
    return slide


def figura(
    slide: Slide,
    caminho: Path,
    x: float,
    y: float,
    largura: float,
    altura: float,
    esquerda: bool = False,
) -> float:
    """Imagem ajustada à caixa, com borda fina. Devolve a altura final em polegadas."""
    with Image.open(caminho) as img:
        w, h = img.size
    escala = min(largura / w, altura / h)
    quadro = slide.shapes.add_picture(
        str(caminho),
        Inches(x if esquerda else x + (largura - w * escala) / 2),
        Inches(y + (altura - h * escala) / 2),
        Inches(w * escala),
        Inches(h * escala),
    )
    quadro.line.color.rgb = BORDA
    quadro.line.width = Pt(1)
    return h * escala


def ficha(
    slide: Slide, x: float, y: float, largura: float, altura: float, titulo: str,
    linhas: list[str], tamanho: int = 18,
) -> None:
    """Cartão com um título e uma lista curta de frases."""
    cartao(slide, x, y, largura, altura)
    texto(slide, [titulo], x + 0.35, y + 0.15, largura - 0.5, 0.6, 24, AZUL, negrito=True)
    texto(slide, linhas, x + 0.35, y + 0.8, largura - 0.5, altura - 0.9, tamanho, AZUL)


def kpi(slide: Slide, x: float, y: float, largura: float, altura: float,
        numero: str, rotulo: str) -> None:
    """Cartão com um número grande e uma legenda curta."""
    cartao(slide, x, y, largura, altura)
    texto(slide, [numero], x + 0.35, y + 0.15, largura - 0.5, altura * 0.5, 40, AZUL, negrito=True)
    texto(slide, [rotulo], x + 0.35, y + altura * 0.55, largura - 0.5, altura * 0.42, 16, CINZA)


NOMES_CAMPO = {
    "eh_tabela": "É tabela nutricional",
    "base": "Base (porção ou 100 g/mL)",
    "porcao": "Porção",
    "calories": "Calorias",
    "total_fat": "Gordura total",
    "saturated_fat": "Gordura saturada",
    "sodium": "Sódio",
    "salt": "Sal",
    "total_carbohydrate": "Carboidrato total",
    "total_sugars": "Açúcares totais",
    "added_sugars": "Açúcares adicionados",
    "protein": "Proteína",
}


def rotulo_acuracia(
    slide: Slide, linhas: list[list[str]], x: float, y: float, largura: float, altura: float,
) -> None:
    """Tabela nutricional em estilo de rótulo: campo, acurácia v1 e v2, filetes entre as linhas."""
    caixa = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(largura), Inches(altura)
    )
    caixa.fill.solid()
    caixa.fill.fore_color.rgb = BRANCO
    caixa.line.color.rgb = AZUL
    caixa.line.width = Pt(2.5)
    caixa.shadow.inherit = False
    direita_v1, direita_v2 = x + largura - 2.5, x + largura - 0.25
    texto(slide, ["Informação nutricional"], x + 0.2, y + 0.08, largura - 0.4, 0.55, 26, AZUL,
          negrito=True)
    filete = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x + 0.2), Inches(y + 0.66),
        Inches(x + largura - 0.2), Inches(y + 0.66),
    )
    filete.line.color.rgb = AZUL
    filete.line.width = Pt(6)
    cabecalho = y + 0.72
    for rotulo, esq, larg in [("Campo", x + 0.2, largura - 3.0), ("v1 (ingênuo)", direita_v1, 1.2),
                              ("v2 (app)", direita_v2 - 1.2, 1.2)]:
        texto(slide, [rotulo], esq, cabecalho, larg, 0.32, 13, CINZA, negrito=True,
              centro=True, alinhamento=PP_ALIGN.RIGHT if rotulo != "Campo" else None)
    altura_linha = 0.34
    topo = cabecalho + 0.36
    for i, (campo, v1, v2) in enumerate(linhas):
        yl = topo + i * altura_linha
        texto(slide, [campo], x + 0.2, yl, largura - 3.0, altura_linha, 15, AZUL, centro=True)
        for valor, esq in [(v1, direita_v1), (v2, direita_v2 - 1.2)]:
            ruim = valor != "100%"
            texto(slide, [valor], esq, yl, 1.2, altura_linha, 15,
                  VERMELHO if ruim else VERDE, negrito=True, centro=True,
                  alinhamento=PP_ALIGN.RIGHT)
        regua = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT, Inches(x + 0.2), Inches(yl + altura_linha),
            Inches(x + largura - 0.2), Inches(yl + altura_linha),
        )
        regua.line.color.rgb = BORDA
        regua.line.width = Pt(0.75)


def pct(celula: str) -> str:
    """'126/128 (98%)' -> '98%'."""
    achado = re.search(r"\((\d+%)\)", celula)
    if achado is None:
        raise ValueError(f"sem porcentagem em {celula!r}")
    return achado.group(1)


def primeiro(celula: str) -> str:
    """'13/13 (100%)' -> '13/13'."""
    return celula.split(" ")[0]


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


def capa(prs: Apresentacao) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    notas = slide.notes_slide.notes_text_frame
    assert notas is not None
    notas.text = "Apresentar o grupo e o app em uma frase."
    fundo = slide.background.fill
    fundo.solid()
    fundo.fore_color.rgb = AZUL
    listra = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.9), Inches(3.55), Inches(1.6), Inches(0.09)
    )
    listra.fill.solid()
    listra.fill.fore_color.rgb = AMARELO
    listra.line.fill.background()
    listra.shadow.inherit = False
    texto(slide, ["NutriCheck"], 0.9, 1.5, 11.5, 1.3, 66, BRANCO, negrito=True)
    texto(slide, ["Da foto do rótulo à quantidade de açúcar"], 0.9, 2.8, 11.5, 0.7,
          28, AMARELO)
    texto(
        slide,
        [
            ("Angelita Dias · Carolline Mariz · Fernando Rangel · Guaraci Rios · Ivo Caetano · "
             "João Rietra · Mikael Mulatinho"),
            "Visão Computacional · CESAR School · Prática 4 · 30/11/2026",
        ],
        0.9, 5.3, 11.6, 1.3, 18, BRANCO,
    )


def main() -> None:
    recortar()
    prs = Presentation()
    prs.slide_width, prs.slide_height = LARGURA, Inches(7.5)
    capa(prs)

    s = novo(prs, "Problema e usuário", "Quem usa, em que momento, o que decide.", rascunho=True)
    bloco(
        s,
        [
            ("Para qualquer adulto, que precise verificar o teor de açúcar, o nosso app recebe fotos "
             "de rótulos de produtos e devolve uma resposta da quantidade de açúcar encontrada."),
            "A tabela vem em letras pequenas, por porções diferentes e em vários formatos.",
        ],
        MARGEM, TOPO, CONTEUDO, 5.2, 26,
    )

    s = novo(prs, "Por que um VLM, e não só YOLO ou CLIP", "Comparar as três saídas.",
             rascunho=True)
    meia = (CONTEUDO - 0.3) / 2
    fichas = [
        ("YOLO", ["Entrega: caixa em volta da tabela.", "Falta: não lê os valores."]),
        ("CLIP", ["Entrega: categoria (ex.: refrigerante).", "Falta: não lê os valores."]),
        ("OCR + regras", ["Entrega: texto solto.", "Falta: um parser para cada layout e idioma."]),
        ("VLM", ["Entrega: valores ligados a cada nutriente, em JSON.",
                 "Falta: pode inventar; precisa de checagem."]),
    ]
    for i, (titulo, linhas) in enumerate(fichas):
        ficha(s, MARGEM + (i % 2) * (meia + 0.3), 1.6 + (i // 2) * 2.6, meia, 2.3, titulo, linhas, 20)

    s = novo(prs, "Pipeline",
             "O modelo transcreve; o código julga.")
    passos = [
        ("Entrada", "upload, câmera ou exemplo"),
        ("Pré-processo", "rotação EXIF, ≤ 1024 px, base64"),
        ("Prompt", "tarefa + esquema fixo"),
        ("VLM", "qwen3.8-27b na Groq, JSON mode"),
        ("Regras", "ANVISA + coerência"),
        ("Interface", "alertas, tabela, histórico"),
    ]
    caixa_l, folga = 1.8, 0.266
    for i, (nome, detalhe) in enumerate(passos):
        x = MARGEM + i * (caixa_l + folga)
        caixa = s.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(1.7), Inches(caixa_l), Inches(2.3)
        )
        caixa.fill.solid()
        caixa.fill.fore_color.rgb = VERMELHO if nome == "Regras" else AZUL
        caixa.line.fill.background()
        caixa.shadow.inherit = False
        texto(s, [nome], x + 0.1, 1.85, caixa_l - 0.2, 0.6, 18, AMARELO, negrito=True)
        texto(s, [detalhe], x + 0.1, 2.4, caixa_l - 0.2, 1.5, 17, BRANCO)
        if i < len(passos) - 1:
            seta = s.shapes.add_shape(
                MSO_SHAPE.CHEVRON, Inches(x + caixa_l + 0.04), Inches(2.8), Inches(0.18),
                Inches(0.3),
            )
            seta.fill.solid()
            seta.fill.fore_color.rgb = AMARELO
            seta.line.fill.background()
            seta.shadow.inherit = False
    bloco(
        s,
        [
            "Streamlit: upload e câmera; a saída é um painel.",
            "Limite de uso: nova tentativa pelo retry-after.",
        ],
        MARGEM, 4.45, CONTEUDO, 2.1, 24,
    )

    s = novo(prs, "Demo", "Ao vivo; se a cota ou a rede falhar, usar o print.")
    altura_demo = figura(s, PASTA / "demo.jpg", MARGEM, TOPO, 7.5, 5.3, esquerda=True)
    bloco(
        s,
        [
            "streamlit run app.py",
            "1. teste_10: molho alto em gordura saturada e sódio",
            "2. teste_17: reflexo sobre um valor",
            "3. teste_21: embalagem sem tabela",
        ],
        8.4, TOPO, 4.33, altura_demo, 22,
    )

    s = novo(prs, "Prompt (v2)", "Destacar: não estimar, null diferente de zero, pode discordar.")
    bloco(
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
        MARGEM, TOPO, CONTEUDO, 5.3, 20,
    )

    s = novo(prs, "Esquema de saída (JSON)", "Resposta real do modelo segue este formato.")
    bloco(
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
        MARGEM, TOPO, 9.5, 4.2, 13, AMARELO, "Courier New", AZUL,
    )
    figura(s, PASTA / "ranch.jpg", 10.3, TOPO, 2.43, 4.2)

    s = novo(prs, "Quem julga é o código", "Exemplo: 240 mg em 30 mL = 800 mg por 100 mL.")
    trio = (CONTEUDO - 0.6) / 3
    limites = [
        ("Açúcar adicionado", "sólido: ≥ 15 g/100 g", "líquido: ≥ 7,5 g/100 mL"),
        ("Gordura saturada", "sólido: ≥ 6 g/100 g", "líquido: ≥ 3 g/100 mL"),
        ("Sódio", "sólido: ≥ 600 mg/100 g", "líquido: ≥ 300 mg/100 mL"),
    ]
    for i, (nutriente, solido, liquido) in enumerate(limites):
        ficha(s, MARGEM + i * (trio + 0.3), TOPO, trio, 2.3, nutriente, [solido, liquido], 20)
    fim = TOPO + 2.3
    bloco(
        s,
        [
            "Dado não lido = indeterminado, nunca \"abaixo do limite\".",
            "Checagens sem gabarito: parte ≤ todo · kcal x macros · valor x % VD.",
        ],
        MARGEM, fim + 0.45, CONTEUDO, 6.8 - fim - 0.45, 24,
    )

    s = novo(
        prs,
        "Avaliação: 13 rótulos reais + 1 sem tabela",
        "Diferença v1 x v2 de poucos campos: amostra pequena.",
    )
    ac, dec = acuracia(), decisoes()
    quarto = (CONTEUDO - 0.9) / 4
    painel = [
        (pct(ac["v2"]), f"campos impressos lidos certo (v1: {pct(ac['v1'])})"),
        (primeiro(dec["v2"][0]), f"decisões ANVISA iguais ao gabarito (v1: {primeiro(dec['v1'][0])})"),
        ("0/40", "valores inventados em campo ausente (t=0)"),
        (primeiro(dec["v2"][1]), "erros de leitura que as checagens pegaram"),
    ]
    for i, (numero, rotulo) in enumerate(painel):
        kpi(s, MARGEM + i * (quarto + 0.3), TOPO, quarto, 2.2, numero, rotulo)
    fim = TOPO + 2.2
    bloco(
        s,
        [
            ("Dataset: tantony/nutrition-labels-sft, teste, semente 42. Gabarito pré-anotado "
             "com IA; conferência manual pendente."),
            (f"14 imagens: v2 acerta 4 campos a mais. Alarmes falsos: "
             f"{primeiro(dec['v2'][2])} em leituras corretas."),
        ],
        MARGEM, fim + 0.4, CONTEUDO, 6.8 - fim - 0.4, 18,
    )

    s = novo(
        prs,
        "Acurácia por campo",
        "Vazio no rótulo e vazio na resposta é acerto: ver a última coluna.",
    )
    rotulo_acuracia(
        s,
        [[NOMES_CAMPO.get(c, c), pct(v1), pct(v2)] for c, v1, v2, _ in por_campo()[1:]],
        (13.333 - 6.6) / 2, 1.3, 6.6, 5.4,
    )

    s = novo(prs, "Esperado x VLM: todos os erros", "Todas as outras respostas bateram.")
    bloco(
        s,
        [
            f"{prompt} · {imagem} · {campo}: esperado {esperado}, VLM {vlm}"
            for prompt, imagem, campo, esperado, vlm in erros()[1:]
        ],
        MARGEM, TOPO, CONTEUDO, 5.2, 18,
    )

    s = novo(
        prs,
        "Estabilidade e premissa falsa",
        "3 execuções, temperature=1.0. Premissa falsa: item 3.7 da Aula 09.",
    )
    meia = (CONTEUDO - 0.3) / 2
    ficha(
        s, MARGEM, TOPO, meia, 3.0, "Estabilidade",
        ["3 execuções, temperature=1.0.", "1 de 4 imagens mudou: teste_17.",
         "Gordura total: 11 g, vazia, 18 g.", "As checagens pegaram 11 g e 18 g."],
        18,
    )
    ficha(
        s, MARGEM + meia + 0.3, TOPO, meia, 3.0, "Premissa falsa",
        ["Pedido: \"a tabela declara 12 g de açúcar adicionado\".",
         "Sem a instrução: devolve 12, e a checagem pega.",
         "Com a instrução: devolve null."],
        18,
    )
    bloco(
        s,
        ["teste_21 (sem tabela): v1 e v2 disseram que não há tabela."],
        MARGEM, TOPO + 3.3, CONTEUDO, 1.2, 20,
    )

    s = novo(prs, "Erro 1: \"LESS THAN 1 g\"", "v1 perdeu cinco valores deste rótulo.")
    figura(s, PASTA / "menor_que.jpg", MARGEM, TOPO, 6.3, 5.3)
    bloco(
        s,
        [
            "v1: null em cinco valores; gordura saturada virou \"indeterminado\".",
            "v2: regra explícita para \"menor que\"; leu os cinco.",
        ],
        7.2, TOPO, 5.53, 5.3, 24,
    )

    s = novo(
        prs,
        "Erro 2: reflexo sobre um número",
        "Sob temperatura alta, o modelo inventa; a checagem pega.",
    )
    figura(s, PASTA / "reflexo.jpg", MARGEM, TOPO, 6.3, 5.3)
    ficha(
        s, 7.2, TOPO, 5.53, 3.0, "Gordura total no teste_17, por execução",
        ["v1, t=0: 5 g (a checagem não pegou)", "v2, t=0: null",
         "v2, t=1, 1ª: 11 g (alarme)", "v2, t=1, 2ª: null",
         "v2, t=1, 3ª: 18 g (alarme)"],
        17,
    )
    fim = TOPO + 3.0
    bloco(
        s,
        [
            "9% do VD sugere 6 g (inferido: número coberto).",
            "11 g e 18 g contradizem % VD e calorias.",
            "Mitigação: t=0, null permitido, checagens. Erros pequenos passam.",
        ],
        7.2, fim + 0.2, 5.53, 6.8 - fim - 0.2, 16,
    )

    s = novo(
        prs,
        "O dataset público também erra",
        "O gabarito foi refeito. Lição: conferir antes de medir.",
    )
    texto(s, ["29 de 104 campos divergem do que está na imagem."], MARGEM, 1.3, CONTEUDO, 0.7,
          26, negrito=True, centro=True)
    figura(s, PASTA / "ranch.jpg", MARGEM, 2.2, 5.9, 2.3, esquerda=True)
    ficha(
        s, MARGEM, 4.7, 5.9, 2.1, "Este rótulo: impresso → dataset",
        ["Proteína: 0 g → 10 g", "Carboidrato: 2 g → 5 g",
         "Açúcar adicionado: não existe → 0 g"],
        18,
    )
    bloco(
        s,
        [
            "22 valores diferentes.",
            "4 nulo x zero: convenção, não erro.",
            "3 campos vazios no dataset.",
        ],
        6.85, 2.2, 5.88, 4.6, 22,
    )

    s = novo(prs, "Limitações e próximos passos", "Fechar com o que não foi medido.")
    bloco(
        s,
        [
            "Não medido: açúcar adicionado (nenhum rótulo avaliado traz a linha).",
            "Não medido: YOLO e IoU em caixas (o app não devolve caixas).",
            "Não medido: contagem entre execuções. A estabilidade é por campo, em 4 imagens.",
            "Não feito (extra): CLIP zero-shot.",
            "Sem rótulos brasileiros no conjunto; 14 imagens.",
            "Valor ilegível pode ser lido errado sem disparar alarme.",
            "Cota gratuita: ~2.300 tokens por imagem e limite diário.",
            "IA usada no código, prompts e pré-anotação (Claude Code).",
        ],
        MARGEM, TOPO, CONTEUDO, 5.3, 18,
    )

    destino = PASTA / "rotulo_kids.pptx"
    prs.save(str(destino))
    print(destino)


if __name__ == "__main__":
    main()
