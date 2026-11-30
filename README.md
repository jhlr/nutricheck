# NutriCheck — Prática 4, Visão Computacional (CESAR School)

Grupo: Angelita Dias, Carolline Mariz, Fernando Rangel, Guaraci Rios, Ivo Caetano, João Rietra,
Mikael Mulatinho.

> Os trechos marcados **[GRUPO]** são a proposta autoral: o enunciado exige que sejam escritos pelo
> grupo. Apague este aviso e os marcadores ao preencher.

## Problema e usuário

Para qualquer adulto, que precise verificar o teor de açúcar, o nosso app recebe fotos de rótulos de
produtos e devolve uma resposta da quantidade de açúcar encontrada.

A tabela nutricional é difícil de ler: letra pequena, porções que mudam de um produto para outro e layouts diferentes. Para saber quanto açúcar tem num produto, é preciso achar a linha certa e fazer a conta. Um app que lê a foto e responde direto ajuda pais e adultos a comparar produtos e controlar o consumo.

## Por que um VLM (e não só YOLO ou CLIP)

O YOLO consegue ler a caixa do rótulo, mas não lê nem entende os valores. O CLIP consegue classificar, mas também não lê os valores; ele só analisa os valores quando eles são achados. Por isso, com o VLM, podemos entregar valores ligados a cada nutriente. Porém, ele pode alucinar e inventar números, então é preciso uma checagem.

## Como funciona

foto → pré-processo (≤ 1024 px, base64) → prompt com esquema JSON → VLM → validação e regras em
código → interface

A resposta é validada contra o esquema fixo (`esquema.py`); fora dele o app mostra o erro. O modelo
só transcreve a tabela. Quem julga é `regras.py`:

| regra | fonte |
|---|---|
| "alto em" açúcar adicionado, gordura saturada e sódio, por 100 g ou mL | ANVISA RDC 429/2020 e IN 75/2020 |
| checagens de coerência: parte ≤ todo, calorias x macronutrientes, valor x % VD | aritmética do rótulo |

Dado não lido aparece como "indeterminado", nunca como "abaixo do limite".

## Modelo e API

`qwen/qwen3.8-27b` via [Groq](https://console.groq.com/docs/vision), em JSON mode e sem
raciocínio (`reasoning_effort="none"`).

Interface em Streamlit. Como queremos testar e validar uma ideia, o Streamlit vence na velocidade de criação comparado a outras ferramentas.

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
IA a partir das imagens. Para as 32 fotos novas de produtos brasileiros, a planilha de anotação
(`exemplos/gabarito_mikael.csv`) foi feita por um integrante do grupo e conferida à mão.

## Resultados

### Fotos novas (32, gabarito `gabarito_mikael.csv`)

Comparação em seis campos por foto. Acerto: valor dentro de 0,5 (ou 5%). "Nulo x zero": o modelo
deixou em branco um valor que o rótulo traz como zero; conta à parte, não como erro.

| campo | qwen (app): acerto / erro / nulo x zero | Haiku (comparação): acerto / erro / nulo x zero |
|---|---|---|
| calorias | 26 / 4 / 2 | 25 / 5 / 2 |
| açúcar total | 20 / 6 / 6 | 22 / 4 / 6 |
| açúcar adicionado | 18 / 4 / 9 | 20 / 2 / 9 |
| gordura total | 19 / 6 / 7 | 24 / 1 / 7 |
| sódio | 26 / 3 / 3 | 26 / 4 / 2 |
| proteína | 22 / 3 / 7 | 23 / 2 / 7 |
| total | 131 / 26 / 34 | 140 / 18 / 33 |

Uma execução por modelo. O total tem 192 comparações: 191 campos com referência, mais uma linha
sem valor de referência no gabarito.

### Lote antigo (14 imagens, 29/11/2026)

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
- O conjunto de 14 imagens é pequeno. As 32 fotos novas são de produtos brasileiros, mas têm só uma
  rodada por modelo.
- Não medido: YOLO e IoU sobre caixas (o app transcreve texto, não devolve caixas).
- Não medido: estabilidade da contagem entre execuções. A estabilidade medida é por campo, em 4 imagens.
- Não feito (extra opcional): CLIP zero-shot em um campo categórico.
- Não substitui orientação profissional.

Erro 1, valores "menor que 1 g": a versão ingênua (v1) devolveu null em cinco valores de um rótulo. A v2 tem uma regra para esse caso e leu os cinco.

Erro 2, reflexo: com temperatura 1.0, o modelo leu a gordura total como 11 g, vazia e 18 g no mesmo rótulo. As checagens pegaram 11 g e 18 g. Por isso usamos temperatura 0 e aceitamos null.

Erro 3, premissa falsa: quando o pedido dizia que o rótulo tinha 12 g de açúcar adicionado, o modelo sem instrução repetiu o 12. A checagem aritmética pegou o valor.

Limites: embalagem amassada, reflexo forte e foto cortada. Nesses casos o app devolve null em vez de chutar.

## Declaração de uso de IA

O código, os prompts (`prompts.py`), a validação do esquema e o gerador de slides foram desenvolvidos com o apoio do Claude Code (Anthropic). Modelos de linguagem também realizaram a leitura das tabelas: o Qwen, via Groq, atuou na aplicação e na avaliação, e o Claude Haiku foi empregado em uma comparação paralela. A pré-anotação do gabarito público foi gerada por IA a partir das imagens e conferida manualmente nas linhas e fotos correspondentes. A planilha com os novos rótulos foi elaborada por um integrante do grupo e passou por conferência manual.

A proposta, a justificativa da escolha do Streamlit, a análise de erros e as conclusões foram redigidas e revisadas pelo grupo.

## Pendências do grupo

- [TODO] Escrever os blocos **[GRUPO]** acima (problema, VLM, Streamlit, erros, declaração de IA).
- [TODO] Conferir à mão pelo menos 5 linhas de `exemplos/gabarito.csv` e registrar quais.
- [TODO] Atualizar o slide 9 depois dessa conferência: hoje diz que o gabarito é pré-anotado.
- [TODO] Reescrever os slides 2 e 3 com as palavras do grupo (estão marcados RASCUNHO).
- [TODO] Definir quem apresenta cada parte (7 integrantes).
- [TODO] Adicionar o link da entrega no Classroom.
