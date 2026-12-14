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


# ---------------------------------------------------------------------------
# Passo 4: revisao do autor + checagem de parafrase (--revisao)
# ---------------------------------------------------------------------------

from orchestrator.rag.construidas import (
    _DESCARTES_MODELO,
    DESCARTES,
    RESPOSTAS,
    REVISAO,
    _conferir_alertas_leitura,
    montar_revisao,
    sobreposicao,
    validar_descartes,
    validar_respostas,
)

IDS = [f"A{i:02d}" for i in range(1, 39)]


def test_revisao_md_gravado_bate_com_o_regerado():
    """O revisao.md versionado tem de sair byte a byte de --revisao: lacres,
    formato, medianas e tabela refeitos a partir dos arquivos lacrados."""
    md, resumo, problemas = montar_revisao(CORPUS, SAIDA)
    assert problemas == []
    assert (SAIDA / REVISAO).read_text(encoding="utf-8") == md
    assert resumo["n_linhas"] == 76 and resumo["n_ids"] == 38
    assert resumo["condicao_valida"] == (resumo["mediana_P"] < resumo["mediana_L"])


def test_respostas_lacradas_passam_no_formato():
    perguntas, problemas = validar_respostas((SAIDA / RESPOSTAS).read_bytes(), IDS)
    assert problemas == []
    assert sorted(perguntas) == IDS
    assert all(set(v) == {"L", "P"} and v["L"] and v["P"] for v in perguntas.values())


def test_validar_respostas_pega_cada_defeito():
    linhas = [f"{i}{t}: pergunta {i}{t}" for i in IDS for t in "LP"]
    ok = ("\n".join(linhas) + "\n").encode()
    assert validar_respostas(ok, IDS)[1] == []

    def erros(ls, sufixo="\n"):
        return " | ".join(validar_respostas(("\n".join(ls) + sufixo).encode(), IDS)[1])

    assert "A05P ausente" in erros([x for x in linhas if not x.startswith("A05P")])
    assert "A05P repetida" in erros([x if not x.startswith("A06L") else "A05P: outra" for x in linhas])
    assert "A07L vazia" in erros(["A07L: " if x.startswith("A07L") else x for x in linhas])
    assert "A08P e PULAR" in erros(["A08P: PULAR" if x.startswith("A08P") else x for x in linhas])
    assert "fora do formato" in erros(["A09L - sem dois pontos" if x.startswith("A09L") else x for x in linhas])
    assert "A39 nao existe" in erros(["A39L: x" if x.startswith("A10L") else x for x in linhas])
    assert "CR" in " ".join(validar_respostas(ok.replace(b"\n", b"\r\n"), IDS)[1])


def test_sobreposicao_usa_stopwords_e_stemming_do_bm25():
    # "qual", "e", "a" sao STOPWORDS do projeto; "diluicao" casa com "Diluição"
    # (sem acento + Snowball); "nao" e PRESERVADA (conta como conteudo).
    achados, faltando = sobreposicao("Qual é a diluição? Não sei", "Diluição de 10 ml, não misturar")
    assert achados == {"diluica", "nao"}
    assert faltando == {"sei"}
    # codigo vira um termo so ("f 12"), como na busca
    assert sobreposicao("O F-12 vai pra onde?", "Formulário F-12")[0] == {"f 12"}


def test_alerta_de_leitura_exige_citacao_literal():
    perguntas = {"A01": {"L": "x", "P": "y"}}
    alvos = {"A01": {"arquivo": "pop-01-recebimento-de-mercadorias.md", "secao": "2. Horário da doca"}}
    por_chave = {c.chave: c for c in chunk_corpus(CORPUS, COLECAO)}
    outra = ("pop-01-recebimento-de-mercadorias.md", "7. Prazo para guardar")
    certo = {"A01P": [{"tipo": "outra_secao", "arquivo": outra[0], "secao": outra[1], "trecho": "**30 minutos**"}]}
    assert _conferir_alertas_leitura(certo, perguntas, alvos, por_chave) == []
    inventado = {"A01P": [{**certo["A01P"][0], "trecho": "45 minutos"}]}
    assert "nao e trecho literal" in " ".join(_conferir_alertas_leitura(inventado, perguntas, alvos, por_chave))
    proprio = {"A01P": [{**certo["A01P"][0], "arquivo": alvos["A01"]["arquivo"], "secao": alvos["A01"]["secao"],
                         "trecho": "40 minutos"}]}
    assert "proprio alvo" in " ".join(_conferir_alertas_leitura(proprio, perguntas, alvos, por_chave))
    assert "nao e uma pergunta" in " ".join(_conferir_alertas_leitura({"A02L": []}, perguntas, alvos, por_chave))


def test_descartes_modelo_e_vazio_e_validador_pega_erros(tmp_path):
    ids_perguntas = {f"{i}{t}" for i in IDS for t in "LP"}
    assert yaml.safe_load(_DESCARTES_MODELO) == []
    assert validar_descartes(SAIDA / DESCARTES, ids_perguntas)[1] == []  # o autor preenche; so tem de ser valido
    ruim = tmp_path / "d.yaml"
    ruim.write_text('- {id: A07P, motivo: "ok"}\n- {id: A07P, motivo: "dup"}\n- {id: A07, motivo: "x"}\n'
                    '- {id: A08L, motivo: ""}\n- {id: A09L}\n', encoding="utf-8")
    erros = " | ".join(validar_descartes(ruim, ids_perguntas)[1])
    for esperado in ("A07P repetido", "'A07' nao e uma pergunta", "motivo vazio", "exatamente as chaves"):
        assert esperado in erros, erros


def test_revisao_recusa_lacre_violado(tmp_path):
    """Mutante: uma letra trocada numa COPIA das respostas tem que reprovar a
    revisao antes de qualquer calculo."""
    saida = tmp_path / "construidas"
    shutil.copytree(SAIDA, saida)
    texto = (saida / RESPOSTAS).read_text(encoding="utf-8")
    (saida / RESPOSTAS).write_text(texto.replace("caminhão", "caminhao", 1), encoding="utf-8")
    md, _, problemas = montar_revisao(CORPUS, saida)
    assert md == ""
    assert any(p.startswith(f"lacre violado: {RESPOSTAS}") for p in problemas), problemas


# ---------------------------------------------------------------------------
# Passo 5: medicao (--medir). Sem modelo de embedding: so a logica e a
# consistencia do resultado.yaml gravado (a medicao real roda fora do pytest).
# ---------------------------------------------------------------------------

from orchestrator.rag.construidas import (
    FORA,
    LACRES,
    MODOS_MEDIDOS,
    RESULTADO,
    acerto,
    hipoteses,
    perguntas_medidas,
    resumir,
)


def test_acerto_vale_alvo_ou_aceita_tambem_no_top5():
    alvo, extra, outra = ("a.md", "1. X"), ("b.md", "5. Y"), ("c.md", "2. Z")
    assert acerto([outra, alvo], [alvo, extra]) == (2, alvo)
    assert acerto([outra, extra, alvo], [alvo, extra]) == (2, extra)  # a melhor posicao, qualquer aceita
    assert acerto([outra] * 5 + [alvo], [alvo]) == (None, None)  # 6a posicao = fora do top 5


def test_perguntas_medidas_sao_as_76_com_aceita_tambem_do_mapa():
    perguntas, n_descartes, problemas = perguntas_medidas(CORPUS, SAIDA)
    assert problemas == [] and n_descartes == 0 and len(perguntas) == 76
    a12 = [p for p in perguntas if p["alvo"] == "A12"]
    assert all(len(p["aceitas"]) == 2 for p in a12)
    assert all(len(p["aceitas"]) == 1 for p in perguntas if p["alvo"] != "A12")


def test_perguntas_medidas_tira_os_descartes(tmp_path):
    saida = tmp_path / "construidas"
    shutil.copytree(SAIDA, saida)
    (saida / DESCARTES).write_text('- {id: A07P, motivo: "teste"}\n', encoding="utf-8")
    perguntas, n_descartes, problemas = perguntas_medidas(CORPUS, saida)
    assert problemas == [] and n_descartes == 1 and len(perguntas) == 75
    assert "A07P" not in {p["id"] for p in perguntas} and "A07L" in {p["id"] for p in perguntas}


def test_hipoteses_seguem_o_pre_registro():
    resumo = {"bm25": {"L": (38, 38), "P": (20, 38)}, "vetorial": {"L": (30, 38), "P": (25, 38)},
              "hibrido": {"L": (38, 38), "P": (31, 38)}}
    h = hipoteses(resumo)
    assert h["H1"]["resultado"] == "SIM"  # bm25 cai 18/38, vetorial 5/38
    assert h["H2"]["resultado"] == "SIM"  # 31 >= max(20, 25)
    assert h["regra_80"]["resultado"] == "ACIMA de 80%"  # 31/38 = 81,6%
    resumo["hibrido"]["P"] = (30, 38)  # 78,9%
    assert hipoteses(resumo)["regra_80"]["resultado"] == "ABAIXO de 80%"
    resumo["hibrido"]["P"] = (24, 38)
    assert hipoteses(resumo)["H2"]["resultado"] == "NAO"
    resumo["vetorial"]["L"] = (38, 38)
    resumo["vetorial"]["P"] = (20, 38)  # mesma queda que o bm25: H1 exige perder MAIS
    assert hipoteses(resumo)["H1"]["resultado"] == "NAO"


def test_resultado_yaml_bate_com_as_proprias_linhas_e_com_o_mapa():
    """Cada posicao e refeita a partir do top5 gravado e das secoes aceitas do
    mapa; o recall e as hipoteses sao refeitos a partir das linhas."""
    doc = yaml.safe_load((SAIDA / RESULTADO).read_text(encoding="utf-8"))
    perguntas, _, _ = perguntas_medidas(CORPUS, SAIDA)
    aceitas = {p["id"]: p["aceitas"] for p in perguntas}
    chaves = {f"{c.arquivo} :: {c.secao}" for c in chunk_corpus(CORPUS, COLECAO)}
    assert doc["lacres"] == LACRES
    assert doc["indice"]["contexto_em"] == "ambos" and doc["indice"]["k"] == 5
    linhas = doc["resultados"]
    assert sorted((x["id"], x["modo"]) for x in linhas) == sorted((p, m) for p in aceitas for m in MODOS_MEDIDOS)
    for x in linhas:
        assert len(x["top5"]) == 5 and set(x["top5"]) <= chaves
        top = [tuple(k.split(" :: ", 1)) for k in x["top5"]]
        pos, _ = acerto(top, aceitas[x["id"]])
        assert x["posicao"] == (pos if pos else FORA), x["id"]
    resumo = resumir(linhas)
    for m in MODOS_MEDIDOS:
        for t in "LP":
            a, n = resumo[m][t]
            assert doc["recall_at_5"][m][t].startswith(f"{a}/{n} ")
    assert doc["hipoteses"] == hipoteses(resumo)
