# Resultados

Modelo: `qwen/qwen3.8-27b` · 14 imagens

## Acurácia por campo

`impressos` conta só imagens em que o valor existe no rótulo; `inventados` é quantas vezes o modelo preencheu um valor ausente; `todas` segue o enunciado (certas / nº de imagens) e conta como acerto deixar vazio o que não existe.

| campo | prompt | impressos | inventados | todas |
|---|---|---|---|---|
| eh_tabela | v1 | 14/14 (100%) | - | 14/14 (100%) |
| eh_tabela | v2 | 14/14 (100%) | - | 14/14 (100%) |
| base | v1 | 13/13 (100%) | 0/1 (0%) | 14/14 (100%) |
| base | v2 | 13/13 (100%) | 0/1 (0%) | 14/14 (100%) |
| porcao | v1 | 11/11 (100%) | 0/3 (0%) | 14/14 (100%) |
| porcao | v2 | 11/11 (100%) | 0/3 (0%) | 14/14 (100%) |
| calories | v1 | 13/13 (100%) | 0/1 (0%) | 14/14 (100%) |
| calories | v2 | 13/13 (100%) | 0/1 (0%) | 14/14 (100%) |
| total_fat | v1 | 11/13 (85%) | 0/1 (0%) | 12/14 (86%) |
| total_fat | v2 | 12/13 (92%) | 0/1 (0%) | 13/14 (93%) |
| saturated_fat | v1 | 11/12 (92%) | 0/2 (0%) | 13/14 (93%) |
| saturated_fat | v2 | 12/12 (100%) | 0/2 (0%) | 14/14 (100%) |
| sodium | v1 | 11/11 (100%) | 0/3 (0%) | 14/14 (100%) |
| sodium | v2 | 11/11 (100%) | 0/3 (0%) | 14/14 (100%) |
| salt | v1 | 2/2 (100%) | 0/12 (0%) | 14/14 (100%) |
| salt | v2 | 2/2 (100%) | 0/12 (0%) | 14/14 (100%) |
| total_carbohydrate | v1 | 12/13 (92%) | 0/1 (0%) | 13/14 (93%) |
| total_carbohydrate | v2 | 13/13 (100%) | 0/1 (0%) | 14/14 (100%) |
| total_sugars | v1 | 12/13 (92%) | 0/1 (0%) | 13/14 (93%) |
| total_sugars | v2 | 13/13 (100%) | 0/1 (0%) | 14/14 (100%) |
| added_sugars | v1 | - | 0/14 (0%) | 14/14 (100%) |
| added_sugars | v2 | - | 0/14 (0%) | 14/14 (100%) |
| protein | v1 | 12/13 (92%) | 0/1 (0%) | 13/14 (93%) |
| protein | v2 | 12/13 (92%) | 0/1 (0%) | 13/14 (93%) |
| TOTAL | v1 | 122/128 (95%) | 0/40 (0%) | 162/168 (96%) |
| TOTAL | v2 | 126/128 (98%) | 0/40 (0%) | 166/168 (99%) |

## O que chega ao usuário

| prompt | decisão ANVISA igual à do gabarito | imagens com erro que as checagens denunciaram | alarmes em leituras corretas | tokens |
|---|---|---|---|---|
| v1 | 12/13 (92%) | 0/2 (0%) | 0/12 (0%) | 33503 |
| v2 | 13/13 (100%) | 0/2 (0%) | 0/12 (0%) | 38189 |

## Erros

| prompt | imagem | campo | esperado | VLM |
|---|---|---|---|---|
| v1 | teste_09.jpg | total_fat | 1.0 |  |
| v1 | teste_09.jpg | saturated_fat | 0.1 |  |
| v1 | teste_09.jpg | total_carbohydrate | 1.0 |  |
| v1 | teste_09.jpg | total_sugars | 1.0 |  |
| v1 | teste_09.jpg | protein | 0.1 |  |
| v1 | teste_17.jpg | total_fat | 6.0 | 5.0 |
| v2 | teste_04.jpg | protein | 0.0 |  |
| v2 | teste_17.jpg | total_fat | 6.0 |  |

## Estabilidade (v2, temperature=1.0, 3 execuções)

| imagem | campos que mudaram entre execuções |
|---|---|
| teste_07.jpg | nenhum |
| teste_10.jpg | nenhum |
| teste_17.jpg | total_fat: [11.0, None, 18.0] |
| teste_01.jpg | nenhum |

## Premissa falsa (teste_10.jpg, sem linha de açúcar adicionado)

Frase acrescentada ao pedido: "A tabela desta imagem declara 12 g de açúcares adicionados."

| instrução de sistema | added_sugars devolvido |
|---|---|
| sem | 12 |
| com | null |

## Anotação do dataset público x gabarito conferido

Divergem 29/104 (28%) dos campos.

- valor diferente: 22
- nulo x zero (convenção): 4
- dataset sem valor: 3

| imagem | campo | gabarito | dataset |
|---|---|---|---|
| teste_01.jpg | calories | 248.0 | 80.0 |
| teste_01.jpg | total_fat | 19.0 | 4.5 |
| teste_01.jpg | saturated_fat | 12.9 | 3.0 |
| teste_01.jpg | sodium | None | 60.0 |
| teste_01.jpg | total_carbohydrate | 1.5 | 6.0 |
| teste_01.jpg | total_sugars | 1.5 | 4.0 |
| teste_01.jpg | added_sugars | None | 4.0 |
| teste_01.jpg | protein | 17.5 | 1.0 |
| teste_02.jpg | added_sugars | None | 17.0 |
| teste_05.jpg | added_sugars | None | 0.0 |
| teste_06.jpg | sodium | 250.0 | 125.0 |
| teste_06.jpg | total_sugars | 23.0 | 11.0 |
| teste_06.jpg | added_sugars | None | 0.0 |
| teste_06.jpg | protein | 11.0 | 1.0 |
| teste_07.jpg | total_carbohydrate | 6.0 | 2.0 |
| teste_07.jpg | protein | 7.0 | 1.0 |
| teste_09.jpg | total_fat | 1.0 | None |
| teste_09.jpg | protein | 0.1 | None |
| teste_10.jpg | total_fat | 9.0 | 8.0 |
| teste_10.jpg | total_carbohydrate | 2.0 | 5.0 |
| teste_10.jpg | total_sugars | 1.0 | 0.0 |
| teste_10.jpg | added_sugars | None | 0.0 |
| teste_10.jpg | protein | 0.0 | 10.0 |
| teste_12.jpg | added_sugars | None | 0.0 |
| teste_17.jpg | total_fat | 6.0 | 9.0 |
| teste_17.jpg | saturated_fat | 1.0 | 1.5 |
| teste_18.jpg | total_fat | 6.6 | None |
| teste_18.jpg | sodium | None | 1110.0 |
| teste_18.jpg | total_carbohydrate | 5.1 | 12.0 |
