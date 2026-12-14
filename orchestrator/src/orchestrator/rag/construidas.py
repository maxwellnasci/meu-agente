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


# ---------------------------------------------------------------------------
# Passo 5: medicao (pre-registro, 07/12/2026) - busca local, sem LLM
# ---------------------------------------------------------------------------

RESULTADO = "resultado.yaml"
K = 5
MODOS_MEDIDOS = ("bm25", "vetorial", "hibrido")  # ordem do pre-registro
FORA = "fora do top 5"
LIMITE_REGRA = 0.80  # regra com consequencia: hibrido em P abaixo/acima de 80%
DEFAULT_INDICE_REFERENCIA = ORCHESTRATOR_DIR / "data" / "rag_index.sqlite"
DEFAULT_CONTEXTOS_RAG = ORCHESTRATOR_DIR / "fixtures" / "rag" / "contextos.json"
DEFAULT_CACHE_EMB = ORCHESTRATOR_DIR / "data" / "fastembed_cache"

_COMENTARIO_RESULTADO = """\
# Resultado da medicao das perguntas construidas (passo 5) - GERADO por
# `python -m orchestrator.rag.construidas --medir`; nao editar a mao.
#
# Indice padrao (Missao 6): BM25 com stemming + embedding local, contexto em
# ambos, montado do zero a partir do corpus e de fixtures/rag/contextos.json.
# Acerto = a secao alvo do mapa (ou a aceita_tambem) entre os 5 primeiros.
# posicao = melhor posicao de uma secao aceita no top 5, ou "fora do top 5".
# A medicao roda 2 vezes (2 indices montados do zero) e so grava se os top 5
# de todas as (pergunta, modo) sairem identicos.

"""


def _k(chave: tuple[str, str]) -> str:
    return f"{chave[0]} :: {chave[1]}"


def perguntas_medidas(corpus: Path = DEFAULT_CORPUS, saida: Path = DEFAULT_SAIDA) -> tuple[list[dict], int, list[str]]:
    """(perguntas, n_descartes, problemas). Cada pergunta: id (A01L), alvo
    (A01), tipo (L/P), texto e aceitas (alvo + aceita_tambem do mapa). As
    descartadas no descartes.yaml saem."""
    problemas = conferir_lacres(saida) + conferir(corpus, saida)
    if problemas:
        return [], 0, problemas
    mapa = yaml.safe_load((saida / MAPA).read_text(encoding="utf-8"))
    ids = [a["id"] for a in mapa["alvos"]]
    textos, problemas = validar_respostas((saida / RESPOSTAS).read_bytes(), ids)
    descartes, prob_d = validar_descartes(saida / DESCARTES, {f"{i}{t}" for i in ids for t in "LP"})
    if problemas or prob_d:
        return [], 0, problemas + prob_d
    fora = {d["id"] for d in descartes}
    perguntas = []
    for alvo in mapa["alvos"]:
        aceitas = [(alvo["arquivo"], alvo["secao"])] + [(e["arquivo"], e["secao"]) for e in alvo.get("aceita_tambem", [])]
        for tipo in "LP":
            qid = f"{alvo['id']}{tipo}"
            if qid not in fora:
                perguntas.append({"id": qid, "alvo": alvo["id"], "tipo": tipo, "texto": textos[alvo["id"]][tipo],
                                  "aceitas": aceitas})
    return perguntas, len(fora), []


def acerto(top: list[tuple[str, str]], aceitas: list[tuple[str, str]], k: int = K) -> tuple[int | None, tuple | None]:
    """(melhor posicao 1..k de uma secao aceita, chave que acertou) ou (None, None)."""
    for pos, chave in enumerate(top[:k], 1):
        if chave in aceitas:
            return pos, chave
    return None, None


def resumir(linhas: list[dict]) -> dict[str, dict[str, tuple[int, int]]]:
    """{modo: {tipo: (acertos, total)}} a partir das linhas do resultado."""
    out: dict[str, dict[str, list[int]]] = {}
    for linha in linhas:
        par = out.setdefault(linha["modo"], {}).setdefault(linha["id"][-1], [0, 0])
        par[0] += linha["posicao"] != FORA
        par[1] += 1
    return {m: {t: tuple(v) for t, v in tipos.items()} for m, tipos in out.items()}


def hipoteses(resumo: dict[str, dict[str, tuple[int, int]]]) -> dict:
    """H1, H2 e a regra dos 80%, exatamente como no pre-registro (fracoes exatas)."""
    from fractions import Fraction

    r = {m: {t: Fraction(*resumo[m][t]) for t in "LP"} for m in MODOS_MEDIDOS}
    queda_bm25, queda_vet = r["bm25"]["L"] - r["bm25"]["P"], r["vetorial"]["L"] - r["vetorial"]["P"]
    melhor_p = max(r["bm25"]["P"], r["vetorial"]["P"])
    return {
        "H1": {"pergunta": "o bm25 perde mais de L para P do que o vetorial?",
               "queda_bm25_pp": round(float(queda_bm25) * 100, 1), "queda_vetorial_pp": round(float(queda_vet) * 100, 1),
               "resultado": "SIM" if queda_bm25 > queda_vet else "NAO"},
        "H2": {"pergunta": "em P, o hibrido fica >= ao melhor dos dois modos sozinhos?",
               "hibrido_P": _fmt(resumo["hibrido"]["P"]), "melhor_sozinho_P": round(float(melhor_p) * 100, 1),
               "resultado": "SIM" if r["hibrido"]["P"] >= melhor_p else "NAO"},
        "regra_80": {"hibrido_P_pct": round(float(r["hibrido"]["P"]) * 100, 1),
                     "resultado": "ABAIXO de 80%" if r["hibrido"]["P"] < Fraction(LIMITE_REGRA).limit_denominator()
                     else "ACIMA de 80%"},
    }


def _fmt(par: tuple[int, int]) -> str:
    return f"{par[0]}/{par[1]} ({par[0] / par[1] * 100:.1f}%)".replace(".", ",")


def _rodar_perguntas(conn, perguntas: list[dict], embedder, colecao: str = COLECAO
                     ) -> dict[tuple[str, str], list[tuple[str, str]]]:
    """{(id, modo): chaves do top 5} com o search() do projeto."""
    from orchestrator.rag.search import search

    return {(p["id"], modo): [h.chave for h in search(conn, p["texto"], modo=modo, embedder=embedder, k=K,
                                                      colecao=colecao)]
            for modo in MODOS_MEDIDOS for p in perguntas}


def _medir_uma_vez(perguntas: list[dict], corpus: Path, contextos_path: Path, cache_dir: Path,
                   colecao: str = COLECAO) -> tuple[dict, dict[tuple[str, str], list[tuple[str, str]]], int]:
    """Monta o indice padrao do zero num diretorio temporario e roda as
    perguntas nos 3 modos. Devolve (meta do indice, {(id, modo): top 5},
    acertos do hibrido no gabarito antigo - controle, nao criterio)."""
    import tempfile

    from orchestrator.rag.contextualize import carregar_contextos
    from orchestrator.rag.embeddings import DEFAULT_MODEL, FastEmbedEmbedder
    from orchestrator.rag.evaluate import DEFAULT_GABARITO, avaliar, carregar_perguntas
    from orchestrator.rag.store import build_index, open_index, read_meta
    from orchestrator.rag.text import DEFAULT_BM25

    chunks = chunk_corpus(corpus, colecao)
    contextos = carregar_contextos(contextos_path, corpus, colecao)
    embedder = FastEmbedEmbedder(DEFAULT_MODEL, cache_dir=cache_dir)
    with tempfile.TemporaryDirectory(prefix="rag-construidas-") as d:
        db = Path(d) / "padrao.sqlite"
        build_index(chunks, embedder, db, DEFAULT_BM25, contextos, "ambos")
        conn = open_index(db)
        try:
            meta = read_meta(conn)
            tops = _rodar_perguntas(conn, perguntas, embedder, colecao)
            controle = avaliar(conn, carregar_perguntas(DEFAULT_GABARITO), embedder, k=K, colecao=colecao,
                               modos=("hibrido",))
        finally:
            conn.close()
    return meta, tops, sum(r.acertou for r in controle)



def _comparar_com_referencia(perguntas: list[dict], referencia: Path, cache_dir: Path, meta: dict,
                             tops: dict) -> dict | None:
    """Controle (so no stdout, nao no resultado.yaml, porque data/ nao e
    versionado): roda as mesmas buscas numa COPIA do indice de data/ e compara
    meta e top 5 com o indice montado do zero. None se o arquivo nao existe."""
    import shutil as _shutil
    import tempfile

    from orchestrator.rag.embeddings import DEFAULT_MODEL, FastEmbedEmbedder
    from orchestrator.rag.store import open_index, read_meta

    if not referencia.is_file():
        return None
    with tempfile.TemporaryDirectory(prefix="rag-construidas-ref-") as d:
        copia = Path(d) / "referencia.sqlite"
        _shutil.copyfile(referencia, copia)
        conn = open_index(copia)
        try:
            meta_ref = read_meta(conn)
            tops_ref = _rodar_perguntas(conn, perguntas, FastEmbedEmbedder(DEFAULT_MODEL, cache_dir=cache_dir))
        finally:
            conn.close()
    difs = [f"{qid} {modo}: novo {[_k(c) for c in tops[(qid, modo)]]} != data/ {[_k(c) for c in tops_ref[(qid, modo)]]}"
            for (qid, modo) in tops if tops[(qid, modo)] != tops_ref.get((qid, modo))]
    return {"meta_igual": meta_ref == meta, "n": len(tops), "difs": difs}


def medir(corpus: Path = DEFAULT_CORPUS, saida: Path = DEFAULT_SAIDA, *, contextos: Path = DEFAULT_CONTEXTOS_RAG,
          cache_dir: Path = DEFAULT_CACHE_EMB, referencia: Path = DEFAULT_INDICE_REFERENCIA) -> tuple[dict, list[str]]:
    """Roda a medicao 2 vezes, confere o determinismo e so entao grava
    resultado.yaml. Devolve (relatorio, problemas); com problemas nada e gravado."""
    perguntas, n_descartes, problemas = perguntas_medidas(corpus, saida)
    if problemas:
        return {}, problemas
    meta1, tops1, controle1 = _medir_uma_vez(perguntas, corpus, contextos, cache_dir)
    meta2, tops2, controle2 = _medir_uma_vez(perguntas, corpus, contextos, cache_dir)
    difs = [f"{qid} {modo}: 1a {[_k(c) for c in tops1[(qid, modo)]]} != 2a {[_k(c) for c in tops2.get((qid, modo), [])]}"
            for (qid, modo) in tops1 if tops1[(qid, modo)] != tops2.get((qid, modo))]
    if meta1 != meta2:
        difs.append(f"meta do indice difere entre as passadas: {meta1} != {meta2}")
    if controle1 != controle2:
        difs.append(f"controle do gabarito difere: {controle1} != {controle2}")
    if difs:
        return {}, ["NAO DETERMINISTICO - nada gravado:"] + difs

    ref = _comparar_com_referencia(perguntas, referencia, cache_dir, meta1, tops1)
    linhas = []
    for modo in MODOS_MEDIDOS:
        for p in perguntas:
            top = tops1[(p["id"], modo)]
            pos, chave = acerto(top, p["aceitas"])
            linha = {"id": p["id"], "modo": modo, "posicao": pos if pos else FORA}
            if chave is not None and chave != p["aceitas"][0]:
                linha["acertou_por"] = f"aceita_tambem: {_k(chave)}"
            linha["top5"] = [_k(c) for c in top]
            linhas.append(linha)
    resumo = resumir(linhas)
    hip = hipoteses(resumo)
    n = len(linhas) // len(MODOS_MEDIDOS)
    doc = {
        "indice": {**meta1, "k": K, "montado_de": "fixtures/rag/supermercado + fixtures/rag/contextos.json (do zero)"},
        "lacres": {nome: sha for nome, sha in LACRES.items()},
        "descartes": n_descartes,
        "n_perguntas": {t: sum(1 for p in perguntas if p["tipo"] == t) for t in "LP"},
        "determinismo": f"2 passadas, cada uma com indice montado do zero; top 5 identicos nas {n * len(MODOS_MEDIDOS)} "
                        f"(pergunta, modo) e meta do indice identica",
        "controle_gabarito_hibrido": f"{controle1}/17 (Missao 6: 16/17); controle, nao criterio",
        "recall_at_5": {m: {t: _fmt(resumo[m][t]) for t in "LP"} for m in MODOS_MEDIDOS},
        "hipoteses": hip,
        "resultados": linhas,
    }
    texto = _COMENTARIO_RESULTADO + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=1000)
    (saida / RESULTADO).write_bytes(texto.encode("utf-8"))
    return {"resumo": resumo, "hipoteses": hip, "n": n, "descartes": n_descartes, "controle": controle1,
            "referencia": ref}, []


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modo = p.add_mutually_exclusive_group(required=True)
    modo.add_argument("--gerar", action="store_true", help="regera pacote_gemini.md e mapa_alvos.yaml")
    modo.add_argument("--conferir", action="store_true", help="refaz os hashes a partir do manual; sai com 1 se divergir")
    modo.add_argument("--revisao", action="store_true",
                      help="passo 4: confere lacres, valida respostas, checagem de parafrase, grava revisao.md")
    modo.add_argument("--medir", action="store_true",
                      help="passo 5: recall@5 nos 3 modos x L/P, 2 passadas (determinismo), grava resultado.yaml")
    p.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    p.add_argument("--saida", type=Path, default=DEFAULT_SAIDA)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.gerar:
        sha_pacote, sha_mapa = gerar(args.corpus, args.saida)
        print(f"gerado em {args.saida}\n  {PACOTE}  {sha_pacote}\n  {MAPA}  {sha_mapa}")
        return 0
    if args.medir:
        rel, problemas = medir(args.corpus, args.saida)
        if problemas:
            print(f"FALHOU: {len(problemas)} problema(s)", file=sys.stderr)
            for linha in problemas:
                print(f"  - {linha}", file=sys.stderr)
            return 1
        print(f"{rel['n']} perguntas ({rel['descartes']} descartes) x {len(MODOS_MEDIDOS)} modos, k={K}")
        ref = rel["referencia"]
        if ref is None:
            print("controle data/rag_index.sqlite: arquivo ausente, nao comparado")
        else:
            print(f"controle data/rag_index.sqlite (copia): meta igual {ref['meta_igual']}; top 5 iguais em "
                  f"{ref['n'] - len(ref['difs'])}/{ref['n']} (pergunta, modo)")
            for dif in ref["difs"]:
                print(f"  DIFERENTE: {dif}")
        print(f"determinismo: 2 passadas identicas | controle gabarito hibrido: {rel['controle']}/17\n")
        print("| modo | L | P |\n|---|---|---|")
        for m in MODOS_MEDIDOS:
            print(f"| {m} | {_fmt(rel['resumo'][m]['L'])} | {_fmt(rel['resumo'][m]['P'])} |")
        print()
        print(yaml.safe_dump(rel["hipoteses"], allow_unicode=True, sort_keys=False, width=1000))
        print(f"gravado: {args.saida / RESULTADO}")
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
