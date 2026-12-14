# Meu Agente — um agente de IA que não confia no próprio modelo

Sistema multi-agente (LangGraph + FastAPI) em que **as decisões que importam são tomadas por código
testado, e não pelo LLM**. Ele roda em produção como o assistente pessoal do autor no WhatsApp (um usuário).
O especialista de procedimentos (RAG), medido sobre um manual **fictício**, está pronto no código, mas
**desligado em produção**.

[![CI](https://github.com/maxwellnasci/meu-agente/actions/workflows/ci.yml/badge.svg)](https://github.com/maxwellnasci/meu-agente/actions/workflows/ci.yml)

## O caso do frango

Frango congelado a −10 °C (o manual manda recusar acima de [−12 °C](orchestrator/fixtures/rag/supermercado/pop-01-recebimento-de-mercadorias.md)):
o agente aceitou em **7 de 10** vezes ([mini-teste](docs/exploracao/mini-teste-q02.md), DeepSeek V3).
Nenhuma das 3 versões novas do prompt resolveu ([v2](docs/RAG.md#resultado-da-missão-9-missao9---comparar-20112026),
[v3](docs/RAG.md#resultado-da-missão-10-missao10---comparar-21112026), [v4](docs/exploracao/mini-teste-q02.md)).
Então a conta saiu do modelo: ele só preenche uma ficha e **o Python compara com a tabela do manual**.
Na [prova lacrada](docs/RAG.md#exploração-com-subagentes-sem-api--prova-final-lacrada) (10 perguntas nunca
vistas, classificação cega), o modelo sozinho errou **3 de 10** respostas de temperatura; com a calculadora,
**0** ([Medição C](docs/RAG.md#ferramenta-de-limites--parte-3--resultado-da-medição-c-25112026)).

<sub>Ressalvas: amostra pequena (5 perguntas de temperatura × 2 rodadas,
[desenho da C](docs/RAG.md#as-três-medições-vinculante-nenhum-outro-critério-entra-depois)); a prova rodou em
outro modelo (`deepseek-flash`), no qual a versão antiga já acertava este frango 10/10
([Medição A](docs/RAG.md#ferramenta-de-limites--parte-3--resultado-da-medição-a-24112026)); a v5 teve 8 certas
e 2 perguntas de volta ao usuário, o lado seguro ([Medição C](docs/RAG.md#ferramenta-de-limites--parte-3--resultado-da-medição-c-25112026));
a classificação cega foi feita por um LLM (Claude) e conferida pelo autor.</sub>

## O caminho de uma pergunta (com o rag ligado — desligado em produção)

```mermaid
flowchart LR
    P(["Pergunta"]) --> S["1. Supervisor<br/>decide quem responde"]
    S -->|"procedimento da loja"| B["2. Busca<br/>5 trechos do manual"]
    S -->|"outro assunto"| R
    B --> T{"Tem temperatura?<br/>(código, sem LLM)"}
    T -->|"sim"| F["3. Ficha<br/>o modelo preenche,<br/>o código confere"]
    F --> C["4. Calculadora<br/>Python compara<br/>com a tabela"]
    C --> R["5. Redator<br/>escreve e cita o POP"]
    T -->|"não"| R
```

| Etapa | O que faz | O número que a mede |
|---|---|---|
| 1. Supervisor | escolhe o especialista | 19/20 perguntas mandadas ao rag, nos dois motores: DeepSeek V3 ([Missão 8](docs/RAG.md#resultado-da-missão-8---relatorio-20112026--juiz-não-calibrado)) e `deepseek-flash` (campo `rag_acionado` nas 4 rodadas da [Medição B](orchestrator/fixtures/rag/parte3/b/)) |
| 2. Busca | acha os 5 trechos mais úteis do manual | recall@5 de 16/17 (94%) ([Missão 6](docs/RAG.md#resultados--missão-6-contextual-retrieval)); **otimista**: com perguntas escritas por outro modelo e sem as palavras do manual, 13/38 (34%) no híbrido e 19/38 (50%) só no vetorial ([perguntas construídas](docs/RAG.md#resultado-da-medição-14122026)) |
| 3. Ficha | o modelo extrai contexto, produto e valor; o código veta o que não bate | 93 e 94/100 no V3 ([Parte 2.2](docs/RAG.md#resultado-da-parte-22-24112026)) e 95 e 95/100 no `deepseek-flash` ([Parte 2.3](docs/RAG.md#resultado-da-parte-23-medido-em-24112026--passa)), num conjunto de 100 perguntas; zero erro nos critérios de segurança |
| 4. Calculadora | compara o valor com a tabela do manual, em `Decimal` | oráculo independente: 874 de 874 casos ([Parte 1](docs/RAG.md#ferramenta-de-limites--parte-1-temperaturas-22112026)) |
| 5. Redator | escreve a resposta usando a decisão da calculadora; quando ela não consegue verificar, pergunta ou diz que não dá para verificar, sem decidir sozinho | prova lacrada: v1 com 3 erros, v5 com 0 ([Medição C](docs/RAG.md#ferramenta-de-limites--parte-3--resultado-da-medição-c-25112026)) |

*recall@5*: em quantas perguntas a seção certa do manual apareceu entre os 5 trechos buscados.

## O método

- **Critério escrito antes de medir (pré-registro).** A regra de decisão fica registrada antes de rodar, e
  só ela decide, mesmo contra a recomendação do assistente de código. Exemplo:
  [Missão 6](docs/RAG.md#resultados--missão-6-contextual-retrieval), em que a regra mudou o padrão e a
  recomendação contrária foi recusada.
- **Prova lacrada.** 10 perguntas guardadas fora do repositório, com o sha256 registrado antes; usadas uma
  única vez. Exemplo: [o lacre](docs/RAG.md#exploração-com-subagentes-sem-api--prova-final-lacrada).
- **Classificação cega.** Quem classifica as respostas não sabe qual versão respondeu; o mapa só é aberto
  depois. Exemplo: [Medição C](docs/RAG.md#ferramenta-de-limites--parte-3--resultado-da-medição-c-25112026).
- **Testes que provam que pegam o erro (mutantes).** Cada proteção é quebrada de propósito numa cópia do
  código, e o teste tem de falhar. Exemplo: [a calculadora, mutantes M1–M7](docs/RAG.md#ferramenta-de-limites--parte-1-temperaturas-22112026).
- **Uma variável por vez.** As missões mudam uma coisa de cada vez e comparam com a anterior. Exemplo:
  [Missão 9](docs/RAG.md#missão-9--formato-do-max-nas-respostas-pré-registro-antes-da-medição), que mudou só o
  formato.
- **Perguntas construídas a partir do trecho.** Primeiro se escolhe o trecho do manual; depois outro modelo,
  isolado (sem ver o mapa, o gabarito nem o código), escreve as perguntas. A ideia veio de um engenheiro no
  LinkedIn. A 1ª tentativa foi descartada sem leitura por falta de isolamento. Exemplo:
  [pré-registro](docs/RAG.md#perguntas-construídas--pré-registro-07122026-antes-de-existir-qualquer-pergunta)
  e [coleta](docs/RAG.md#coleta-das-perguntas-07122026).

## Como conferir em 5 minutos

Sem chave de API e sem rede (o `conftest.py` bloqueia o socket e ignora qualquer `.env`):

```bash
git clone https://github.com/maxwellnasci/meu-agente && cd meu-agente/orchestrator
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q                                  # a suíte inteira, ~1 min
python -m pytest tests/test_rag_limites.py -q        # só a calculadora: oráculo 874/874 e os mutantes
python -m orchestrator.rag.mini_q02 --resultado      # grátis: recalcula o 7/10 do frango a partir das respostas gravadas
```

O último comando só lê arquivos versionados em `fixtures/rag/explore/mini-q02/`: nenhuma chamada a modelo.

## Limites (leia antes de citar um número)

- **O manual é fictício:** 6 POPs de um supermercado inventado ([`fixtures/rag/supermercado/`](orchestrator/fixtures/rag/supermercado/)).
- **O RAG está desligado em produção.** `ORCHESTRATOR_RAG_ENABLED=false` é o padrão
  ([`config.py`](orchestrator/src/orchestrator/config.py)) e não houve deploy dele; o assistente em produção
  não usa o RAG ([docs/RAG.md](docs/RAG.md)).
- **O juiz LLM da avaliação não foi calibrado com humano.** As métricas de correção e fidelidade saem
  marcadas como "não calibradas" ([Missão 8](docs/RAG.md#resultado-da-missão-8---relatorio-20112026--juiz-não-calibrado)).
  As classificações cegas também foram feitas por LLM e conferidas pelo autor.
- **As amostras são pequenas:** 20 perguntas no [gabarito](orchestrator/fixtures/rag/gabarito.yaml) (17 com
  fonte), [prova lacrada](docs/RAG.md#exploração-com-subagentes-sem-api--prova-final-lacrada) de 10. Cada
  passo da busca é uma pergunta em 17: tendência, não prova estatística ([Resumo](docs/RAG.md#resumo-para-o-readme)).
- **A busca depende das palavras do manual.** Quando a pergunta usa as palavras do trecho, acerta 38/38 nos
  3 modos; quando não usa, o híbrido acerta 13/38. Nessas perguntas, o híbrido ficou abaixo do vetorial
  sozinho (19/38) ([perguntas construídas](docs/RAG.md#resultado-da-medição-14122026)).
- **Os motores mudaram no caminho:** DeepSeek V3 (via OpenRouter) até a Parte 2.2; `deepseek-flash` (API
  direta) na Parte 2.3 e na Parte 3. Números de motores diferentes não se comparam como se fossem o mesmo
  modelo ([emenda do motor](docs/RAG.md#emenda-de-24112026-antes-de-qualquer-resultado-da-medição-a-o-motor-deepseek-direto)).

## O que mais há aqui

| Tema | O que foi feito | Evidência |
|---|---|---|
| **Orquestração multi-agente** | Supervisor em LangGraph despacha para especialistas (programação, cibersegurança, automação n8n e o rag); memória por conversa em SQLite; streaming SSE | [`orchestrator/`](orchestrator/), [ARQUITETURA_ORQUESTRADOR.md](docs/ARQUITETURA_ORQUESTRADOR.md) |
| **Segurança de agentes (OWASP LLM Top 10)** | Confirmação com prazo e uso único antes de mudar produção; allowlist dos argumentos que vêm do LLM; bloqueio de alvos protegidos; limites de entrada | [SECURITY.md](SECURITY.md) |
| **Auditoria com provas** | 17 achados registrados com severidade, evidência e status, inclusive os que seguem abertos; os mais graves com PoC offline e correção guiada por teste | [SEGURANCA_AUDITORIA_2026-11-02.md](docs/SEGURANCA_AUDITORIA_2026-11-02.md) |
| **Engenharia de produção** | Webhook com HMAC, anti-replay e fila por remetente; imagem publicada no GHCR; moldes de servidor por cliente sem nenhuma porta exposta (prontos, sem cliente em uso) | [`extensions/`](extensions/), [`deployments/`](deployments/servidor-dedicado/), [`scripts/provision-client.sh`](scripts/provision-client.sh) |
| **Qualidade e supply chain** | 1.255 testes herméticos ([execução](https://github.com/maxwellnasci/meu-agente/actions/runs/46495297823)); CI com ruff, pytest, bandit, pip-audit, gitleaks (histórico completo, semanal) e shellcheck; actions fixadas por SHA | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |
| **Pós-incidentes documentados** | Falhas reais viraram documentos: o "coma eterno", o travamento de hooks e a criação indevida de workflow no n8n | [coma eterno](docs/RESOLUCAO_BUG_COMA_ETERNO.md), [hooks](docs/CASE_BUG4_INVESTIGACAO_COMPLETA.md), [n8n](docs/archive/P0_CONTENCAO_N8N_2026-09-06.md) |

## RAG: o que mais foi aprendido

O especialista `rag` responde sobre o manual **citando o POP e a seção**, e diz "o manual de procedimentos
não cobre isso" em vez de inventar. Tabelas completas (busca por passo, avaliação de ponta a ponta, custos)
estão no [docs/RAG.md](docs/RAG.md#resumo-para-o-readme).

- **Citação não garante verdade.** Na q10, a resposta citou o POP-04 §5 com uma frase que não existe nessa
  seção. Só um juiz de fidelidade, que compara a resposta com os trechos, pega isso
  ([achados da Missão 8](docs/RAG.md#calibração-parcial-graves-e-achados-20112026-depois-do-juiz)).
- **A regra escrita antes barrou duas "melhorias".** O reranking melhorou a ordem dos trechos (MRR 0,60 → 0,81),
  mas levou o p95 para 10,3 s ([Missão 7](docs/RAG.md#resultados--missão-7-reranking)). O formato v2 (Sim/Não
  na 1ª palavra) respondeu "Sim" para o frango a −10 °C ([Missão 9](docs/RAG.md#resultado-da-missão-9-missao9---comparar-20112026)).
- **Comparar números não é tarefa de busca nem de modelo.** O LLM extrai; o código compara. Foi isso que
  resolveu o frango.
- **A ficha falha para o lado seguro.** Quando não dá para verificar, a resposta pergunta (as 2 "perguntas"
  da v5 na prova lacrada pediam a categoria de um produto fora da tabela de sinônimos,
  [Medição C](docs/RAG.md#ferramenta-de-limites--parte-3--resultado-da-medição-c-25112026)).
- **Custo total da Parte 3** (as três medições, A, B e C): US$ 0,51 ([Custo da Parte 3](docs/RAG.md#custo-da-parte-3)).

## Arquitetura

```
 WhatsApp ──► Gateway OpenClaw ──► Orquestrador (FastAPI + LangGraph) ──► Especialistas
              plugin whatsapp-cloud   supervisor → despacha → redige         • programação / cibersegurança
              HMAC · anti-replay      /v1/turn · /tasks/stream (SSE)         • automação n8n (API REST)
              allowlist de remetentes token Bearer, fail-closed              • rag (manual; desligado em produção)
```

O LLM decide *o quê* fazer; **código determinístico decide se pode**. Fronteiras de confiança e o mapeamento
OWASP estão em [SECURITY.md](SECURITY.md).

## Stack

**Python 3.11+** · FastAPI · LangGraph · LangChain · Pydantic · httpx · SQLite (memória e índice do RAG:
FTS5 + sqlite-vec) · fastembed (embeddings locais) — **TypeScript** (plugins do gateway) — **Docker/Compose** ·
GitHub Actions · GHCR — **OpenClaw** (gateway de agentes), **n8n**, **WhatsApp Cloud API** — LLMs DeepSeek
(via OpenRouter em produção; `deepseek-flash` pela API direta nas medições da Parte 3).

## Estrutura

```
orchestrator/            cérebro LangGraph (FastAPI) + testes
  src/orchestrator/rag/    RAG: busca, ficha, calculadora, scripts de medição
  fixtures/rag/            manual fictício, gabarito e os dados brutos de cada medição
extensions/              plugins TypeScript do gateway (whatsapp-cloud, orchestrator-bridge, ask-max, ...)
deployments/servidor-dedicado/   moldes de servidor por cliente (zero portas publicadas)
scripts/                 provisionamento multi-cliente, deploy, heartbeat
templates/nichos/        AGENTS.md por nicho (clínica, suporte de TI)
docs/                    RAG.md, arquitetura, auditoria, post-mortems (docs/archive: relatórios históricos)
SECURITY.md              modelo de ameaças e mapa OWASP LLM Top 10
```

## Rodando os testes e as checagens

```bash
cd orchestrator
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev,security]"
ruff check . && python -m pytest -q      # hermético: sem .env e sem rede
bandit -r src -ll -q && pip-audit --skip-editable
```

A suíte tem **1.255 testes** que passam (mais 1 pulado e 1 falha esperada, marcada como `xfail`), no
[CI de 30/11/2026](https://github.com/maxwellnasci/meu-agente/actions/runs/46495297823) (Python 3.11) e
localmente (Python 3.14). O pulado é o único teste contra um n8n real, que exige `RUN_LIVE_N8N_TESTS=1` e
nunca roda no CI.

## Status

- **Em produção, no servidor (Contabo):** o canal WhatsApp Cloud, o gateway OpenClaw e o orquestrador
  LangGraph com autenticação por token, que falha fechado ([producao-contabo-token.md](docs/producao-contabo-token.md)).
  Último deploy do orquestrador: 02/11/2026, com as correções da auditoria ([WORKFLOW.md](WORKFLOW.md)).
  É o assistente pessoal do autor: um usuário.
- **No código, sem deploy:** o especialista `rag` e a ferramenta de limites, no `master` desde 25/11/2026
  ([PR #10](https://github.com/maxwellnasci/meu-agente/pull/10)). Desligados por padrão.
- **Roadmap:** [docs/PROXIMOS_PASSOS.md](docs/PROXIMOS_PASSOS.md).

## Aprendizados-chave

- **Sem prova, sem aprovação.** Toda correção nasce de um teste que falhava, e todo achado de segurança tem
  uma PoC reproduzível.
- **Guardrail em prompt não é guardrail.** O que importa é o que roda *antes* da ação.
- **Se a resposta depende de uma conta, a conta vai para o código.** O frango não se resolveu com prompt.
- **Alucinação elegante é mais perigosa que erro óbvio**, por isso o "não sei" é uma resposta profissional.
- **Decidir o critério antes de medir.** E aceitar o resultado quando ele contraria a expectativa.
- **Documentar o incidente vale mais que escondê-lo.**

## Sobre

Construído por **Max**, consultor de automação e IA em Curitiba (BR), com foco em agentes autônomos seguros
para pequenas e médias empresas.

## English summary

A LangGraph + FastAPI multi-agent system where **decisions that matter are made by tested code, not the LLM**;
in production, the author's personal WhatsApp assistant (one user). The RAG specialist, measured on a **fictional**
supermarket manual, is **off in production**. It accepted frozen chicken at −10 °C (limit −12 °C) in 7 of 10 samples,
DeepSeek V3 ([source](docs/exploracao/mini-teste-q02.md)); 3 new prompt versions did not fix it, so the comparison moved
to Python. On a sealed test of 10 unseen questions, the model alone got 3 of 10 temperature answers wrong; with the
calculator, 0 ([source](docs/RAG.md#ferramenta-de-limites--parte-3--resultado-da-medição-c-25112026)). Caveats: small samples
(20-question benchmark, 10-question sealed test), another model on the sealed test (`deepseek-flash`), an uncalibrated
LLM judge, blind grading by an LLM checked by the author. 1,255 hermetic tests ([CI run](https://github.com/maxwellnasci/meu-agente/actions/runs/46495297823)).
