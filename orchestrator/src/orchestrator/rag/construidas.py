"""Perguntas construidas - passo 1: pacote para o Gemini + mapa dos alvos.

Primeiro se escolhe o trecho do manual, depois outra IA (Gemini) escreve a
pergunta cuja unica resposta esta nele: a secao certa e conhecida por
construcao, sem gabarito feito a mao. Este modulo so PREPARA o material - nao
busca, nao avalia, nao chama LLM nem rede.

- `pacote_gemini.md`: cabecalho com a tarefa + os corpos das secoes, numerados
  A01.. em ordem de arquivo e secao. Sem nome de arquivo, numero de POP ou
  titulo de secao (so o texto do manual, exatamente como esta).
- `mapa_alvos.yaml`: a resposta certa (o Gemini NAO ve): para cada ID o
  arquivo, a secao (mesmo formato do `secao_fonte` do gabarito) e o sha256 do
  corpo; mais as decisoes registradas ANTES de existir qualquer pergunta.

Entram todas as secoes `##` do `chunk_corpus` (orchestrator.rag.chunking),
menos o preambulo do titulo `#` e as secoes de titulo "Objetivo".

Passo 4 (`--revisao`), depois das respostas do Gemini lacradas: prepara a
REVISAO do autor e a CHECAGEM DE PARAFRASE pre-registrada (docs/RAG.md,
"Perguntas construidas - pre-registro"). Tambem nao busca, nao avalia recall,
nao chama LLM nem rede:

- confere os lacres (sha256 de pacote, mapa e respostas) e o `--conferir`;
- valida o `respostas_gemini.txt` (uma L e uma P por ID do mapa, sem vazia);
- calcula a sobreposicao de cada pergunta com o corpo da secao alvo (ver
  `DEFINICAO_SOBREPOSICAO`) e a condicao de validade (mediana P < mediana L);
- grava `revisao.md` (deterministico: rodar de novo da os mesmos bytes) e cria
  `descartes.yaml` vazio SO se ele ainda nao existir (o autor o preenche).

    cd orchestrator
    .venv/bin/python -m orchestrator.rag.construidas --gerar     # regera pacote e mapa
    .venv/bin/python -m orchestrator.rag.construidas --conferir  # refaz tudo a partir do manual; falha se divergir
    .venv/bin/python -m orchestrator.rag.construidas --revisao   # passo 4: revisao.md + checagem de parafrase
"""

import argparse
import hashlib
import re
import statistics
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import yaml

from orchestrator.rag.chunking import Chunk, chunk_corpus
from orchestrator.rag.text import Bm25Config, tokens

ORCHESTRATOR_DIR = Path(__file__).resolve().parents[3]
DEFAULT_CORPUS = ORCHESTRATOR_DIR / "fixtures" / "rag" / "supermercado"
DEFAULT_SAIDA = ORCHESTRATOR_DIR / "fixtures" / "rag" / "construidas"
COLECAO = "supermercado"
PACOTE = "pacote_gemini.md"
MAPA = "mapa_alvos.yaml"
SHA256_DE = "corpo da secao: texto do chunk sem a linha do cabecalho, com strip, em UTF-8, sem newline final"

# Decisoes tomadas ANTES de existir qualquer pergunta. Presas ao par
# (arquivo, secao) do alvo, e nao ao ID, para seguirem a secao se a numeracao
# mudar. O `--conferir` exige que todo par citado aqui exista no corpus.
DECIDIDO_EM = "2026-12-07, antes de existir qualquer pergunta"
DECISOES: dict[tuple[str, str], dict] = {
    ("pop-02-validade-e-pereciveis.md", "7. Cliente encontrou produto vencido na gôndola"): {
        "aceita_tambem": [("pop-03-troca-e-devolucao.md", "5. Produto vencido vendido pela loja")],
        "motivo": 'o próprio texto do manual remete a essa seção (POP-03, seção "Produto vencido vendido pela loja")',
    },
    ("pop-07-precos-e-promocoes.md", "2. Cores das etiquetas"): {
        "nota": "o texto cita o POP-02 numa tabela; decisão: manter alvo único (sem aceita_tambem)",
    },
}

_CABECALHO = """\
# Trechos de manual para escrever perguntas

Abaixo estão {n} trechos de um manual de procedimentos de um supermercado,
numerados de A01 a {ultimo}. Cada trecho é independente.

Para CADA trecho, escreva DUAS perguntas cuja resposta esteja nesse trecho
e SÓ nele (nenhum outro trecho da lista pode responder):

- L (literal): pode usar as mesmas palavras do trecho.
- P (paráfrase): do jeito que um funcionário da loja perguntaria no dia a
  dia, numa mensagem de WhatsApp. NÃO use os substantivos, verbos e números
  escritos do trecho; troque por palavras do dia a dia. Exemplo: em vez de
  "prazo de entrega do pedido", algo como "quando que chega a minha
  encomenda?".

Não cite o código do trecho (A01, A02...) dentro da pergunta. Se não der
para escrever uma pergunta com resposta única para um trecho, escreva
PULAR no lugar dela.

Responda apenas com duas linhas por trecho, exatamente neste formato, sem
nenhum outro texto:

A01L: <pergunta>
A01P: <pergunta>
A02L: <pergunta>
A02P: <pergunta>
...
{ultimo}L: <pergunta>
{ultimo}P: <pergunta>
"""

_COMENTARIO_MAPA = """\
# Mapa das perguntas construidas - RESPOSTA CERTA (o Gemini NAO ve este arquivo).
#
# GERADO por `python -m orchestrator.rag.construidas --gerar` - nao editar a
# mao. `--conferir` (e tests/test_rag_construidas.py) refaz tudo a partir do
# manual e falha se qualquer hash ou campo divergir.
#
# Cada secao "##" dos POPs de fixtures/rag/supermercado/ (chunk_corpus) virou
# um trecho do pacote_gemini.md, com ID A01.. em ordem de arquivo e secao.
# Excluidos: o preambulo do titulo "#" de cada POP e as secoes "Objetivo".
#
# alvos[].secao          texto exato do cabecalho, sem os "#" (mesmo formato
#                        do secao_fonte do gabarito.yaml)
# alvos[].sha256         sha256 do corpo da secao (ver sha256_de), igual ao
#                        bloco do pacote sob "## Axx"
# alvos[].aceita_tambem  outra secao que tambem conta como acerto (decisao
#                        registrada em decidido_em, antes das perguntas)
# alvos[].nota           decisao registrada sem secao extra
# pacote_sha256          sha256 do arquivo pacote_gemini.md inteiro (bytes)

"""


def sha256(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def corpo(chunk: Chunk) -> str:
    """Texto do chunk sem a linha do cabecalho, com strip."""
    return chunk.texto.split("\n", 1)[1].strip() if "\n" in chunk.texto else ""


def _excluir(chunk: Chunk) -> str | None:
    if chunk.secao == chunk.titulo_documento:
        return "preambulo do titulo #"
    if chunk.secao.split(". ", 1)[-1].strip() == "Objetivo":
        return "secao Objetivo"
    return None


def montar(corpus: Path) -> tuple[str, list[dict], list[dict]]:
    """(texto do pacote, excluidas, alvos) calculados so a partir do manual."""
    chunks = chunk_corpus(corpus, COLECAO)
    por_chave = {c.chave: c for c in chunks}
    excluidas, selecionados = [], []
    for c in chunks:
        motivo = _excluir(c)
        if motivo:
            excluidas.append({"arquivo": c.arquivo, "secao": c.secao, "motivo": motivo})
        else:
            selecionados.append(c)

    faltando = [k for k in DECISOES if k not in {c.chave for c in selecionados}]
    if faltando:
        raise ValueError(f"DECISOES cita secoes que nao sao alvo no corpus: {faltando}")

    n = len(selecionados)
    blocos, alvos = [], []
    for i, c in enumerate(selecionados, 1):
        id_ = f"A{i:02d}"
        texto = corpo(c)
        if not texto:
            raise ValueError(f"secao sem corpo: {c.chave}")
        blocos.append(f"## {id_}\n\n{texto}\n")
        alvo = {"id": id_, "arquivo": c.arquivo, "secao": c.secao, "sha256": sha256(texto)}
        decisao = DECISOES.get(c.chave, {})
        if "aceita_tambem" in decisao:
            extras = []
            for chave in decisao["aceita_tambem"]:
                if chave not in por_chave:
                    raise ValueError(f"aceita_tambem de {id_} aponta para secao inexistente: {chave}")
                extras.append({"arquivo": chave[0], "secao": chave[1], "sha256": sha256(corpo(por_chave[chave]))})
            alvo["aceita_tambem"] = extras
            alvo["motivo"] = decisao["motivo"]
        if "nota" in decisao:
            alvo["nota"] = decisao["nota"]
        alvos.append(alvo)

    pacote = _CABECALHO.format(n=n, ultimo=f"A{n:02d}") + "\n" + "\n".join(blocos)
    return pacote, excluidas, alvos


def _commit_atual() -> str:
    try:
        r = subprocess.run(
            ["git", "-C", str(ORCHESTRATOR_DIR), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        )
        return r.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "desconhecido"


def gerar(corpus: Path = DEFAULT_CORPUS, saida: Path = DEFAULT_SAIDA, *, data: str | None = None,
          commit: str | None = None) -> tuple[str, str]:
    """Grava pacote e mapa. Devolve (sha256 do pacote, sha256 do mapa)."""
    pacote, excluidas, alvos = montar(corpus)
    saida.mkdir(parents=False, exist_ok=True)
    caminho_pacote = saida / PACOTE
    caminho_pacote.write_bytes(pacote.encode("utf-8"))
    sha_pacote = hashlib.sha256(caminho_pacote.read_bytes()).hexdigest()
    doc = {
        "data": data or datetime.now().astimezone().date().isoformat(),
        "commit": commit or _commit_atual(),
        "corpus": "orchestrator/fixtures/rag/supermercado",
        "n_secoes": len(alvos),
        "pacote": "orchestrator/fixtures/rag/construidas/pacote_gemini.md",
        "pacote_sha256": sha_pacote,
        "sha256_de": SHA256_DE,
        "decidido_em": DECIDIDO_EM,
        "excluidas": excluidas,
        "alvos": alvos,
    }
    mapa = _COMENTARIO_MAPA + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=1000)
    caminho_mapa = saida / MAPA
    caminho_mapa.write_bytes(mapa.encode("utf-8"))
    return sha_pacote, hashlib.sha256(caminho_mapa.read_bytes()).hexdigest()


def conferir(corpus: Path = DEFAULT_CORPUS, saida: Path = DEFAULT_SAIDA) -> list[str]:
    """Refaz pacote e alvos a partir do manual e compara com os arquivos
    gravados. Devolve a lista de problemas (vazia = tudo bate)."""
    caminho_pacote, caminho_mapa = saida / PACOTE, saida / MAPA
    faltam = [str(p) for p in (caminho_pacote, caminho_mapa) if not p.is_file()]
    if faltam:
        return [f"arquivo ausente: {p}" for p in faltam]

    pacote, excluidas, alvos = montar(corpus)
    bruto = caminho_pacote.read_bytes()
    mapa = yaml.safe_load(caminho_mapa.read_text(encoding="utf-8")) or {}
    problemas = []

    for campo in ("data", "commit", "n_secoes", "pacote_sha256", "sha256_de", "decidido_em", "excluidas", "alvos"):
        if campo not in mapa:
            problemas.append(f"mapa sem o campo {campo!r}")
    if hashlib.sha256(bruto).hexdigest() != mapa.get("pacote_sha256"):
        problemas.append("pacote_sha256 do mapa nao bate com o pacote_gemini.md gravado")
    if bruto != pacote.encode("utf-8"):
        problemas.append("pacote_gemini.md difere do gerado a partir do manual atual")
    if mapa.get("n_secoes") != len(alvos):
        problemas.append(f"n_secoes: mapa {mapa.get('n_secoes')} != manual {len(alvos)}")
    if mapa.get("sha256_de") != SHA256_DE:
        problemas.append("sha256_de diferente da definicao do gerador")
    if mapa.get("decidido_em") != DECIDIDO_EM:
        problemas.append("decidido_em diferente do registrado no gerador")
    if mapa.get("excluidas") != excluidas:
        problemas.append("lista de excluidas difere da calculada a partir do manual")

    gravados = {a.get("id"): a for a in mapa.get("alvos") or []}
    esperados = {a["id"]: a for a in alvos}
    for id_ in sorted(set(gravados) | set(esperados), key=str):
        g, e = gravados.get(id_), esperados.get(id_)
        if g is None or e is None:
            problemas.append(f"{id_}: {'ausente no mapa' if g is None else 'sobrando no mapa'}")
            continue
        for campo in sorted(set(g) | set(e)):
            if g.get(campo) != e.get(campo):
                problemas.append(f"{id_}: campo {campo!r} nao bate com o manual ({e['arquivo']} / {e['secao']})")
    return problemas


# ---------------------------------------------------------------------------
# Passo 4: revisao do autor + checagem de parafrase (pre-registro, 07/12/2026)
# ---------------------------------------------------------------------------

RESPOSTAS = "respostas_gemini.txt"
REVISAO = "revisao.md"
DESCARTES = "descartes.yaml"

# Lacres registrados no docs/RAG.md ("Perguntas construidas - pre-registro" e
# "Coleta das perguntas"). O `--revisao` recusa rodar se qualquer um divergir.
LACRES = {
    PACOTE: "b66b3af1b83710278e493682ea4b7d958c1b39c7408c9faa0418ef7d9be1d1ff",
    MAPA: "986b2c2d60bd27636988e2b7400ea842cf288ed3ede801e50e683b5ed5023f6c",
    RESPOSTAS: "b158e51b8ec8d16514824dfd91eb445a86d9404f278992f614158c3bebbb35ab",
}

# Normalizacao da checagem: a MESMA do BM25 do projeto (`rag/text.py`:
# minusculas, sem acento, codigos como "f 12", Snowball portugues) com a lista
# STOPWORDS do projeto ligada, porque o pre-registro diz "palavras de conteudo
# (sem stopwords, normalizadas como no BM25)". O indice padrao usa stopwords
# DESLIGADAS (DEFAULT_BM25); aqui elas so definem o que e "conteudo". As
# PRESERVADAS (nao, ate, mais...) contam como conteudo. Nenhum outro filtro.
CFG_PARAFRASE = Bm25Config(stopwords=True, stemming=True)
DEFINICAO_SOBREPOSICAO = (
    "fração dos termos de conteúdo DISTINTOS da pergunta (texto depois de \"AxxL: \"/\"AxxP: \") que aparecem "
    "entre os termos do corpo da seção alvo (o mesmo texto que o Gemini viu e que o sha256 do mapa cobre; "
    "sem o cabeçalho e sem o aceita_também). Termos = orchestrator.rag.text.tokens com "
    "Bm25Config(stopwords=True, stemming=True): minúsculas, sem acento, códigos como \"f 12\", "
    "stopwords do projeto removidas e Snowball português."
)

_LINHA_RESPOSTA = re.compile(r"^(A\d{2})([LP]): (.*)$")
_PALAVRAS_TRECHO = 25

# Alertas de LEITURA (nao calculaveis): o revisor leu cada pergunta contra o
# manual inteiro (inclusive preambulos e secoes "Objetivo"). So entra fato
# verificavel, e cada citacao e conferida como trecho literal da secao citada
# (`_conferir_alertas_leitura`). Sao sugestoes: quem descarta e o autor.
#   "A07P": [{"tipo": "outra_secao", "arquivo": ..., "secao": ..., "trecho": "<citacao literal>"}]
#   "A07P": [{"tipo": "sem_resposta", "pede": "<o que a pergunta pede e o trecho nao diz>"}]
#
# Leitura de 14/12/2026 (revisor: Claude), pergunta por pergunta. Criterio de
# "outra_secao": outra secao da uma resposta ao que a pergunta pede (mesmo ato,
# mesmo item), ainda que a regra do alvo prevaleca como excecao. Avaliados e
# deixados SEM alerta, de proposito:
# - A03P: POP-05 §4 da 0-8 °C para laticinios, mas de armazenamento/exposicao;
#   a pergunta e de chegada ("pode entrar ou ja barra"), que so o POP-01 §4 rege;
# - A09L: POP-02 §3 diz "retirar" no dia do vencimento, sem hora, codigo nem
#   consequencia, que e o que a pergunta pede;
# - A17P: POP-02 §7 so remete ao POP-03 §5, sem dizer o credito;
# - A08P: a pergunta nao diz quantos dias faltam; o trecho responde por dia.
_FRIOS_24H = ("Vale para carnes, frios, laticínios, padaria, hortifrúti e congelados.\n\n"
              "- Prazo de **24 horas** a partir do horário impresso no cupom.")
ALERTAS_LEITURA: dict[str, list[dict]] = {
    "A19L": [{"tipo": "outra_secao", "arquivo": "pop-03-troca-e-devolucao.md",
              "secao": "3. Prazo de troca — produtos perecíveis", "trecho": _FRIOS_24H}],
    "A19P": [{"tipo": "outra_secao", "arquivo": "pop-03-troca-e-devolucao.md",
              "secao": "3. Prazo de troca — produtos perecíveis", "trecho": _FRIOS_24H}],
}

_DESCARTES_MODELO = """\
# Descartes da revisao do autor (perguntas construidas) - preenchido A MAO pelo autor.
#
# Regra (docs/RAG.md, "Perguntas construidas - pre-registro"): o autor so pode
# DESCARTAR (nunca editar) uma pergunta que tenha mais de uma resposta no
# manual ou nenhuma. Cada descarte leva o motivo e entra num commit ANTES de
# rodar a busca. O revisao.md traz alertas so como sugestao.
#
# Formato: lista de {id, motivo}. O id e o da PERGUNTA (A01L..A38P), nao o do
# trecho. Exemplo:
#
# - id: A07P
#   motivo: "outra secao tambem responde: ..."
#
# `python -m orchestrator.rag.construidas --revisao` valida este arquivo e
# nunca o sobrescreve.
[]
"""


def conferir_lacres(saida: Path) -> list[str]:
    problemas = []
    for nome, esperado in LACRES.items():
        caminho = saida / nome
        if not caminho.is_file():
            problemas.append(f"arquivo lacrado ausente: {caminho}")
            continue
        atual = hashlib.sha256(caminho.read_bytes()).hexdigest()
        if atual != esperado:
            problemas.append(f"lacre violado: {nome} sha256 {atual} != {esperado}")
    return problemas


def validar_respostas(bruto: bytes, ids: list[str]) -> tuple[dict[str, dict[str, str]], list[str]]:
    """({id: {"L": texto, "P": texto}}, problemas). Formato exigido: uma linha
    "AxxL: <pergunta>" e uma "AxxP: <pergunta>" para cada ID do mapa, nada mais."""
    problemas: list[str] = []
    if bruto.startswith(b"\xef\xbb\xbf"):
        problemas.append("arquivo comeca com BOM")
    if b"\r" in bruto:
        problemas.append("arquivo tem CR (\\r)")
    try:
        texto = bruto.decode("utf-8")
    except UnicodeDecodeError as e:
        return {}, [f"nao e UTF-8: {e}"]
    linhas = texto.split("\n")
    if linhas and linhas[-1] == "":
        linhas.pop()  # newline final
    if len(linhas) != 2 * len(ids):
        problemas.append(f"{len(linhas)} linhas, esperado {2 * len(ids)}")

    perguntas: dict[str, dict[str, str]] = {}
    for n, linha in enumerate(linhas, 1):
        m = _LINHA_RESPOSTA.match(linha)
        if not m:
            problemas.append(f"linha {n} fora do formato 'AxxL: '/'AxxP: ': {linha[:40]!r}")
            continue
        id_, tipo, pergunta = m.groups()
        if id_ not in ids:
            problemas.append(f"linha {n}: ID {id_} nao existe no mapa")
        if tipo in perguntas.get(id_, {}):
            problemas.append(f"linha {n}: {id_}{tipo} repetida")
        if not pergunta.strip():
            problemas.append(f"linha {n}: {id_}{tipo} vazia")
        elif pergunta.strip().rstrip(".").upper() == "PULAR":
            problemas.append(f"linha {n}: {id_}{tipo} e PULAR")
        perguntas.setdefault(id_, {})[tipo] = pergunta.strip()
    for id_ in ids:
        for tipo in "LP":
            if tipo not in perguntas.get(id_, {}):
                problemas.append(f"{id_}{tipo} ausente")
    return perguntas, problemas


def termos_conteudo(texto: str) -> set[str]:
    return {termo for termo, _ in tokens(texto, CFG_PARAFRASE)}


def sobreposicao(pergunta: str, trecho: str) -> tuple[set[str], set[str]]:
    """(termos da pergunta que aparecem no trecho, termos que nao aparecem)."""
    q, t = termos_conteudo(pergunta), termos_conteudo(trecho)
    return q & t, q - t


def _fracao(achados: set[str], faltando: set[str]) -> float:
    total = len(achados) + len(faltando)
    if total == 0:
        raise ValueError("pergunta sem nenhum termo de conteudo")
    return len(achados) / total


def _num(x: float) -> str:
    return f"{x:.3f}".replace(".", ",")


def _celula(texto: str) -> str:
    return " ".join(texto.split()).replace("|", "\\|")


def _inicio(texto: str, n: int = _PALAVRAS_TRECHO) -> str:
    palavras = texto.split()
    return " ".join(palavras[:n]) + (" …" if len(palavras) > n else "")


def _conferir_alertas_leitura(alertas: dict[str, list[dict]], perguntas: dict, alvos: dict,
                              por_chave: dict[tuple[str, str], Chunk]) -> list[str]:
    problemas = []
    for qid, lista in alertas.items():
        id_, tipo_q = qid[:-1], qid[-1:]
        if tipo_q not in ("L", "P") or tipo_q not in perguntas.get(id_, {}):
            problemas.append(f"ALERTAS_LEITURA: {qid} nao e uma pergunta das respostas")
            continue
        for a in lista:
            if a.get("tipo") == "outra_secao":
                chave = (a.get("arquivo"), a.get("secao"))
                if chave not in por_chave:
                    problemas.append(f"ALERTAS_LEITURA {qid}: secao inexistente {chave}")
                elif chave == (alvos[id_]["arquivo"], alvos[id_]["secao"]):
                    problemas.append(f"ALERTAS_LEITURA {qid}: 'outra secao' e o proprio alvo")
                elif not a.get("trecho") or a["trecho"] not in por_chave[chave].texto:
                    problemas.append(f"ALERTAS_LEITURA {qid}: citacao nao e trecho literal de {chave}")
            elif a.get("tipo") == "sem_resposta":
                if not a.get("pede"):
                    problemas.append(f"ALERTAS_LEITURA {qid}: sem_resposta sem o campo 'pede'")
            else:
                problemas.append(f"ALERTAS_LEITURA {qid}: tipo invalido {a.get('tipo')!r}")
    return problemas


def _texto_alerta_leitura(qid: str, a: dict) -> str:
    if a["tipo"] == "outra_secao":
        return f'{qid}: outra seção também responde: {a["arquivo"]} §{a["secao"]} — "{a["trecho"]}"'
    return f'{qid}: sem resposta no trecho: pede {a["pede"]}'


def validar_descartes(caminho: Path, ids_perguntas: set[str]) -> tuple[list[dict], list[str]]:
    if not caminho.is_file():
        return [], [f"arquivo ausente: {caminho}"]
    try:
        doc = yaml.safe_load(caminho.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        return [], [f"{caminho.name}: YAML invalido: {e}"]
    if doc is None:
        doc = []
    if not isinstance(doc, list):
        return [], [f"{caminho.name}: tem de ser uma lista de {{id, motivo}}"]
    problemas, vistos = [], set()
    for n, item in enumerate(doc, 1):
        if not isinstance(item, dict) or set(item) != {"id", "motivo"}:
            problemas.append(f"{caminho.name} item {n}: tem de ter exatamente as chaves id e motivo")
            continue
        if item["id"] not in ids_perguntas:
            problemas.append(f"{caminho.name} item {n}: id {item['id']!r} nao e uma pergunta (A01L..)")
        if item["id"] in vistos:
            problemas.append(f"{caminho.name} item {n}: id {item['id']} repetido")
        vistos.add(item["id"])
        if not isinstance(item["motivo"], str) or not item["motivo"].strip():
            problemas.append(f"{caminho.name} item {n}: motivo vazio")
    return doc, problemas


def montar_revisao(corpus: Path = DEFAULT_CORPUS, saida: Path = DEFAULT_SAIDA,
                   alertas_leitura: dict[str, list[dict]] | None = None) -> tuple[str, dict, list[str]]:
    """(texto do revisao.md, resumo, problemas). Com problemas, o texto vem vazio."""
    alertas_leitura = ALERTAS_LEITURA if alertas_leitura is None else alertas_leitura
    problemas = conferir_lacres(saida) + conferir(corpus, saida)
    if problemas:
        return "", {}, problemas

    mapa = yaml.safe_load((saida / MAPA).read_text(encoding="utf-8"))
    alvos = {a["id"]: a for a in mapa["alvos"]}
    ids = [a["id"] for a in mapa["alvos"]]
    bruto = (saida / RESPOSTAS).read_bytes()
    perguntas, problemas = validar_respostas(bruto, ids)
    por_chave = {c.chave: c for c in chunk_corpus(corpus, COLECAO)}
    problemas += _conferir_alertas_leitura(alertas_leitura, perguntas, alvos, por_chave)
    if problemas:
        return "", {}, problemas

    fracs: dict[str, list[float]] = {"L": [], "P": []}
    linhas_tabela, linhas_anexo, com_alerta = [], [], {}
    for id_ in ids:
        alvo = alvos[id_]
        trecho = corpo(por_chave[(alvo["arquivo"], alvo["secao"])])
        cel, frac_id = {}, {}
        for tipo in "LP":
            achados, faltando = sobreposicao(perguntas[id_][tipo], trecho)
            f = _fracao(achados, faltando)
            fracs[tipo].append(f)
            frac_id[tipo] = f
            cel[tipo] = f"{_num(f)} ({len(achados)}/{len(achados) + len(faltando)})"
            linhas_anexo.append(
                f"- **{id_}{tipo}** — no trecho: {', '.join(sorted(achados)) or '—'} · "
                f"fora: {', '.join(sorted(faltando)) or '—'}"
            )
        alertas = []
        if frac_id["P"] > frac_id["L"]:
            alertas.append(f"{id_}P: P copia o trecho")
            com_alerta[f"{id_}P"] = "P copia o trecho"
        for tipo in "LP":
            for a in alertas_leitura.get(f"{id_}{tipo}", []):
                alertas.append(_texto_alerta_leitura(f"{id_}{tipo}", a))
                rotulo = "outra seção também responde" if a["tipo"] == "outra_secao" else "sem resposta no trecho"
                com_alerta[f"{id_}{tipo}"] = "; ".join(filter(None, [com_alerta.get(f"{id_}{tipo}"), rotulo]))
        secao = f"{alvo['arquivo']} §{alvo['secao']}"
        for extra in alvo.get("aceita_tambem", []):
            secao += f"<br>aceita também: {extra['arquivo']} §{extra['secao']}"
        linhas_tabela.append("| " + " | ".join([
            id_, _celula(perguntas[id_]["L"]), cel["L"], _celula(perguntas[id_]["P"]), cel["P"],
            _celula(secao), _celula(_inicio(trecho)), _celula("<br>".join(alertas)),
        ]) + " |")

    med_l, med_p = statistics.median(fracs["L"]), statistics.median(fracs["P"])
    valida = med_p < med_l
    resumo = {
        "n_ids": len(ids), "n_linhas": 2 * len(ids), "mediana_L": med_l, "mediana_P": med_p,
        "condicao_valida": valida, "com_alerta": com_alerta, "ids": ids,
    }
    md = f"""\
# Perguntas construídas — revisão do autor (passo 4)

<!-- GERADO por `python -m orchestrator.rag.construidas --revisao` (orchestrator/src/orchestrator/rag/construidas.py).
     Não editar à mão: rodar de novo dá os mesmos bytes. -->

Sem busca, sem recall, sem LLM, sem rede. Regras e hipóteses: `docs/RAG.md`,
*Perguntas construídas — pré-registro*.

**Lacres conferidos (sha256):**
- `pacote_gemini.md` {LACRES[PACOTE]}
- `mapa_alvos.yaml` {LACRES[MAPA]}
- `respostas_gemini.txt` {LACRES[RESPOSTAS]}
- `--conferir` (pacote e mapa refeitos a partir do manual): OK

**Formato do `respostas_gemini.txt`:** {2 * len(ids)} linhas; {ids[0]}–{ids[-1]} ({len(ids)} IDs do mapa), cada um com
exatamente uma L e uma P; nenhuma vazia; 0 PULAR.

## Checagem de paráfrase (pré-registrada)

Sobreposição = {DEFINICAO_SOBREPOSICAO}

| | mediana |
|---|---|
| L (literal) | {_num(med_l)} |
| P (paráfrase) | {_num(med_p)} |

Condição de validade do pré-registro (mediana P **<** mediana L): **{"PASSOU" if valida else "NÃO PASSOU"}**.
{"A comparação L × P vale." if valida else "A comparação L × P é declarada inválida; só o recall geral é reportado."}

## Como usar esta revisão

- Pelo pré-registro, o autor só pode **descartar** (nunca editar) uma pergunta com **mais de uma
  resposta no manual ou nenhuma**. Cada descarte vai para `descartes.yaml` (`{{id: A07P, motivo: "..."}}`),
  num commit, **antes** de rodar a busca.
- A coluna **alerta** é só sugestão, com fatos verificáveis:
  - "P copia o trecho": a sobreposição de P é maior que a de L (calculado);
  - "outra seção também responde: <arquivo §seção> — \"citação\"": a citação é conferida pelo código como
    trecho literal da seção citada;
  - "sem resposta no trecho": a pergunta pede algo que o trecho não diz.
  - Vazio = sem alerta. Quem decide o descarte é o autor.
- Sobreposição em cada célula: fração (termos no trecho / termos de conteúdo da pergunta). Os termos
  de cada pergunta estão no anexo.

## Tabela

| ID | L (pergunta) | sobreposição L | P (pergunta) | sobreposição P | seção alvo | início do trecho (~{_PALAVRAS_TRECHO} palavras) | alerta |
|---|---|---|---|---|---|---|---|
{chr(10).join(linhas_tabela)}

## Anexo: termos de conteúdo de cada pergunta

Termos normalizados (sem acento, com stemming), como o BM25 os vê.

{chr(10).join(linhas_anexo)}
"""
    return md, resumo, []


def revisao(corpus: Path = DEFAULT_CORPUS, saida: Path = DEFAULT_SAIDA) -> tuple[dict, list[str]]:
    """Grava revisao.md (sempre) e descartes.yaml (so se nao existir). Devolve
    (resumo, problemas); com problemas, nada e gravado."""
    md, resumo, problemas = montar_revisao(corpus, saida)
    if problemas:
        return {}, problemas
    caminho_descartes = saida / DESCARTES
    if not caminho_descartes.exists():
        caminho_descartes.write_bytes(_DESCARTES_MODELO.encode("utf-8"))
    ids_perguntas = {f"{id_}{t}" for id_ in resumo["ids"] for t in "LP"}
    descartes, problemas = validar_descartes(caminho_descartes, ids_perguntas)
    if problemas:
        return {}, problemas
    (saida / REVISAO).write_bytes(md.encode("utf-8"))
    resumo["n_descartes"] = len(descartes)
    return resumo, []


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modo = p.add_mutually_exclusive_group(required=True)
    modo.add_argument("--gerar", action="store_true", help="regera pacote_gemini.md e mapa_alvos.yaml")
    modo.add_argument("--conferir", action="store_true", help="refaz os hashes a partir do manual; sai com 1 se divergir")
    modo.add_argument("--revisao", action="store_true",
                      help="passo 4: confere lacres, valida respostas, checagem de parafrase, grava revisao.md")
    p.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    p.add_argument("--saida", type=Path, default=DEFAULT_SAIDA)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.gerar:
        sha_pacote, sha_mapa = gerar(args.corpus, args.saida)
        print(f"gerado em {args.saida}\n  {PACOTE}  {sha_pacote}\n  {MAPA}  {sha_mapa}")
        return 0
    if args.revisao:
        resumo, problemas = revisao(args.corpus, args.saida)
        if problemas:
            print(f"FALHOU: {len(problemas)} problema(s)", file=sys.stderr)
            for linha in problemas:
                print(f"  - {linha}", file=sys.stderr)
            return 1
        print(f"formato: {resumo['n_linhas']} linhas, {resumo['n_ids']} IDs com uma L e uma P, nenhuma vazia, 0 PULAR")
        print(f"mediana L {_num(resumo['mediana_L'])} | mediana P {_num(resumo['mediana_P'])} | "
              f"condicao (P < L): {'PASSOU' if resumo['condicao_valida'] else 'NAO PASSOU'}")
        print(f"perguntas com alerta: {len(resumo['com_alerta'])}")
        for qid, tipo in resumo["com_alerta"].items():
            print(f"  {qid}: {tipo}")
        print(f"descartes registrados: {resumo['n_descartes']}")
        print(f"gravado: {args.saida / REVISAO}")
        return 0
    problemas = conferir(args.corpus, args.saida)
    if problemas:
        print(f"FALHOU: {len(problemas)} problema(s)", file=sys.stderr)
        for linha in problemas:
            print(f"  - {linha}", file=sys.stderr)
        print("Se o manual mudou de proposito: python -m orchestrator.rag.construidas --gerar", file=sys.stderr)
        return 1
    print(f"OK: pacote e mapa batem com o manual ({args.saida})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
