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

    cd orchestrator
    .venv/bin/python -m orchestrator.rag.construidas --gerar     # regera pacote e mapa
    .venv/bin/python -m orchestrator.rag.construidas --conferir  # refaz tudo a partir do manual; falha se divergir
"""

import argparse
import hashlib
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import yaml

from orchestrator.rag.chunking import Chunk, chunk_corpus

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


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modo = p.add_mutually_exclusive_group(required=True)
    modo.add_argument("--gerar", action="store_true", help="regera pacote_gemini.md e mapa_alvos.yaml")
    modo.add_argument("--conferir", action="store_true", help="refaz os hashes a partir do manual; sai com 1 se divergir")
    p.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    p.add_argument("--saida", type=Path, default=DEFAULT_SAIDA)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.gerar:
        sha_pacote, sha_mapa = gerar(args.corpus, args.saida)
        print(f"gerado em {args.saida}\n  {PACOTE}  {sha_pacote}\n  {MAPA}  {sha_mapa}")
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
