"""Consistencia das perguntas construidas (fixtures/rag/construidas/).

Nao testa RAG nenhum - so garante que o pacote mandado ao Gemini e o mapa com
a resposta certa continuam batendo com o manual (fixtures/rag/supermercado/):

- cada sha256 do mapa e refeito a partir do corpo da secao no manual, e o
  pacote inteiro e regerado e comparado byte a byte;
- as decisoes registradas antes das perguntas (aceita_tambem/nota) apontam
  para secoes que existem;
- o pacote nao revela o alvo (nome de arquivo, caminho ou titulo de secao).

Se alguem editar o manual e nao rodar
`python -m orchestrator.rag.construidas --gerar`, este teste quebra antes de
qualquer medicao usar um mapa velho.
"""

import re
import shutil
from pathlib import Path

import yaml

from orchestrator.rag.chunking import chunk_corpus
from orchestrator.rag.construidas import COLECAO, MAPA, PACOTE, conferir

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "rag"
CORPUS = FIXTURES / "supermercado"
SAIDA = FIXTURES / "construidas"


def test_pacote_e_mapa_batem_com_o_manual():
    problemas = conferir(CORPUS, SAIDA)
    assert not problemas, (
        "pacote/mapa desatualizados em relacao ao manual:\n  "
        + "\n  ".join(problemas)
        + "\nSe o manual mudou de proposito: python -m orchestrator.rag.construidas --gerar"
    )


def test_pacote_nao_revela_o_alvo():
    pacote = (SAIDA / PACOTE).read_text(encoding="utf-8")
    for proibido in ("pop-0", ".md", "fixtures", "supermercado/"):
        assert proibido not in pacote, proibido
    titulos = {c.secao for c in chunk_corpus(CORPUS, COLECAO)}
    cabecalhos = re.findall(r"^#+\s+(.+?)\s*$", pacote, flags=re.MULTILINE)
    assert not titulos & set(cabecalhos), titulos & set(cabecalhos)
    ids = re.findall(r"^## (A\d{2})$", pacote, flags=re.MULTILINE)
    mapa = yaml.safe_load((SAIDA / MAPA).read_text(encoding="utf-8"))
    assert ids == [a["id"] for a in mapa["alvos"]]


def test_conferir_pega_manual_alterado(tmp_path):
    """Mutante: uma palavra trocada numa secao do manual (numa COPIA) tem que
    reprovar o conferir, apontando o alvo daquela secao."""
    corpus, saida = tmp_path / "supermercado", tmp_path / "construidas"
    shutil.copytree(CORPUS, corpus)
    shutil.copytree(SAIDA, saida)
    assert conferir(corpus, saida) == []

    pop01 = corpus / "pop-01-recebimento-de-mercadorias.md"
    texto = pop01.read_text(encoding="utf-8")
    assert texto.count("40 minutos") == 1
    pop01.write_text(texto.replace("40 minutos", "45 minutos"), encoding="utf-8")

    problemas = conferir(corpus, saida)
    assert any(p.startswith("A01: campo 'sha256'") for p in problemas), problemas
    assert any("pacote_gemini.md difere" in p for p in problemas), problemas
