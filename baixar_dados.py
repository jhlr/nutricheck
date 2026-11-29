"""Baixa o split de teste do dataset e sorteia as imagens de avaliação (semente fixa).

Dataset: https://huggingface.co/datasets/tantony/nutrition-labels-sft (sem licença declarada,
por isso as imagens não são versionadas: este script as recria).
"""

import io
import json
import random
import urllib.request
from pathlib import Path

import pyarrow.parquet as pq
from PIL import Image

RAIZ = Path(__file__).parent
# revisão fixa: o sorteio e o gabarito dependem da ordem das linhas
REVISAO = "870dccc2471da902e002deeb7d3c159a779d0548"
URL = (
    "https://huggingface.co/datasets/tantony/nutrition-labels-sft/resolve/"
    f"{REVISAO}/data/test-00000-of-00001.parquet"
)
PARQUET = RAIZ / "dados" / "test.parquet"
EXEMPLOS = RAIZ / "exemplos"
SEMENTE = 42
TOTAL = 20


def main() -> None:
    if not PARQUET.exists():
        PARQUET.parent.mkdir(exist_ok=True)
        parcial = PARQUET.with_suffix(".parcial")
        urllib.request.urlretrieve(URL, parcial)
        parcial.rename(PARQUET)

    linhas = pq.read_table(PARQUET).to_pylist()
    reais = [i for i, linha in enumerate(linhas) if linha["source"] == "real"]
    sorteadas = random.Random(SEMENTE).sample(reais, TOTAL)

    EXEMPLOS.mkdir(exist_ok=True)
    gabarito: dict[str, object] = {}
    for numero, indice in enumerate(sorteadas, start=1):
        nome = f"teste_{numero:02d}.jpg"
        imagem = Image.open(io.BytesIO(linhas[indice]["image"]["bytes"])).convert("RGB")
        imagem.save(EXEMPLOS / nome, quality=95)
        gabarito[nome] = {
            "linha_no_dataset": indice,
            "dados": json.loads(linhas[indice]["ground_truth"]),
        }

    # controle negativo: a frente de uma embalagem, sem tabela nutricional
    base = Image.open(EXEMPLOS / "teste_05.jpg")
    base.crop((0, 0, base.width, int(base.height * 0.17))).save(
        EXEMPLOS / f"teste_{TOTAL + 1}.jpg", quality=95
    )

    destino = EXEMPLOS / "gabarito_dataset.json"
    destino.write_text(json.dumps(gabarito, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(reais)} imagens reais no split; {TOTAL} salvas em {EXEMPLOS}")


if __name__ == "__main__":
    main()
