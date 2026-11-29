# Rótulo Kids — Prática 4, Visão Computacional (CESAR School)

Grupo: Angelita Dias, Carolline Mariz, Fernando Rangel, Guaraci Rios, Ivo Caetano, João Rietra,
Mikael Mulatinho.

> Os trechos marcados **[GRUPO]** são a proposta autoral: o enunciado exige que sejam escritos pelo
> grupo. Apague este aviso e os marcadores ao preencher.

## Problema e usuário

**[GRUPO]** Uma frase no formato "Para <usuário>, que precisa <tarefa>, o app recebe <imagem> e
devolve <saída>", e um parágrafo sobre por que isso importa.

## Por que um VLM (e não só YOLO ou CLIP)

**[GRUPO]**

## Como funciona

foto → pré-processo (≤ 1024 px, base64) → prompt com esquema JSON → VLM → validação e regras em
código → interface

A resposta é validada contra o esquema fixo (`esquema.py`); fora dele o app mostra o erro. O modelo
só transcreve a tabela. Quem julga é `regras.py`:

| regra | fonte |
|---|---|
| "alto em" açúcar adicionado, gordura saturada e sódio, por 100 g ou mL | ANVISA RDC 429/2020 e IN 75/2020 |
| açúcar adicionado não recomendado antes de 2 anos | Guia Alimentar para Crianças Brasileiras Menores de 2 Anos (MS, 2019) |
| checagens de coerência: parte ≤ todo, calorias x macronutrientes, valor x % VD | aritmética do rótulo |

Dado não lido aparece como "indeterminado", nunca como "abaixo do limite".

## Modelo e API

`qwen/qwen3.8-27b` via [Groq](https://console.groq.com/docs/vision), em JSON mode e sem
raciocínio (`reasoning_effort="none"`).

Interface em Streamlit. **[GRUPO]** justificativa da escolha.

### Relação com o notebook da Aula 09

`vlm_client.py` usa os mesmos nomes e o mesmo fluxo (`img_para_data_url`, `perguntar_vlm`,
`extrair_json`, mesmo modelo, até 1024 px). Diferenças: uma imagem por chamada, correção de rotação
EXIF, retorno com contagem de tokens, espera pelo `retry-after` da API, `temperature=0` por padrão e
erros convertidos em mensagem para o usuário.

## Como rodar

Requer Python 3.11 ou mais novo.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python baixar_dados.py
streamlit run app.py
```

Antes do último comando, cole a chave da Groq em `.env`. No Windows, ative com
`.venv\Scripts\activate`.

## Avaliação

```bash
python avaliar.py
```

Gera `avaliacao.csv` e `resultados/resumo.md`: acurácia por campo (prompt ingênuo `v1` contra o
`v2` do app), valores inventados, concordância da decisão final, o que as checagens denunciam e
estabilidade em 3 execuções com `temperature=1.0`.

Dados: split de teste de
[tantony/nutrition-labels-sft](https://huggingface.co/datasets/tantony/nutrition-labels-sft), que
não declara licença (por isso as imagens não são versionadas). A anotação pública tem erros, então
o gabarito (`exemplos/gabarito.csv`, 13 rótulos reais e 1 controle sem tabela) foi pré-anotado com
IA a partir das imagens. **[GRUPO]** registrar quais linhas foram conferidas à mão.

## Resultados (14 imagens, 29/11/2026)

| medida | v1 (ingênuo) | v2 (app) |
|---|---|---|
| campos impressos lidos certo | 122/128 (95%) | 126/128 (98%) |
| decisão ANVISA igual à do gabarito | 12/13 | 13/13 |
| valores inventados em campo ausente, `temperature=0` | 0/40 | 0/40 |

- Estabilidade (v2, `temperature=1.0`, 4 imagens, 3 execuções): só `teste_17` mudou, com a gordura
  total coberta por reflexo lida como 11 g, vazia e 18 g. As checagens denunciaram 11 g e 18 g.
- Premissa falsa (pedido com "12 g de açúcares adicionados" numa tabela que não tem essa linha):
  sem instrução de sistema o VLM aceitou e devolveu 12; com a instrução devolveu `null`. A checagem
  aritmética (açúcar adicionado maior que açúcar total) pega o 12 e não pega o `null`. Uma execução
  por configuração, então é um sinal, não uma taxa.
- A anotação pública do dataset diverge do gabarito em 29 de 104 campos.
- Tabela completa e lista de erros: [resultados/resumo.md](resultados/resumo.md).

![App](prints/app_alto.png)

Slides: [slides/rotulo_kids.pptx](slides/rotulo_kids.pptx), gerados por `slides/gerar_slides.py`
(`uv run --with python-pptx --with pillow python -m slides.gerar_slides`).

## Limitações

- Nenhum rótulo do conjunto de avaliação traz a linha de açúcar adicionado: essa regra não foi
  medida.
- O conjunto é pequeno e não tem rótulos brasileiros.
- Não substitui orientação profissional.

**[GRUPO]** Erros observados e o que foi feito para reduzi-los (partir de `resultados/resumo.md`).

## Declaração de uso de IA

O código, os prompts, a pré-anotação do gabarito e as seções técnicas deste README foram gerados
com ajuda de IA (Claude Code). **[GRUPO]** declarar o que foi conferido à mão e o que foi escrito
pelo grupo.
