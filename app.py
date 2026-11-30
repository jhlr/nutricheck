"""Interface Streamlit: foto do rótulo -> transcrição do VLM -> regras em código."""

import hashlib
import io
import os
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
from PIL import Image, UnidentifiedImageError
from streamlit.errors import StreamlitSecretNotFoundError

import regras
from esquema import interpretar
from prompts import V2
from vlm_client import MODELO, ErroVLM, Resposta, perguntar_vlm

EXEMPLOS = Path(__file__).parent / "exemplos"
BASES = {"porcao": "porção", "100g": "100 g", "100ml": "100 mL"}

st.set_page_config(page_title="NutriCheck", page_icon="🥫", layout="wide")

try:
    if "GROQ_API_KEY" in st.secrets:
        os.environ["GROQ_API_KEY"] = st.secrets["GROQ_API_KEY"]
except StreamlitSecretNotFoundError:
    pass  # sem secrets.toml, a chave vem do .env


def escolher_imagem() -> tuple[str, bytes] | None:
    origem = st.sidebar.radio("Imagem", ["Enviar arquivo", "Câmera", "Exemplo"])
    if origem == "Exemplo":
        arquivos = sorted(EXEMPLOS.glob("*.jpg"))
        if not arquivos:
            st.sidebar.warning("Sem exemplos. Rode: python baixar_dados.py")
            return None
        arquivo = st.sidebar.selectbox("Arquivo", arquivos, format_func=lambda p: p.name)
        return arquivo.name, arquivo.read_bytes()
    if origem == "Câmera":
        foto = st.sidebar.camera_input("Fotografe a tabela nutricional")
    else:
        foto = st.sidebar.file_uploader("Foto da tabela nutricional", ["jpg", "jpeg", "png", "webp"])
    return (foto.name, foto.getvalue()) if foto else None


def mostrar_resultado(dados: dict[str, Any], liquido: bool | None) -> None:
    if dados.get("eh_tabela_nutricional") is False:
        st.warning("O modelo não reconheceu uma tabela nutricional nesta imagem.")
        return

    falhas = regras.inconsistencias(dados)
    if falhas:
        st.error(
            "A leitura se contradiz. Confira no rótulo antes de confiar:\n\n"
            + "\n".join(f"- {f}" for f in falhas)
        )

    st.subheader("Açúcar encontrado")
    unidade_acucar = regras.NUTRIENTES["total_sugars"].unidade
    total, adicionado = (regras.nutriente(dados, n) for n in ("total_sugars", "added_sugars"))
    colunas = st.columns(2)
    colunas[0].metric(
        "Açúcares totais", "não lido" if total is None else f"{total:g} {unidade_acucar}"
    )
    colunas[1].metric(
        "Açúcares adicionados",
        "não lido" if adicionado is None else f"{adicionado:g} {unidade_acucar}",
    )
    st.caption(f"Valores por {BASES.get(str(dados.get('base')), 'base não identificada')}.")

    st.subheader("Alto em (ANVISA, por 100 g ou 100 mL)")
    avaliacoes = regras.avaliar_alto_em(dados, liquido)
    for coluna, a in zip(st.columns(len(avaliacoes)), avaliacoes):
        n = regras.NUTRIENTES[a.nutriente]
        icone = {"alto": "🔴", "abaixo do limite": "🟢", "indeterminado": "⚪"}[a.nivel.value]
        with coluna.container(border=True):
            st.markdown(f"{icone} **{n.rotulo}**")
            if a.por_100 is None:
                st.markdown(f"Indeterminado: {a.motivo}")
            else:
                st.markdown(f"{a.por_100:g} {n.unidade} (limite {a.limite:g})")
                st.caption(a.nivel.value)

    st.subheader("O que o modelo leu")
    st.caption(
        f"Valores por: {BASES.get(str(dados.get('base')), 'base não identificada')} · "
        f"Porção: {dados.get('serving_size') or 'não lida'} · "
        f"Calorias: {dados.get('calories') if dados.get('calories') is not None else 'não lidas'}"
    )
    linhas = []
    for nome, n in regras.NUTRIENTES.items():
        valor = regras.nutriente(dados, nome)
        vd = regras.nutriente(dados, nome, "daily_value")
        linhas.append(
            {
                "Nutriente": n.rotulo,
                "Valor": "não lido" if valor is None else f"{valor:g} {n.unidade}",
                "% VD": "" if vd is None else f"{vd:g}%",
            }
        )
    st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch", height="content")


st.title("NutriCheck")
st.caption(
    "Ajuda adultos a verificar o açúcar em produtos a partir da foto do rótulo. "
    "Protótipo acadêmico: não substitui orientação de profissional de saúde."
)

tipo = st.sidebar.radio("Produto", ["Detectar pela porção", "Sólido", "Líquido"])
liquido = {"Sólido": False, "Líquido": True}.get(tipo)
escolhida = escolher_imagem()

if escolhida is None:
    st.info("Escolha uma imagem na barra lateral.")
    st.stop()

nome_arquivo, conteudo = escolhida
chave_imagem = hashlib.sha256(conteudo).hexdigest()
try:
    imagem = Image.open(io.BytesIO(conteudo))
    imagem.load()
except (UnidentifiedImageError, OSError):
    st.error("Não consegui abrir o arquivo como imagem.")
    st.stop()

historico: dict[str, tuple[str, dict[str, Any], Resposta]] = st.session_state.setdefault(
    "historico", {}
)
esquerda, direita = st.columns([2, 3])
esquerda.image(imagem, caption=nome_arquivo)

with direita:
    if st.button("Analisar", type="primary"):
        try:
            with st.spinner("Lendo o rótulo..."):
                resposta = perguntar_vlm(
                    V2.usuario, imagem, sistema=V2.sistema, json_mode=V2.json_mode
                )
                historico[chave_imagem] = (nome_arquivo, interpretar(resposta.texto), resposta)
        except ErroVLM as erro:
            st.error(str(erro))

    if chave_imagem in historico:
        _nome, dados, resposta = historico[chave_imagem]
        mostrar_resultado(dados, liquido)
        st.caption(
            f"{MODELO} · {resposta.segundos:.1f} s · "
            f"{resposta.tokens_entrada} + {resposta.tokens_saida} tokens"
        )
        with st.expander("JSON devolvido pelo modelo"):
            st.json(dados)

with st.expander("Prompt enviado ao modelo"):
    st.code(f"[sistema]\n{V2.sistema}\n\n[usuário]\n{V2.usuario}", language="text")

if historico:
    with st.expander(f"Histórico da sessão ({len(historico)})"):
        for nome, dados, _ in historico.values():
            st.markdown(f"**{nome}**")
            st.json(dados, expanded=False)
