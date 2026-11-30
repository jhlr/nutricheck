"""Gera slides/rotulo_kids.pptx.

Os números vêm de avaliacao.csv, resultados/resumo.md e comparar.py (fotos novas).
Uso, na raiz do projeto: uv run --with python-pptx --with pillow python -m slides.gerar_slides
"""

import csv
import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast

from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData, ChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.presentation import Presentation as Apresentacao
from pptx.shapes.autoshape import Shape
from pptx.shapes.graphfrm import GraphicFrame
from pptx.slide import Slide
from pptx.util import Inches, Pt

import comparar
import regras
from prompts import V2

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "slides"
TINTA = RGBColor(0x14, 0x21, 0x3D)
VERMELHO = RGBColor(0xC8, 0x10, 0x2E)
AMARELO = RGBColor(0xF3, 0xB0, 0x33)
BRANCO = RGBColor(0xFF, 0xFF, 0xFF)
VERDE = RGBColor(0x1E, 0x7B, 0x3A)
FUNDO = RGBColor(0xF7, 0xF6, 0xF2)
BORDA = RGBColor(0xE2, 0xDF, 0xD6)
CINZA = RGBColor(0x5B, 0x64, 0x78)
REALCE = RGBColor(0xFD, 0xF1, 0xD8)
LARGURA = Inches(13.333)
MARGEM = 0.6
CONTEUDO = 12.13  # largura útil entre as margens
TOPO = 1.75  # primeiro y livre abaixo do título
BASE = 6.9  # último y útil

# origem, recorte em frações (esquerda, topo, direita, base), rotação em graus
RECORTES: dict[str, tuple[str, tuple[float, float, float, float], int]] = {
    "demo": ("prints/app_alto.png", (0.235, 0.06, 0.965, 0.48), 0),
    "biscoito_tabela": ("slides/fotos/biscoito.jpg", (0.02, 0.55, 0.5, 0.91), 0),
    "manteiga_tabela": ("slides/fotos/manteiga.jpg", (0.11, 0.375, 0.7, 0.615), 0),
    "ranch": ("exemplos/teste_10.jpg", (0.34, 0.25, 0.66, 1.0), 270),
    "reflexo": ("exemplos/teste_17.jpg", (0.0, 0.25, 0.75, 0.85), 0),
    "menor_que": ("exemplos/teste_09.jpg", (0.0, 0.0, 1.0, 1.0), 0),
}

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


# ---------- primitivas ----------


def texto(
    slide: Slide,
    linhas: Sequence[str],
    x: float,
    y: float,
    largura: float,
    altura: float,
    tamanho: int = 20,
    cor: RGBColor = TINTA,
    *,
    fonte: str | None = None,
    negrito: bool = False,
    meio: bool = False,
    alinhamento: PP_ALIGN | None = None,
    espaco: float = 0.45,
) -> None:
    quadro = slide.shapes.add_textbox(
        Inches(x), Inches(y), Inches(largura), Inches(altura)
    ).text_frame
    quadro.word_wrap = True
    quadro.margin_left = quadro.margin_right = 0
    if meio:
        quadro.vertical_anchor = MSO_ANCHOR.MIDDLE
    for i, linha in enumerate(linhas):
        paragrafo = quadro.paragraphs[0] if i == 0 else quadro.add_paragraph()
        paragrafo.text = linha
        paragrafo.space_after = Pt(tamanho * espaco if i < len(linhas) - 1 else 0)
        paragrafo.font.size = Pt(tamanho)
        paragrafo.font.color.rgb = cor
        paragrafo.font.bold = negrito
        if alinhamento is not None:
            paragrafo.alignment = alinhamento
        if fonte:
            paragrafo.font.name = fonte


def forma(
    slide: Slide,
    x: float,
    y: float,
    largura: float,
    altura: float,
    cor: RGBColor,
    borda: RGBColor | None = None,
    raio: float = 0.0,
) -> Shape:
    """Retângulo sem sombra; `raio` em polegadas arredonda os cantos."""
    tipo = MSO_SHAPE.ROUNDED_RECTANGLE if raio else MSO_SHAPE.RECTANGLE
    caixa = slide.shapes.add_shape(tipo, Inches(x), Inches(y), Inches(largura), Inches(altura))
    if raio:
        caixa.adjustments[0] = raio / min(largura, altura)
    caixa.fill.solid()
    caixa.fill.fore_color.rgb = cor
    if borda is None:
        caixa.line.fill.background()
    else:
        caixa.line.color.rgb = borda
        caixa.line.width = Pt(1)
    caixa.shadow.inherit = False
    return caixa


def cartao(
    slide: Slide,
    x: float,
    y: float,
    largura: float,
    altura: float,
    titulo: str,
    linhas: Sequence[str],
    tamanho: int = 18,
    destaque: RGBColor = AMARELO,
) -> None:
    """Cartão branco com barra de cor no topo, título e frases curtas."""
    forma(slide, x, y, largura, altura, BRANCO, BORDA, 0.1)
    forma(slide, x + 0.3, y + 0.24, 0.55, 0.08, destaque)
    texto(slide, [titulo], x + 0.3, y + 0.43, largura - 0.6, 0.45, 21, negrito=True)
    texto(slide, linhas, x + 0.3, y + 0.9, largura - 0.6, altura - 0.98, tamanho, CINZA,
          espaco=0.3)


def numero_grande(
    slide: Slide,
    x: float,
    y: float,
    largura: float,
    altura: float,
    numero: str,
    rotulo: str,
    cor: RGBColor = TINTA,
) -> None:
    forma(slide, x, y, largura, altura, BRANCO, BORDA, 0.1)
    texto(slide, [numero], x + 0.3, y + 0.15, largura - 0.5, altura * 0.55, 54, cor,
          negrito=True, meio=True)
    texto(slide, [rotulo], x + 0.3, y + altura * 0.66, largura - 0.5, altura * 0.3, 16, CINZA)


def faixa(
    slide: Slide, frase: str, y: float, altura: float = 0.85, tamanho: int = 20
) -> None:
    """Conclusão do slide em uma barra escura."""
    forma(slide, MARGEM, y, CONTEUDO, altura, TINTA, raio=0.1)
    texto(slide, [frase], MARGEM + 0.35, y, CONTEUDO - 0.7, altura, tamanho, BRANCO, meio=True)


def tabela(
    slide: Slide,
    linhas: Sequence[Sequence[str]],
    x: float,
    y: float,
    larguras: Sequence[float],
    altura_linha: float,
    tamanho: int = 16,
    cores: dict[tuple[int, int], RGBColor] | None = None,
    realcada: int | None = None,
) -> None:
    """Tabela nativa; a primeira linha é o cabeçalho."""
    grade = slide.shapes.add_table(
        len(linhas), len(larguras), Inches(x), Inches(y),
        Inches(sum(larguras)), Inches(altura_linha * len(linhas)),
    ).table
    grade.first_row = False
    grade.horz_banding = False
    for j, largura in enumerate(larguras):
        grade.columns[j].width = Inches(largura)
    for i, linha in enumerate(linhas):
        grade.rows[i].height = Inches(altura_linha)
        for j, valor in enumerate(linha):
            celula = grade.cell(i, j)
            celula.fill.solid()
            celula.fill.fore_color.rgb = TINTA if i == 0 else REALCE if i == realcada else BRANCO
            celula.vertical_anchor = MSO_ANCHOR.MIDDLE
            celula.margin_left = celula.margin_right = Inches(0.14)
            celula.margin_top = celula.margin_bottom = Inches(0)
            celula.text = valor
            paragrafo = celula.text_frame.paragraphs[0]
            paragrafo.font.size = Pt(tamanho)
            paragrafo.font.bold = i == 0 or j == 0
            paragrafo.font.color.rgb = (
                BRANCO if i == 0 else (cores or {}).get((i, j), TINTA)
            )


def figura(
    slide: Slide, caminho: Path, x: float, y: float, largura: float, altura: float
) -> None:
    """Imagem centralizada na caixa, com borda fina."""
    with Image.open(caminho) as img:
        w, h = img.size
    escala = min(largura / w, altura / h)
    quadro = slide.shapes.add_picture(
        str(caminho),
        Inches(x + (largura - w * escala) / 2),
        Inches(y + (altura - h * escala) / 2),
        Inches(w * escala),
        Inches(h * escala),
    )
    quadro.line.color.rgb = BORDA
    quadro.line.width = Pt(1)


def em_branco(prs: Apresentacao, fala: str, cor: RGBColor) -> Slide:
    slide: Slide = prs.slides.add_slide(prs.slide_layouts[6])
    fundo = slide.background.fill
    fundo.solid()
    fundo.fore_color.rgb = cor
    notas = slide.notes_slide.notes_text_frame
    assert notas is not None
    notas.text = fala
    return slide


def novo(prs: Apresentacao, secao: str, titulo: str, fala: str) -> Slide:
    slide = em_branco(prs, fala, FUNDO)
    forma(slide, 0, 0, 0.18, 7.5, TINTA)
    texto(slide, [secao.upper()], MARGEM, 0.35, 9, 0.3, 13, VERMELHO, negrito=True)
    texto(slide, [titulo], MARGEM, 0.66, CONTEUDO, 0.75, 34, negrito=True)
    texto(slide, [str(len(prs.slides))], 12.1, 7.05, 0.63, 0.3, 11, CINZA,
          alinhamento=PP_ALIGN.RIGHT)
    return slide


# ---------- dados ----------


def pct(parte: int, todo: int) -> str:
    return f"{parte / todo:.0%}"


def decimal(valor: float) -> str:
    return f"{valor:g}".replace(".", ",")


def avaliacao() -> list[dict[str, str]]:
    with (RAIZ / "avaliacao.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def acertos(versao: str, campo: str | None = None, impressos: bool = False) -> tuple[int, int]:
    sel = [
        x for x in avaliacao()
        if x["prompt"] == versao
        and (campo is None or x["campo"] == campo)
        and (not impressos or x["esperado"] != "")
    ]
    return sum(int(x["acertou"]) for x in sel), len(sel)


def decisoes() -> dict[str, list[str]]:
    resumo = (RAIZ / "resultados" / "resumo.md").read_text(encoding="utf-8")
    trecho = resumo.split("## O que chega ao usuário")[1].split("\n## ")[0]
    linhas = [li for li in trecho.splitlines() if li.startswith("|")][2:]
    celulas = [[c.strip() for c in li.strip("|").split("|")] for li in linhas]
    return {c[0]: [re.sub(r" \(.*", "", v) for v in c[1:]] for c in celulas}


def leitura_nova(foto: str) -> dict[str, Any]:
    caminho = comparar.LEITURAS / "qwen.json"
    dados: dict[str, Any] = json.loads(caminho.read_text(encoding="utf-8"))[foto]
    return dados


def linha_gabarito(foto: str) -> dict[str, str]:
    with comparar.GABARITO.open(encoding="utf-8") as f:
        return next(li for li in csv.DictReader(f) if li["arquivo_foto"] == foto)


# ---------- slides ----------


def capa(prs: Apresentacao) -> None:
    s = em_branco(prs, "Apresentar o grupo e o app em uma frase.", TINTA)
    texto(s, ["NutriCheck"], 0.8, 1.35, 7, 1.2, 66, BRANCO, negrito=True)
    texto(s, ["Da foto do rótulo à quantidade de açúcar"], 0.8, 2.65, 6.4, 1.0, 26, AMARELO)
    forma(s, 0.8, 3.85, 1.2, 0.09, VERMELHO)
    texto(
        s,
        ["Angelita Dias · Carolline Mariz · Fernando Rangel",
         "Guaraci Rios · Ivo Caetano · João Rietra · Mikael Mulatinho"],
        0.8, 5.4, 7, 0.8, 17, BRANCO, espaco=0.2,
    )
    texto(s, ["Visão Computacional · CESAR School · Prática 4 · 30/11/2026"],
          0.8, 6.4, 7, 0.4, 14, AMARELO)
    forma(s, 7.9, 1.35, 4.65, 4.9, BRANCO, raio=0.2)
    figura(s, PASTA / "biscoito_tabela.jpg", 8.15, 1.6, 4.15, 2.1)
    texto(s, ["Açúcares por porção de 30 g"], 8.2, 3.85, 4.05, 0.4, 18, CINZA,
          alinhamento=PP_ALIGN.CENTER)
    total = regras.nutriente(leitura_nova("IMG_20261129_182300.jpg"), "total_sugars")
    assert total is not None
    texto(s, [f"{decimal(total)} g"], 8.2, 4.3, 4.05, 1.6, 88, VERMELHO, negrito=True,
          meio=True, alinhamento=PP_ALIGN.CENTER)


def problema(prs: Apresentacao) -> None:
    s = novo(prs, "Proposta", "Problema e usuário", "Quem usa, em que momento, o que decide.")
    forma(s, MARGEM, TOPO, CONTEUDO, 2.2, TINTA, raio=0.15)
    texto(
        s,
        [("Para qualquer adulto, que precise verificar o teor de açúcar, o nosso app recebe "
          "fotos de rótulos de produtos e devolve uma resposta da quantidade de açúcar "
          "encontrada.")],
        MARGEM + 0.5, TOPO, CONTEUDO - 1.0, 2.2, 28, BRANCO, meio=True,
    )
    trio = (CONTEUDO - 0.6) / 3
    dores = [
        ("Letra pequena", "A tabela nutricional é difícil de ler."),
        ("Porções diferentes", "A porção muda de um produto para outro."),
        ("Layouts diferentes", "É preciso achar a linha certa e fazer a conta."),
    ]
    for i, (titulo, frase) in enumerate(dores):
        cartao(s, MARGEM + i * (trio + 0.3), 4.25, trio, 1.7, titulo, [frase], 17, VERMELHO)
    texto(s, [("Um app que lê a foto e responde direto ajuda pais e adultos a comparar "
               "produtos e controlar o consumo.")],
          MARGEM, 6.2, CONTEUDO, 0.6, 18, alinhamento=PP_ALIGN.CENTER)


def por_que_vlm(prs: Apresentacao) -> None:
    s = novo(prs, "Proposta", "Por que um VLM, e não só YOLO ou CLIP",
             "Comparar as saídas de cada abordagem.")
    tabela(
        s,
        [
            ["Abordagem", "O que entrega", "O que falta"],
            ["YOLO", "Caixa em volta da tabela", "Não lê nem entende os valores"],
            ["CLIP", "Categoria da imagem", "Não lê os valores"],
            ["OCR + regras", "Texto solto", "Um parser para cada layout e idioma"],
            ["VLM", "Valores ligados a cada nutriente, em JSON",
             "Pode inventar números: precisa de checagem"],
        ],
        MARGEM, TOPO, [2.4, 4.7, 5.03], 0.78, 19, realcada=4,
    )
    faixa(s, "Escolha: o VLM lê, e o código confere o que ele leu.", 6.0)


def pipeline(prs: Apresentacao) -> None:
    s = novo(prs, "App", "Pipeline", "O modelo transcreve; o código julga.")
    passos = [
        ("Entrada", "upload, câmera ou exemplo"),
        ("Pré-processo", "rotação EXIF, até 1024 px, base64"),
        ("Prompt", "tarefa + esquema fixo"),
        ("VLM", "qwen3.8-27b na Groq, JSON mode"),
        ("Validação", "JSON conferido contra o esquema"),
        ("Regras", "ANVISA e coerência"),
        ("Interface", "açúcar, alertas, tabela, histórico"),
    ]
    folga = 0.18
    largura = (CONTEUDO - folga * (len(passos) - 1)) / len(passos)
    for i, (nome, detalhe) in enumerate(passos):
        x = MARGEM + i * (largura + folga)
        codigo = nome in ("Validação", "Regras")
        forma(s, x, TOPO, largura, 2.75, VERMELHO if codigo else TINTA, raio=0.12)
        texto(s, [str(i + 1)], x + 0.14, TOPO + 0.12, 0.6, 0.55, 28, AMARELO, negrito=True)
        texto(s, [nome], x + 0.14, TOPO + 0.85, largura - 0.2, 0.4, 16, BRANCO, negrito=True)
        texto(s, [detalhe], x + 0.14, TOPO + 1.4, largura - 0.24, 1.25, 15, BRANCO)
    meia = (CONTEUDO - 0.3) / 2
    cartao(s, MARGEM, 4.85, meia, 1.95, "Por que Streamlit",
           ["Queremos testar e validar uma ideia: o Streamlit vence na velocidade de criação."])
    cartao(s, MARGEM + meia + 0.3, 4.85, meia, 1.95, "Limite de uso",
           ["Quando a API recusa por cota, o app espera o retry-after e tenta de novo."])


def demo(prs: Apresentacao) -> None:
    s = novo(prs, "App", "Demo ao vivo",
             "streamlit run app.py. Se a cota ou a rede falhar, usar os prints da pasta prints.")
    figura(s, PASTA / "demo.jpg", MARGEM, TOPO, 8.2, BASE - TOPO)
    casos = [
        ("1 · Biscoito", "Enviar slides/fotos/biscoito.jpg: 11 g na porção."),
        ("2 · Reflexo", "Exemplo teste_17: valor coberto pelo brilho."),
        ("3 · Sem tabela", "Exemplo teste_21: o modelo diz que não há tabela."),
    ]
    for i, (titulo, frase) in enumerate(casos):
        cartao(s, 9.1, TOPO + i * 1.75, 3.63, 1.6, titulo, [frase], 16)


def prompt(prs: Apresentacao) -> None:
    s = novo(prs, "Modelo", "Prompt (v2)",
             "Destacar: não estimar, null diferente de zero, pode discordar do pedido.")
    forma(s, MARGEM, TOPO, 5.7, BASE - TOPO, TINTA, raio=0.15)
    texto(s, ["Sistema"], MARGEM + 0.35, TOPO + 0.25, 5, 0.4, 18, AMARELO, negrito=True)
    assert V2.sistema is not None
    texto(s, [V2.sistema], MARGEM + 0.35, TOPO + 0.85, 5.0, 4.1, 20, BRANCO)
    regras_prompt = [
        "Coluna por porção; só 100 g/mL: base = \"100g\" ou \"100ml\".",
        "Não trocar o valor pelo % VD.",
        "\"<1\" fica como texto \"<1\".",
        "Sem linha de açúcar adicionado: null.",
        "Sal e sódio separados, sem converter.",
        "Calorias em kcal, nunca kJ.",
    ]
    texto(s, ["Usuário: esquema JSON + regras"], 6.7, TOPO + 0.05, 6, 0.4, 18, VERMELHO,
          negrito=True)
    for i, regra in enumerate(regras_prompt):
        y = TOPO + 0.65 + i * 0.76
        forma(s, 6.7, y, 6.03, 0.64, BRANCO, BORDA, 0.1)
        texto(s, [regra], 6.95, y, 5.6, 0.64, 17, meio=True)


def esquema_json(prs: Apresentacao) -> None:
    s = novo(prs, "Modelo", "Esquema de saída (JSON)",
             "Resposta real do qwen para a foto do biscoito, abreviada.")
    d = leitura_nova("IMG_20261129_182300.jpg")

    def item(nome: str) -> str:
        return f'    "{nome}": {json.dumps(d["nutrients"][nome], ensure_ascii=False)},'

    corpo = "\n".join([
        "{",
        f'  "eh_tabela_nutricional": {json.dumps(d["eh_tabela_nutricional"])},',
        f'  "serving_size": {json.dumps(d["serving_size"], ensure_ascii=False)},',
        f'  "base": {json.dumps(d["base"])},',
        f'  "calories": {json.dumps(d["calories"])},',
        '  "nutrients": {',
        item("total_sugars"), item("added_sugars"), item("saturated_fat"), item("sodium"),
        "    ...",
        "  }",
        "}",
    ])
    forma(s, MARGEM, TOPO, 8.7, BASE - TOPO, TINTA, raio=0.15)
    texto(s, [corpo], MARGEM + 0.3, TOPO + 0.2, 8.3, BASE - TOPO - 0.4, 13, AMARELO,
          fonte="Courier New", meio=True)
    figura(s, PASTA / "biscoito_tabela.jpg", 9.55, TOPO, 3.18, 1.95)
    cartao(s, 9.55, 3.9, 3.18, 3.0, "Validado no código",
           ["esquema.py confere o formato.", "Fora dele, o app mostra o erro.",
            "null é permitido: valor não lido."], 16)


def julgamento(prs: Apresentacao) -> None:
    d = leitura_nova("IMG_20261129_182300.jpg")
    avaliada = next(a for a in regras.avaliar_alto_em(d) if a.nutriente == "added_sugars")
    valor = regras.nutriente(d, "added_sugars")
    porcao = regras.base_da_tabela(d)
    assert valor is not None and porcao is not None and avaliada.por_100 is not None
    s = novo(prs, "App", "Quem julga é o código", "Limites da RDC 429/2020 e IN 75/2020.")
    trio = (CONTEUDO - 0.6) / 3
    for i, (nome, limites) in enumerate(regras.ALTO_EM.items()):
        n = regras.NUTRIENTES[nome]
        x = MARGEM + i * (trio + 0.3)
        forma(s, x, TOPO, trio, 2.4, BRANCO, BORDA, 0.1)
        texto(s, [n.rotulo], x + 0.3, TOPO + 0.2, trio - 0.5, 0.4, 20, negrito=True)
        texto(s, [f"≥ {decimal(limites.solido)} {n.unidade}"], x + 0.3, TOPO + 0.65,
              trio - 0.5, 0.8, 40, VERMELHO, negrito=True, meio=True)
        texto(s, ["por 100 g (sólido)",
                  f"líquido: ≥ {decimal(limites.liquido)} {n.unidade} por 100 mL"],
              x + 0.3, TOPO + 1.55, trio - 0.5, 0.8, 16, CINZA, espaco=0.2)
    faixa(
        s,
        f"Biscoito: {decimal(valor)} g em {decimal(porcao.quantidade)} g = "
        f"{decimal(avaliada.por_100)} g por 100 g, acima de {decimal(avaliada.limite)} g: "
        "alto em açúcar adicionado.",
        4.35, 0.8, 19,
    )
    meia = (CONTEUDO - 0.3) / 2
    cartao(s, MARGEM, 5.35, meia, 1.55, "Dado não lido",
           ["Indeterminado, nunca \"abaixo do limite\"."], 16)
    cartao(s, MARGEM + meia + 0.3, 5.35, meia, 1.55, "Checagens sem gabarito",
           ["Parte ≤ todo · kcal x macros · valor x % VD."], 16)


def lote_antigo(prs: Apresentacao) -> None:
    s = novo(prs, "Avaliação 1 · prompt v1 x v2", "13 rótulos públicos + 1 sem tabela",
             "Fórmula do enunciado: respostas certas / nº de imagens, por campo. "
             "Vazio no rótulo e vazio na resposta é acerto.")
    campos = list(dict.fromkeys(x["campo"] for x in avaliacao()))
    linhas = [["Campo", "v1", "v2"]]
    cores: dict[tuple[int, int], RGBColor] = {}
    for i, campo in enumerate(campos, start=1):
        celulas = [NOMES_CAMPO.get(campo, campo)]
        for j, versao in enumerate(("v1", "v2"), start=1):
            certos, imagens = acertos(versao, campo)
            celulas.append(f"{certos}/{imagens}")
            cores[(i, j)] = VERDE if certos == imagens else VERMELHO
        linhas.append(celulas)
    tabela(s, linhas, MARGEM, TOPO, [3.5, 1.25, 1.25], 0.39, 14, cores)
    v1, v2 = acertos("v1", impressos=True), acertos("v2", impressos=True)
    dec = decisoes()
    meia = 2.88
    painel = [
        (pct(*v2), f"campos impressos certos no v2 (v1: {pct(*v1)})"),
        (dec["v2"][0], f"decisões ANVISA iguais ao gabarito (v1: {dec['v1'][0]})"),
        ("0/40", "valores inventados em campo ausente (t=0)"),
        (dec["v2"][1], "fotos com erro que as checagens pegaram"),
    ]
    for i, (numero, rotulo) in enumerate(painel):
        numero_grande(s, 6.9 + (i % 2) * (meia + 0.07), TOPO + (i // 2) * 2.05, meia, 1.9,
                      numero, rotulo)
    texto(s, [("Dataset tantony/nutrition-labels-sft (teste, semente 42). Gabarito pré-anotado "
               "com IA e conferido à mão. Amostra pequena: v2 acerta "
               f"{v2[0] - v1[0]} campos a mais.")],
          6.9, 5.95, 5.83, 0.9, 15, CINZA)


def erros_antigos(prs: Apresentacao) -> None:
    s = novo(prs, "Avaliação 1", "Esperado x VLM: todos os erros",
             "Todas as outras respostas do lote bateram.")
    linhas = [["Imagem", "Prompt", "Campo", "Esperado", "VLM"]]
    for x in avaliacao():
        if x["acertou"] == "0":
            linhas.append([
                x["imagem"], x["prompt"], NOMES_CAMPO.get(x["campo"], x["campo"]),
                x["esperado"].replace(".", ","), x["vlm"].replace(".", ",") or "vazio",
            ])
    tabela(s, linhas, MARGEM, TOPO, [2.6, 1.5, 4.03, 2.0, 2.0], 0.52, 17)


def fotos_novas(prs: Apresentacao) -> None:
    resultado = comparar.comparar()
    qwen, haiku = (comparar.total(resultado[m]) for m in comparar.MODELOS)
    alarmes = comparar.alarmes()
    s = novo(prs, "Avaliação 2 · fotos do grupo", "32 rótulos brasileiros",
             "Gabarito da planilha do grupo. Uma rodada por modelo.")
    trio = (CONTEUDO - 0.6) / 3
    painel = [
        (pct(qwen["acerto"], qwen.total()),
         f"qwen (app): {qwen['acerto']} de {qwen.total()} campos certos, {qwen['erro']} erros",
         TINTA),
        (pct(haiku["acerto"], haiku.total()),
         (f"Haiku (comparação): {haiku['acerto']} de {haiku.total()} certos, "
          f"{haiku['erro']} erros"), CINZA),
        ("{} de {}".format(*alarmes["com_erro"]),
         "fotos com erro do qwen em que as checagens dispararam", VERDE),
    ]
    for i, (numero, rotulo, cor) in enumerate(painel):
        numero_grande(s, MARGEM + i * (trio + 0.3), TOPO, trio, 2.15, numero, rotulo, cor)
    meia = (CONTEUDO - 0.3) / 2
    cartao(
        s, MARGEM, 4.15, meia, 2.8, "Como ler",
        ["6 campos por foto. Acerto: diferença de até 0,5 ou 5%.",
         (f"Nulo x zero (qwen {qwen['nulo_zero']}, Haiku {haiku['nulo_zero']}): campo vazio "
          "onde o rótulo traz zero; não conta como acerto nem erro."),
         "As checagens também dispararam em {} de {} fotos sem erro nos 6 campos.".format(
             *alarmes["sem_erro"])],
        15,
    )
    cartao(
        s, MARGEM + meia + 0.3, 4.15, meia, 2.8, "Gabarito",
        ["Planilha anotada pelo grupo, com valores por porção.",
         "15 células ajustadas à porção depois de conferidas nas fotos.",
         "Conferência pontual, não da planilha inteira."],
        15,
    )


def grafico_campos(prs: Apresentacao) -> None:
    resultado = comparar.comparar()
    s = novo(prs, "Avaliação 2", "Acertos por campo, em 32 fotos",
             "O que sobra até 32 é erro ou nulo x zero.")
    dados = CategoryChartData()
    dados.categories = list(comparar.CAMPOS)
    for modelo, nome in zip(comparar.MODELOS, ("qwen (app)", "Haiku (comparação)")):
        dados.add_series(nome, [resultado[modelo][c]["acerto"] for c in comparar.CAMPOS])
    # a anotação da python-pptx erra os dois lados: aceita CategoryChartData e devolve GraphicFrame
    quadro = s.shapes.add_chart(
        XL_CHART_TYPE.BAR_CLUSTERED, Inches(MARGEM), Inches(TOPO - 0.2),
        Inches(CONTEUDO), Inches(BASE - TOPO + 0.2), cast(ChartData, dados),
    )
    grafico = cast(GraphicFrame, quadro).chart
    grafico.font.size = Pt(16)
    grafico.font.color.rgb = TINTA
    grafico.has_legend = True
    grafico.legend.position = XL_LEGEND_POSITION.TOP
    grafico.legend.include_in_layout = False
    grafico.category_axis.reverse_order = True
    grafico.category_axis.format.line.color.rgb = BORDA
    eixo = grafico.value_axis
    eixo.minimum_scale, eixo.maximum_scale = 0, 32
    eixo.visible = False
    eixo.has_major_gridlines = False
    desenho = grafico.plots[0]
    desenho.gap_width, desenho.overlap = 45, -5
    desenho.has_data_labels = True
    desenho.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    desenho.data_labels.number_format = "0"
    desenho.data_labels.number_format_is_linked = False
    for serie, cor in zip(desenho.series, (VERMELHO, RGBColor(0xA9, 0xB1, 0xC2))):
        serie.format.fill.solid()
        serie.format.fill.fore_color.rgb = cor


def erro_coluna(prs: Apresentacao) -> None:
    foto = "IMG_20261129_181842.jpg"
    lido, certo = leitura_nova(foto), linha_gabarito(foto)
    s = novo(prs, "Erro 1 · fotos do grupo", "Leu a coluna errada",
             "Também no cup ramen: trocou proteína com gordura total, e a checagem do % VD pegou.")
    figura(s, PASTA / "manteiga_tabela.jpg", MARGEM, TOPO, 5.9, BASE - TOPO)
    linhas = [["Manteiga (porção 10 g)", "Porção", "VLM leu"]]
    for rotulo, valor, coluna in (
        ("Calorias (kcal)", regras.numero(lido["calories"]), "valor_energetico_kcal"),
        ("Gordura total (g)", regras.nutriente(lido, "total_fat"), "gorduras_totais_g"),
        ("Sódio (mg)", regras.nutriente(lido, "sodium"), "sodio_mg"),
    ):
        assert valor is not None
        linhas.append([rotulo, certo[coluna].replace(".", ","), decimal(valor)])
    tabela(s, linhas, 6.85, TOPO, [3.0, 1.44, 1.44], 0.55, 17,
           {(i, 2): VERMELHO for i in range(1, 4)})
    cartao(
        s, 6.85, 4.2, 5.88, 2.7, "O que aconteceu",
        ["Usou os valores por 100 g, contra a regra 1 do prompt.",
         (f"As checagens dispararam {len(regras.inconsistencias(lido))} alertas: o % VD do "
          "rótulo é por porção."),
         "O app mostra o aviso antes do resultado."],
        17, VERDE,
    )


def erro_reflexo(prs: Apresentacao) -> None:
    s = novo(prs, "Erro 2", "Reflexo sobre um número",
             "Sob temperatura alta, o modelo inventa; a checagem pega os valores grandes.")
    figura(s, PASTA / "reflexo.jpg", MARGEM, TOPO, 6.3, BASE - TOPO)
    tabela(
        s,
        [["Execução (gordura total)", "VLM", "Alarme"],
         ["v1, t=0", "5 g", "não"], ["v2, t=0", "vazio", "—"],
         ["v2, t=1, 1ª", "11 g", "sim"], ["v2, t=1, 2ª", "vazio", "—"],
         ["v2, t=1, 3ª", "18 g", "sim"]],
        7.2, TOPO, [3.03, 1.25, 1.25], 0.42, 15,
    )
    cartao(
        s, 7.2, 4.5, 5.53, 2.45, "Mitigação",
        ["t=0, null permitido e checagens. Erros pequenos ainda passam.",
         "9% do VD sugere 6 g (inferido: o número está coberto)."],
        16, VERDE,
    )


def erro_menor_que(prs: Apresentacao) -> None:
    s = novo(prs, "Erro 3", "\"LESS THAN 1 g\" virava vazio",
             "Erro corrigido pelo prompt: v1 perdeu cinco valores, v2 leu os cinco.")
    figura(s, PASTA / "menor_que.jpg", MARGEM, TOPO, 6.3, BASE - TOPO)
    cartao(s, 7.2, TOPO, 5.53, 2.35, "v1 (ingênuo)",
           ["null em cinco valores deste rótulo.",
            "Gordura saturada virou \"indeterminado\"."], 19, VERMELHO)
    cartao(s, 7.2, 4.55, 5.53, 2.35, "v2 (app)",
           ["Regra explícita para \"menor que\".", "Leu os cinco valores."], 19, VERDE)


def estabilidade(prs: Apresentacao) -> None:
    s = novo(prs, "Limites do VLM", "Estabilidade e premissa falsa",
             "3 execuções, temperature=1.0. Premissa falsa: item 3.7 da Aula 09.")
    meia = (CONTEUDO - 0.3) / 2
    numero_grande(s, MARGEM, TOPO, meia, 1.9, "1 de 4",
                  "imagens mudou entre 3 execuções com temperature=1.0")
    numero_grande(s, MARGEM + meia + 0.3, TOPO, meia, 1.9, "12 g",
                  "aceitos sem instrução de sistema, numa tabela sem essa linha", VERMELHO)
    cartao(s, MARGEM, 3.85, meia, 2.0, "teste_17",
           ["Gordura total: 11 g, vazia, 18 g.", "As checagens pegaram 11 g e 18 g."], 17)
    cartao(s, MARGEM + meia + 0.3, 3.85, meia, 2.0, "Com a instrução de sistema",
           ["Devolve null.", "Uma execução por configuração: sinal, não taxa."], 17, VERDE)
    faixa(s, "teste_21 (embalagem sem tabela): v1 e v2 disseram que não há tabela.", 6.05)


def dataset(prs: Apresentacao) -> None:
    s = novo(prs, "Lição", "O dataset público diverge do rótulo",
             "Conferir a anotação antes de medir.")
    numero_grande(s, MARGEM, TOPO, 5.2, 2.4, "29 de 104",
                  "campos do dataset divergem do gabarito conferido", VERMELHO)
    cartao(s, MARGEM, 4.4, 5.2, 2.5, "Neste rótulo (impresso → dataset)",
           ["Proteína: 0 → 10 g.", "Carboidrato: 2 → 5 g.",
            "Açúcar adicionado: não existe → 0 g."], 18, VERMELHO)
    figura(s, PASTA / "ranch.jpg", 6.1, TOPO, 6.63, BASE - TOPO)


def limitacoes(prs: Apresentacao) -> None:
    s = novo(prs, "Fechamento", "Limitações e próximos passos",
             "Fechar com o que não foi medido.")
    meia = (CONTEUDO - 0.3) / 2
    cartao(
        s, MARGEM, TOPO - 0.1, meia, 4.65, "Limitações",
        ["Amostras pequenas; fotos do grupo com uma rodada por modelo.",
         "Não medido: YOLO e IoU em caixas (o app não devolve caixas).",
         "Não medido: estabilidade de contagem. Medimos por campo, em 4 imagens.",
         "Valor ilegível pode ser lido errado sem disparar alarme.",
         "Cota gratuita: milhares de tokens por foto e limite diário.",
         "Não substitui orientação profissional."],
        16, VERMELHO,
    )
    cartao(
        s, MARGEM + meia + 0.3, TOPO - 0.1, meia, 4.65, "Próximos passos",
        ["Cobrar a coluna por porção quando a tabela tem as duas.",
         "Ampliar a conferência da planilha e repetir a rodada algumas vezes.",
         "CLIP zero-shot em um campo categórico (extra do enunciado)."],
        17, VERDE,
    )
    faixa(s, "Uso de IA: código, prompts, slides e pré-anotação com apoio do Claude Code; "
             "leitura das tabelas por Qwen (app) e Claude Haiku (comparação).", 6.42, 0.58, 13)


def main() -> None:
    recortar()
    prs = Presentation()
    prs.slide_width, prs.slide_height = LARGURA, Inches(7.5)
    for montar in (
        capa, problema, por_que_vlm, pipeline, demo, prompt, esquema_json, julgamento,
        lote_antigo, erros_antigos, fotos_novas, grafico_campos, erro_coluna, erro_reflexo,
        erro_menor_que, estabilidade, dataset, limitacoes,
    ):
        montar(prs)
    destino = PASTA / "rotulo_kids.pptx"
    prs.save(str(destino))
    print(destino)


if __name__ == "__main__":
    main()
