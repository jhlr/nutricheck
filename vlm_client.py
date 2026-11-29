"""Único ponto de contato com o VLM (Groq): pré-processo, chamada, nova tentativa e JSON."""

import base64
import io
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from groq import APIError, Groq, RateLimitError
from groq.types.chat import ChatCompletionMessageParam
from groq.types.chat.completion_create_params import (
    ResponseFormatResponseFormatJsonObject,
    ResponseFormatResponseFormatText,
)
from PIL import Image, ImageOps

load_dotenv(Path(__file__).with_name(".env"))

MODELO = os.getenv("VISION_MODEL", "qwen/qwen3.8-27b")
LADO_MAXIMO = 1024
TENTATIVAS = 5


class ErroVLM(RuntimeError):
    """Falha que o usuário precisa ler (chave ausente, limite estourado, JSON inválido)."""


@dataclass(frozen=True)
class Resposta:
    texto: str
    tokens_entrada: int
    tokens_saida: int
    segundos: float


def img_para_data_url(imagem: Image.Image) -> str:
    """Corrige a rotação EXIF, limita o maior lado a 1024 px e codifica em base64."""
    img = ImageOps.exif_transpose(imagem).convert("RGB")
    img.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=92)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def perguntar_vlm(
    prompt: str,
    imagem: Image.Image,
    *,
    sistema: str | None = None,
    json_mode: bool = False,
    temperature: float = 0.0,
) -> Resposta:
    chave = os.getenv("GROQ_API_KEY")
    if not chave:
        raise ErroVLM("GROQ_API_KEY não encontrada. Copie .env.example para .env e cole a chave.")

    mensagens: list[ChatCompletionMessageParam] = []
    if sistema:
        mensagens.append({"role": "system", "content": sistema})
    mensagens.append(
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": img_para_data_url(imagem)}},
            ],
        }
    )
    formato: ResponseFormatResponseFormatJsonObject | ResponseFormatResponseFormatText
    formato = {"type": "json_object"} if json_mode else {"type": "text"}
    cliente = Groq(api_key=chave, max_retries=0)
    for tentativa in range(1, TENTATIVAS + 1):
        inicio = time.perf_counter()
        try:
            r = cliente.chat.completions.create(
                model=MODELO,
                messages=mensagens,
                temperature=temperature,
                max_completion_tokens=1024,
                reasoning_effort="none",
                response_format=formato,
            )
        except RateLimitError as erro:
            espera = float(erro.response.headers.get("retry-after", 20))
            if tentativa == TENTATIVAS or espera > 120:
                raise ErroVLM(f"Limite de uso da Groq atingido. Tente em {espera:.0f} s.") from erro
            time.sleep(espera + 1)
            continue
        except APIError as erro:
            raise ErroVLM(f"A API da Groq recusou o pedido: {erro.message}") from erro
        uso = r.usage
        return Resposta(
            texto=r.choices[0].message.content or "",
            tokens_entrada=uso.prompt_tokens if uso else 0,
            tokens_saida=uso.completion_tokens if uso else 0,
            segundos=time.perf_counter() - inicio,
        )
    raise ErroVLM("A Groq não respondeu.")


def extrair_json(texto: str) -> dict[str, Any]:
    """Aceita JSON puro ou cercado por texto (o prompt sem json_mode costuma cercar)."""
    inicio, fim = texto.find("{"), texto.rfind("}")
    if inicio == -1 or fim <= inicio:
        raise ErroVLM("O modelo não devolveu JSON.")
    try:
        dados = json.loads(texto[inicio : fim + 1])
    except json.JSONDecodeError as erro:
        raise ErroVLM(f"JSON inválido na resposta do modelo: {erro.msg}.") from erro
    if not isinstance(dados, dict):
        raise ErroVLM("O modelo devolveu JSON que não é um objeto.")
    return dados
