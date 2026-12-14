# Perguntas construídas — revisão do autor (passo 4)

<!-- GERADO por `python -m orchestrator.rag.construidas --revisao` (orchestrator/src/orchestrator/rag/construidas.py).
     Não editar à mão: rodar de novo dá os mesmos bytes. -->

Sem busca, sem recall, sem LLM, sem rede. Regras e hipóteses: `docs/RAG.md`,
*Perguntas construídas — pré-registro*.

**Lacres conferidos (sha256):**
- `pacote_gemini.md` b66b3af1b83710278e493682ea4b7d958c1b39c7408c9faa0418ef7d9be1d1ff
- `mapa_alvos.yaml` 986b2c2d60bd27636988e2b7400ea842cf288ed3ede801e50e683b5ed5023f6c
- `respostas_gemini.txt` b158e51b8ec8d16514824dfd91eb445a86d9404f278992f614158c3bebbb35ab
- `--conferir` (pacote e mapa refeitos a partir do manual): OK

**Formato do `respostas_gemini.txt`:** 76 linhas; A01–A38 (38 IDs do mapa), cada um com
exatamente uma L e uma P; nenhuma vazia; 0 PULAR.

## Checagem de paráfrase (pré-registrada)

Sobreposição = fração dos termos de conteúdo DISTINTOS da pergunta (texto depois de "AxxL: "/"AxxP: ") que aparecem entre os termos do corpo da seção alvo (o mesmo texto que o Gemini viu e que o sha256 do mapa cobre; sem o cabeçalho e sem o aceita_também). Termos = orchestrator.rag.text.tokens com Bm25Config(stopwords=True, stemming=True): minúsculas, sem acento, códigos como "f 12", stopwords do projeto removidas e Snowball português.

| | mediana |
|---|---|
| L (literal) | 0,793 |
| P (paráfrase) | 0,000 |

Condição de validade do pré-registro (mediana P **<** mediana L): **PASSOU**.
A comparação L × P vale.

## Como usar esta revisão

- Pelo pré-registro, o autor só pode **descartar** (nunca editar) uma pergunta com **mais de uma
  resposta no manual ou nenhuma**. Cada descarte vai para `descartes.yaml` (`{id: A07P, motivo: "..."}`),
  num commit, **antes** de rodar a busca.
- A coluna **alerta** é só sugestão, com fatos verificáveis:
  - "P copia o trecho": a sobreposição de P é maior que a de L (calculado);
  - "outra seção também responde: <arquivo §seção> — "citação"": a citação é conferida pelo código como
    trecho literal da seção citada;
  - "sem resposta no trecho": a pergunta pede algo que o trecho não diz.
  - Vazio = sem alerta. Quem decide o descarte é o autor.
- Sobreposição em cada célula: fração (termos no trecho / termos de conteúdo da pergunta). Os termos
  de cada pergunta estão no anexo.

## Tabela

| ID | L (pergunta) | sobreposição L | P (pergunta) | sobreposição P | seção alvo | início do trecho (~25 palavras) | alerta |
|---|---|---|---|---|---|---|---|
| A01 | Quanto tempo cada caminhão pode ficar na doca e o que acontece se passar desse limite? | 0,400 (4/10) | Ei, se a carreta demorar demais pra descarregar, ela perde a vez? | 0,000 (0/7) | pop-01-recebimento-de-mercadorias.md §2. Horário da doca | - Fornecedores entregam de segunda a sábado, das **6h às 14h**. - Domingo e feriado só recebem **hortifrúti e pães**, das 6h às 10h. - … |  |
| A02 | Qual é a divergência de quantidade aceita na conferência da nota fiscal com o pedido de compra e onde ela é anotada? | 1,000 (9/9) | Chegou menos mercadoria do que a gente encomendou, até quanto de falta dá pra liberar ou já manda de volta? | 0,091 (1/11) | pop-01-recebimento-de-mercadorias.md §3. Conferência da nota fiscal | 1. O conferente compara a nota fiscal com o pedido de compra no sistema. 2. Divergência de quantidade de até **2%** do item é aceita … |  |
| A03 | Qual é a temperatura máxima aceita no recebimento de congelados, carnes resfriadas, laticínios e frios fatiados, e quando um congelado é recusado mesmo dentro da temperatura? | 0,846 (11/13) | Os potes de iogurte que acabaram de chegar no baú vieram morninhos, até quantos graus ainda pode entrar ou já barra? | 0,071 (1/14) | pop-01-recebimento-de-mercadorias.md §4. Temperatura na chegada | Medir com o termômetro tipo espeto em **3 volumes por lote** (início, meio e fim do caminhão). O F-07 também é o **registro de temperatura** … |  |
| A04 | Qual é a validade restante mínima exigida no recebimento para perecíveis e para não perecíveis? | 0,714 (5/7) | Gente, veio um lote de arroz e macarrão perto de vencer, com quanto tempo de folga no prazo dá pra deixar entrar? | 0,000 (0/13) | pop-01-recebimento-de-mercadorias.md §5. Validade mínima na entrada | - Perecíveis precisam chegar com pelo menos **70%** da vida útil restante. Exemplo: iogurte com validade total de 30 dias precisa ter no mínimo 21 … |  |
| A05 | O que fazer quando uma avaria é descoberta depois de assinado o canhoto e qual código de quebra deve ser lançado? | 0,800 (8/10) | Opa, só percebi que uns pacotes vieram rasgados agora que o caminhoneiro já saiu com o recibo dele, ainda consigo devolver ou como dou baixa nisso? | 0,000 (0/17) | pop-01-recebimento-de-mercadorias.md §6. Avarias na doca | - Caixa amassada sem dano ao produto: aceitar e separar para venda normal. - Embalagem primária violada, lata estufada ou vazamento: recusar e fotografar. As … |  |
| A06 | Depois da conferência, qual é o tempo máximo entre a doca e a câmara para congelados, resfriados e mercearia seca? | 1,000 (11/11) | Terminei de checar os paletes de carne que desceram do caminhão, até quando dá pra guardar no estoque gelado? | 0,000 (0/10) | pop-01-recebimento-de-mercadorias.md §7. Prazo para guardar | Depois da conferência, o tempo máximo entre a doca e a câmara é de **30 minutos** para congelados e resfriados e de **2 horas** para … |  |
| A07 | Em quais horários acontece a ronda de validade, quais setores cada uma cobre e até que horas o Formulário F-12 é entregue ao encarregado de perecíveis? | 0,786 (11/14) | Quando a gente passa checando o vencimento dos produtos nas prateleiras e quais seções a gente olha depois do almoço? | 0,000 (0/10) | pop-02-validade-e-pereciveis.md §2. Ronda diária de validade | - Toda loja faz a ronda de validade **duas vezes por dia**: às **7h30** (antes da abertura) e às **15h**. - A ronda da manhã … |  |
| A08 | Qual é o desconto da rebaixa para carnes resfriadas e para laticínios e frios faltando 3 dias para vencer, e quem pode aplicar a rebaixa? | 0,917 (11/12) | Tem uns iogurtes pertinho de passar do prazo, quanto a gente abate no preço e quem cuida de colar o adesivo? | 0,000 (0/11) | pop-02-validade-e-pereciveis.md §3. Rebaixa de preço por proximidade do vencimento | A rebaixa só pode ser aplicada pelo encarregado de perecíveis, com a etiqueta amarela "Oferta do Dia". \| Dias até vencer \| Laticínios e frios … |  |
| A09 | Até que horas o produto no dia do vencimento sai da gôndola, qual código de quebra usar e o que acontece se o lançamento não for feito no mesmo dia? | 0,688 (11/16) | Esqueci de dar baixa hoje nuns pacotes fora do prazo que tirei da prateleira, dá algum problema na contagem se eu deixar pra amanhã? | 0,000 (0/13) | pop-02-validade-e-pereciveis.md §4. Retirada de vencidos | 1. Produto no dia do vencimento sai da gôndola até as **8h**, antes da abertura da loja. 2. O item vencido é lançado como quebra … |  |
| A10 | Na reposição das gôndolas do Bom Preço, a regra é PVPS ou PEPS e como os produtos são organizados? | 0,778 (7/9) | Quando abasteço a prateleira com caixa nova, olho qual lote estraga antes ou qual veio ontem pra botar no fundo? | 0,000 (0/12) | pop-02-validade-e-pereciveis.md §5. Regra PVPS na reposição | A reposição segue **PVPS — Primeiro que Vence, Primeiro que Sai**: o produto com validade mais curta fica na frente da gôndola e o recém-chegado … |  |
| A11 | Em quais dias e horário acontece a coleta de doações e o que fazer com a sobra de padaria feita na loja nos outros dias? | 0,700 (7/10) | E os pães que ninguém comprou até fechar hoje na quarta, a gente junta pro pessoal da caridade buscar ou joga fora? | 0,000 (0/14) | pop-02-validade-e-pereciveis.md §6. Doação de excedentes | - Hortifrúti com aparência imperfeita (mas próprio para consumo) é separado ao longo da semana e doado ao banco de alimentos parceiro. - A coleta … |  |
| A12 | O que o operador ou fiscal deve fazer se o cliente encontrar um produto vencido antes de pagar, e quem precisa ser avisado no mesmo turno? | 0,643 (9/14) | O freguês achou essa bandeja passada do prazo antes de passar no caixa, posso só buscar outra boa pra ele ou chamo a chefia? | 0,000 (0/13) | pop-02-validade-e-pereciveis.md §7. Cliente encontrou produto vencido na gôndola<br>aceita também: pop-03-troca-e-devolucao.md §5. Produto vencido vendido pela loja | - O operador ou fiscal troca o produto na hora por um igual dentro da validade, **sem exigir nota fiscal**, se o cliente ainda não … |  |
| A13 | Onde são feitas as trocas e devoluções e qual é o horário de funcionamento desse balcão? | 0,667 (4/6) | Uma moça quer substituir uma mercadoria que comprou aqui, eu resolvo no PDV mesmo ou mando pra outro setor, e que horas lá abre e fecha? | 0,000 (0/13) | pop-03-troca-e-devolucao.md §1. Onde é feita a troca | Toda troca e devolução é feita **só no balcão de Atendimento ao Cliente**, nunca no caixa. O balcão funciona das **8h às 21h**, todos os … |  |
| A14 | O que fazer quando o cliente quer trocar um produto sem cupom fiscal e sem CPF localizado na compra? | 0,727 (8/11) | O freguês perdeu o papelzinho do caixa e também não cadastrou o documento dele na hora de pagar, ainda dá pra substituir a mercadoria ou qual o jeito? | 0,071 (1/14) | pop-03-troca-e-devolucao.md §2. Documento obrigatório | - Cupom fiscal ou nota fiscal da compra. - Sem cupom, a troca só é feita se a compra puder ser localizada no sistema pelo … |  |
| A15 | Qual é o prazo para troca de carne e frango e a loja aceita apenas foto do produto? | 0,778 (7/9) | Um senhor veio reclamar que o bife que levou ontem estragou, mas só mostrou a imagem no celular e jogou a peça fora, a gente substitui assim mesmo? | 0,111 (2/18) | pop-03-troca-e-devolucao.md §3. Prazo de troca — produtos perecíveis | Vale para carnes, frios, laticínios, padaria, hortifrúti e congelados. - Prazo de **24 horas** a partir do horário impresso no cupom. - O produto precisa … |  |
| A16 | Qual é o prazo de troca por arrependimento e por defeito em itens de mercearia seca, bebidas, limpeza, higiene e bazar, e o que orientar para eletroportáteis depois de 30 dias? | 0,812 (13/16) | Uma moça levou um liquidificador daqui faz uns dois meses e parou de funcionar agora, a loja ainda troca ou ela tem que procurar a marca? | 0,000 (0/15) | pop-03-troca-e-devolucao.md §4. Prazo de troca — produtos não perecíveis | Vale para mercearia seca, bebidas, limpeza, higiene e bazar. - **Arrependimento** (produto em perfeito estado, lacrado): até **7 dias corridos** após a compra. - **Defeito** … |  |
| A17 | Qual é o prazo de troca ou reembolso se o cliente comprou um produto já vencido e qual benefício ele recebe como pedido de desculpas? | 0,909 (10/11) | Eita, o freguês voltou depois de semanas mostrando que o biscoito já tava fora da validade quando levou daqui, além de devolver o dinheiro ele ganha algum crédito? | 0,000 (0/17) | pop-03-troca-e-devolucao.md §5. Produto vencido vendido pela loja | Se o cliente comprou um produto **já vencido** (data anterior à da compra): - Troca ou reembolso imediato, **em qualquer prazo**, sem limite de 24 … |  |
| A18 | Até qual valor o reembolso de compra no dinheiro ou Pix é feito em dinheiro no balcão e por quantos dias vale o vale-troca? | 0,833 (10/12) | A moça pagou em espécie e desistiu da mercadoria, até quanto a gente entrega na hora em notas e quanto tempo dura se ela preferir ficar com o voucher? | 0,062 (1/16) | pop-03-troca-e-devolucao.md §6. Forma de reembolso | - Compra no dinheiro ou Pix: reembolso em dinheiro no balcão até **R$ 300,00**. Acima disso, reembolso por Pix em até **2 dias úteis**. - … |  |
| A19 | A loja aceita troca de cartões-presente, recargas de celular ou produtos fracionados no balcão de frios por pedido do cliente? | 0,769 (10/13) | O rapaz mandou cortar presunto na balança, levou pra casa e agora quer devolver porque desistiu, mas não tá estragado — a gente troca isso? | 0,000 (0/15) | pop-03-troca-e-devolucao.md §7. O que não tem troca | - Produtos de higiene íntima abertos (absorventes, roupa íntima, escovas de dente). - Produtos fracionados no balcão de frios **por pedido do cliente**, salvo defeito … | A19L: outra seção também responde: pop-03-troca-e-devolucao.md §3. Prazo de troca — produtos perecíveis — "Vale para carnes, frios, laticínios, padaria, hortifrúti e congelados. - Prazo de **24 horas** a partir do horário impresso no cupom."<br>A19P: outra seção também responde: pop-03-troca-e-devolucao.md §3. Prazo de troca — produtos perecíveis — "Vale para carnes, frios, laticínios, padaria, hortifrúti e congelados. - Prazo de **24 horas** a partir do horário impresso no cupom." |
| A20 | Como é dividido o fundo de troco de R$ 200,00 na abertura de caixa e qual formulário o operador e o tesoureiro assinam? | 0,917 (11/12) | É meu dia de estrear atendendo no checkout, quanto tempo mais cedo preciso bater o ponto e o que eu confiro nos aparelhos antes de liberar a fila? | 0,062 (1/16) | pop-04-abertura-e-fechamento-de-caixa.md §1. Abertura do caixa | 1. O operador chega **15 minutos antes** do início do turno. 2. Retira na tesouraria a gaveta com o **fundo de troco de R$ 200,00**: … |  |
| A21 | A partir de qual valor em dinheiro na gaveta o PDV bloqueia novas vendas em dinheiro e para onde vai o malote da sangria? | 0,900 (9/10) | Gente, o terminal travou e não libera pagamento em espécie, com qual montante isso ocorre e quem vem buscar as notas acumuladas? | 0,000 (0/13) | pop-04-abertura-e-fechamento-de-caixa.md §2. Sangria | - Quando a gaveta passa de **R$ 800,00 em dinheiro**, o PDV bloqueia novas vendas em dinheiro até a sangria ser feita. - O fiscal … |  |
| A22 | A loja aceita cheque e quais são as condições de parcelamento no cartão de crédito? | 0,571 (4/7) | O freguês quer saber se dá pra dividir a conta dele sem acréscimo e a partir de quanto a gente libera isso? | 0,083 (1/12) | pop-04-abertura-e-fechamento-de-caixa.md §3. Pagamentos aceitos | - Dinheiro, Pix (QR Code na tela do PDV), cartões de débito e crédito, vale-alimentação e vale-refeição das bandeiras credenciadas. - Cheque **não** é aceito. … |  |
| A23 | Quando o cancelamento de item ou cupom exige senha do fiscal de caixa e a partir de qual valor precisa também da assinatura do gerente de loja? | 0,769 (10/13) | Bati um produto errado aqui mas ainda não fechei a conta do cliente, consigo estornar eu mesmo ou tenho que chamar a chefia? | 0,000 (0/13) | pop-04-abertura-e-fechamento-de-caixa.md §4. Cancelamento de item e de cupom | - Cancelamento de item **antes** de finalizar a venda: o próprio operador faz. - Cancelamento de item depois de finalizada a venda, ou do cupom … |  |
| A24 | Qual relatório o operador imprime ao encerrar o turno no PDV e o que ele entrega ao tesoureiro junto com o Formulário F-02? | 0,909 (10/11) | Tô acabando meu expediente no terminal agora, qual papel eu puxo da máquina e o que eu levo lá pra sala do cofre conferir comigo? | 0,000 (0/12) | pop-04-abertura-e-fechamento-de-caixa.md §5. Fechamento do caixa | 1. O operador encerra o turno no PDV e imprime o relatório **"Leitura X"**. 2. Conta o dinheiro da gaveta, separa o fundo de troco … |  |
| A25 | O que acontece quando há diferença acima de R$ 50,00 no fechamento do caixa e quando o operador vai para reciclagem obrigatória de 4 horas? | 1,000 (13/13) | Errei a conta da gaveta no fim do expediente, até quanto não dá nada e se repetir várias vezes eu tenho que fazer algum treinamento? | 0,071 (1/14) | pop-04-abertura-e-fechamento-de-caixa.md §6. Diferença de caixa | \| Diferença no fechamento \| O que acontece \| \|-------------------------\|----------------\| \| Até R$ 5,00 (para mais ou para menos) \| Tolerância: anotar no F-02, sem … |  |
| A26 | O que o operador faz ao identificar uma nota suspeita com a caneta detectora e para onde a nota é encaminhada depois? | 0,667 (6/9) | Acho que o freguês pagou com cédula falsa aqui, como eu testo e se der problema eu deixo ele levar de volta ou retenho? | 0,000 (0/12) | pop-04-abertura-e-fechamento-de-caixa.md §7. Moeda falsa | - Nota suspeita: o operador usa a caneta detectora e, se confirmado, **não devolve a nota ao cliente** e chama o fiscal. - O fiscal … |  |
| A27 | Quais adornos são proibidos na área de manipulação de alimentos e o que o manipulador deve fazer se estiver com febre ou ferida na mão? | 0,667 (8/12) | Fiz um corte no dedo e acordei passando mal do estômago, posso trabalhar preparando comida hoje ou tenho que comunicar o responsável antes de começar? | 0,062 (1/16) | pop-05-higienizacao-e-seguranca-alimentar.md §1. Higiene pessoal dos manipuladores | - Uniforme completo e limpo, touca cobrindo todo o cabelo e sapato fechado antideslizante. - Proibido usar anel, aliança, relógio, brinco, piercing aparente, unha postiça … |  |
| A28 | Qual produto, diluição e tempo de contato são usados na sanitização de hortifrúti e o que nunca se deve misturar com cloro? | 0,818 (9/11) | Pessoal, vou higienizar as frutas e verduras aqui, quanto da solução desinfetante eu coloco na água e quanto ficam de molho? | 0,000 (0/11) | pop-05-higienizacao-e-seguranca-alimentar.md §2. Diluição dos produtos de limpeza | \| Uso \| Produto \| Diluição \| Tempo de contato \| \|-----------------------------------\|-----------------------------\|--------------------\|------------------\| \| Bancadas e utensílios \| Detergente neutro \| 10 ml por litro \| … |  |
| A29 | Com que frequência os fatiadores de frios e as câmaras frias devem ser higienizados e onde cada limpeza é registrada? | 0,778 (7/9) | Acabei de cortar mortadela na máquina e agora o cliente pediu mussarela, já tenho que lavar o aparelho de novo ou dá pra esperar? | 0,000 (0/12) | pop-05-higienizacao-e-seguranca-alimentar.md §3. Cronograma de limpeza | - Bancadas do açougue e da padaria: a cada **2 horas** e no fim do turno. - Fatiadores de frios: desmontar e higienizar a cada … |  |
| A30 | Quais são as faixas de temperatura das câmaras e expositores, em quais horários são anotadas na Planilha P-06 e o que fazer se o expositor ficar fora da faixa por mais de 2 horas? | 0,786 (11/14) | A geladeira dos iogurtes deu pane e ficou morna um tempão aqui na loja, quando consertar eu posso deixar as mercadorias lá mesmo ou alguém precisa liberar? | 0,000 (0/16) | pop-05-higienizacao-e-seguranca-alimentar.md §4. Temperatura de armazenamento e exposição | - Câmara e expositor de congelados: **−18 °C ou menos**. - Câmara e balcão de resfriados (carnes): de **0 °C a 4 °C**. - Laticínios … |  |
| A31 | De quanto em quanto tempo é feita a dedetização e desratização, onde fica o certificado e o que fazer ao ver sinal de praga? | 0,636 (7/11) | Socorro, vi uma barata correndo perto do estoque agora, pra quem eu ligo e precisa fechar o corredor? | 0,000 (0/11) | pop-05-higienizacao-e-seguranca-alimentar.md §5. Controle de pragas | - Empresa terceirizada faz a dedetização e desratização **a cada 30 dias**. - O certificado da última aplicação fica exposto no quadro de avisos da … |  |
| A32 | Onde deve ser feito o descongelamento, se o produto descongelado pode ser recongelado e qual a validade máxima da nova etiqueta? | 0,800 (8/10) | Tirei umas peças de frango do freezer, dá pra botar embaixo da torneira pra amolecer rápido e se sobrar consigo guardar no gelo de novo? | 0,071 (1/14) | pop-05-higienizacao-e-seguranca-alimentar.md §6. Descongelamento | - Descongelar só dentro da câmara de resfriados (de 0 °C a 4 °C), **nunca em temperatura ambiente ou em água corrente**. - Produto descongelado … |  |
| A33 | A que horas os preços novos chegam do escritório central e até que horas o repositor deve trocar as etiquetas alteradas na área de venda? | 0,857 (12/14) | Quando a matriz manda os valores atualizados pra cá e até quando preciso substituir os cartazes nas prateleiras de manhã cedo? | 0,083 (1/12) | pop-07-precos-e-promocoes.md §1. Atualização de preços | - Os preços novos chegam do escritório central para o sistema da loja todo dia às **5h**. - O repositor de etiquetas imprime as etiquetas … |  |
| A34 | Qual é o significado das etiquetas branca, amarela, vermelha e verde? | 1,000 (6/6) | Pessoal, esqueci a diferença entre os tons das plaquinhas na prateleira, qual que a gente usa pro clube da loja? | 0,000 (0/11) | pop-07-precos-e-promocoes.md §2. Cores das etiquetas | \| Cor da etiqueta \| Significado \| \|-----------------\|-------------\| \| Branca \| Preço normal \| \| Amarela \| "Oferta do Dia" — rebaixa por validade (ver … |  |
| A35 | O que fazer quando o preço da gôndola for menor que o do caixa, qual formulário o fiscal preenche e em quanto tempo o repositor corrige a etiqueta? | 0,714 (10/14) | Passou um sabão no leitor mais alto do que vinha marcado na prateleira, eu cobro o valor mais baixo mesmo e quem libera a mudança no terminal? | 0,067 (1/15) | pop-07-precos-e-promocoes.md §3. Divergência entre etiqueta e caixa | - Se o preço da gôndola for **menor** que o do caixa, o cliente paga o **menor preço**, sem discussão. O operador chama o fiscal, … |  |
| A36 | De que dia a que dia vale o encarte, quando são montadas as pontas de gôndola e qual é o limite de compra por CPF por dia? | 0,889 (8/9) | Um freguês quer levar um fardo inteiro do mesmo refrigerante que entrou no tabloide da semana, tem teto de quantas garrafas ele pode passar? | 0,067 (1/15) | pop-07-precos-e-promocoes.md §4. Encarte semanal | - O encarte vale de **quinta-feira a quarta-feira**. - A montagem das pontas de gôndola do encarte é feita na **quarta à noite**, depois do … |  |
| A37 | Na promoção "Leve 3, Pague 2", itens de marcas diferentes combinam e o que o operador faz se o PDV não aplicar o desconto automaticamente? | 0,875 (14/16) | A moça pegou sabonetes de fabricantes variados praquela promoção de comprar vários e sair brinde, dá pra misturar ou só se o cartazinho avisar? | 0,071 (1/14) | pop-07-precos-e-promocoes.md §5. Leve 3, Pague 2 e promoções por quantidade | - O desconto é aplicado automaticamente pelo PDV ao passar a terceira unidade. O operador não digita desconto manual. - Se o PDV não aplicar, … |  |
| A38 | Quando um produto está sem etiqueta, como o operador consulta o preço no PDV e quem o fiscal avisa para colocar a etiqueta em até 30 minutos? | 0,846 (11/13) | O cliente trouxe um pote sem nada marcando quanto custa na prateleira, como eu vejo o valor no terminal e qual o prazo pra alguém ir lá pôr o papelzinho? | 0,000 (0/15) | pop-07-precos-e-promocoes.md §6. Preço de produto sem etiqueta | - O operador consulta o preço no PDV pelo código de barras. - O fiscal avisa o repositor do corredor, que coloca a etiqueta em … |  |

## Anexo: termos de conteúdo de cada pergunta

Termos normalizados (sem acento, com stemming), como o BM25 os vê.

- **A01L** — no trecho: cad, caminha, doc, pass · fora: acontec, fic, limit, pod, quant, temp
- **A01P** — no trecho: — · fora: carret, dem, demor, descarreg, ei, perd, vez
- **A02L** — no trecho: aceit, anot, compr, conferenc, divergenc, fiscal, not, ped, quantidad · fora: —
- **A02P** — no trecho: ate · fora: cheg, encomend, falt, gent, liber, mand, men, mercador, quant, volt
- **A03L** — no trecho: aceit, carn, congel, fati, fri, laticini, mesm, receb, recus, resfri, temperatur · fora: dentr, maxim
- **A03P** — no trecho: ate · fora: acab, aind, barr, bau, cheg, entrar, graus, iogurt, morninh, pod, pot, quant, vier
- **A04L** — no trecho: minim, nao, pereciv, restant, validad · fora: exig, receb
- **A04P** — no trecho: — · fora: arroz, deix, entrar, folg, gent, lot, macarra, pert, praz, quant, temp, vei, venc
- **A05L** — no trecho: assin, avar, canhot, codig, depo, descobert, lanc, quebr · fora: dev, faz
- **A05P** — no trecho: — · fora: agor, aind, baix, caminhoneir, consig, del, devolv, dou, niss, opa, pacot, perceb, rasg, recib, saiu, so, vier
- **A06L** — no trecho: cam, conferenc, congel, depo, doc, entre, maxim, merc, resfri, sec, temp · fora: —
- **A06P** — no trecho: — · fora: ate, caminha, carn, chec, desc, estoqu, gel, guard, palet, termin
- **A07L** — no trecho: ate, cad, cobr, encarreg, entreg, f 12, formulari, pereciv, rond, setor, validad · fora: acontec, hor, horari
- **A07P** — no trecho: — · fora: almoc, chec, depo, gent, olha, pass, prateleir, produt, seco, venciment
- **A08L** — no trecho: 3, aplic, carn, descont, dias, fri, laticini, pod, rebaix, resfri, venc · fora: falt
- **A08P** — no trecho: — · fora: abat, ades, col, cuid, gent, iogurt, pass, pertinh, praz, prec, quant
- **A09L** — no trecho: ate, codig, dia, feit, gondol, lancament, mesm, produt, quebr, sai, venciment · fora: acontec, for, hor, nao, usar
- **A09P** — no trecho: — · fora: amanh, baix, contag, dar, deix, esquec, for, hoj, pacot, prateleir, praz, problem, tir
- **A10L** — no trecho: bom, gondol, peps, prec, produt, pvps, reposica · fora: organiz, regr
- **A10P** — no trecho: — · fora: abastec, antes, bot, caix, estrag, fund, lot, nov, olho, ontem, prateleir, vei
- **A11L** — no trecho: acontec, colet, dias, feit, loj, pad, sobr · fora: doaco, faz, horari
- **A11P** — no trecho: — · fora: ate, busc, caridad, compr, fech, for, gent, hoj, jog, junt, ningu, paes, pessoal, quart
- **A12L** — no trecho: avis, client, fiscal, mesm, oper, pag, produt, turn, venc · fora: antes, dev, encontr, faz, precis
- **A12P** — no trecho: — · fora: achou, antes, bandej, boa, busc, caix, cham, chef, fregu, pass, poss, praz, so
- **A13L** — no trecho: balca, feit, funcion, troc · fora: devoluco, horari
- **A13P** — no trecho: — · fora: abre, compr, fech, hor, mand, mercador, mesm, moc, pdv, quer, resolv, setor, substitu
- **A14L** — no trecho: client, compr, cpf, cupom, fiscal, localiz, sem, troc · fora: faz, produt, quer
- **A14P** — no trecho: nao · fora: aind, cadastr, caix, del, document, fregu, hor, jeit, mercador, pag, papelzinh, perd, substitu
- **A15L** — no trecho: aceit, carn, fot, frang, praz, produt, troc · fora: apen, loj
- **A15P** — no trecho: mesm, so · fora: assim, bif, celul, estrag, for, gent, imag, jog, lev, mostr, ontem, pec, reclam, senhor, substitu, vei
- **A16L** — no trecho: 30, arrepend, baz, beb, defeit, depo, dias, eletroportat, higien, limpez, merc, orient, sec · fora: itens, praz, troc
- **A16P** — no trecho: — · fora: agor, aind, daqu, dois, faz, funcion, lev, liquidific, loj, marc, mes, moc, par, procur, troc
- **A17L** — no trecho: client, compr, desculp, ped, praz, produt, receb, reembols, troc, venc · fora: benefici
- **A17P** — no trecho: — · fora: alem, biscoit, credit, daqu, depo, devolv, dinheir, eit, for, fregu, ganh, lev, mostr, seman, tav, validad, volt
- **A18L** — no trecho: ate, balca, compr, dias, dinheir, pix, reembols, troc, val, valor · fora: feit, quant
- **A18P** — no trecho: ate · fora: desist, dur, entreg, espec, fic, gent, hor, mercador, moc, not, pag, prefer, quant, temp, vouch
- **A19L** — no trecho: balca, carto, celul, client, fracion, fri, ped, present, produt, recarg · fora: aceit, loj, troc
- **A19P** — no trecho: — · fora: agor, balanc, cas, cort, desist, devolv, estrag, gent, lev, mand, nao, presunt, quer, rapaz, troc
- **A20L** — no trecho: 00, 200, abertur, assin, caix, formulari, fund, oper, r, tesoureir, troc · fora: divid
- **A20P** — no trecho: antes · fora: aparelh, atend, bat, ced, checkout, confir, dia, estre, fil, liber, mais, pont, precis, quant, temp
- **A21L** — no trecho: bloqu, dinheir, gavet, malot, nov, pdv, sangr, valor, vend · fora: part
- **A21P** — no trecho: — · fora: acumul, busc, espec, gent, lib, montant, nao, not, ocorr, pagament, terminal, trav, vem
- **A22L** — no trecho: aceit, chequ, credit, parcel · fora: carta, condico, loj
- **A22P** — no trecho: sem · fora: acrescim, cont, del, divid, fregu, gent, lib, part, quant, quer, sab
- **A23L** — no trecho: assinatur, caix, cancel, cupom, fiscal, gerent, item, loj, precis, senh · fora: exig, part, valor
- **A23P** — no trecho: — · fora: aind, bat, cham, chef, client, consig, cont, errad, estorn, fech, mesm, nao, produt
- **A24L** — no trecho: encerr, entreg, f 02, formulari, imprim, oper, pdv, relatori, tesoureir, turn · fora: junt
- **A24P** — no trecho: — · fora: acab, agor, cofr, comig, confer, expedient, lev, maquin, papel, pux, sal, terminal
- **A25L** — no trecho: 00, 4, 50, acim, acontec, caix, diferenc, fechament, hor, obrigator, oper, r, reciclag · fora: —
- **A25P** — no trecho: ate · fora: cont, erre, expedient, faz, fim, gavet, nad, nao, quant, repet, treinament, var, vez
- **A26L** — no trecho: canet, detector, encaminh, not, oper, suspeit · fora: depo, faz, identific
- **A26P** — no trecho: — · fora: acho, cedul, deix, der, fals, fregu, lev, pag, problem, retenh, test, volt
- **A27L** — no trecho: aliment, are, febr, fer, manipul, manipulaca, mao, proib · fora: adorn, dev, estiv, faz
- **A27P** — no trecho: antes · fora: acord, com, comec, comunic, cort, ded, estomag, fiz, hoj, mal, pass, poss, prepar, responsavel, trabalh
- **A28L** — no trecho: clor, contat, diluica, hortifrut, mistur, nunc, produt, sanitizaca, temp · fora: dev, usad
- **A28P** — no trecho: — · fora: agu, coloc, desinfet, fic, frut, higieniz, molh, pessoal, quant, soluca, verdur
- **A29L** — no trecho: cad, cam, fatiador, fri, higieniz, limpez, registr · fora: dev, frequenc
- **A29P** — no trecho: — · fora: acab, agor, aparelh, client, cort, esper, lav, maquin, mortadel, mussarel, nov, ped
- **A30L** — no trecho: 2, anot, cam, expositor, faix, for, hor, mais, p 06, planilh, temperatur · fora: faz, fic, horari
- **A30P** — no trecho: — · fora: algu, consert, deix, deu, fic, geladeir, iogurt, liber, loj, mercador, mesm, morn, pan, poss, precis, tempa
- **A31L** — no trecho: certific, dedetizaca, desratizaca, faz, fic, prag, sinal · fora: feit, quant, temp, ver
- **A31P** — no trecho: — · fora: agor, barat, corr, corredor, estoqu, fech, lig, pert, precis, socorr, vi
- **A32L** — no trecho: descongel, etiquet, maxim, nov, pod, produt, recongel, validad · fora: dev, feit
- **A32P** — no trecho: nov · fora: amolec, bot, consig, embaix, frang, freez, gel, guard, pec, rap, sobr, tir, torneir
- **A33L** — no trecho: alter, are, ate, central, cheg, escritori, etiquet, nov, prec, repositor, troc, vend · fora: dev, hor
- **A33P** — no trecho: ate · fora: atualiz, ca, cartaz, ced, mand, manh, matriz, prateleir, precis, substitu, valor
- **A34L** — no trecho: amarel, branc, etiquet, signific, verd, vermelh · fora: —
- **A34P** — no trecho: — · fora: club, diferenc, entre, esquec, gent, loj, pessoal, plaquinh, prateleir, tons, usa
- **A35L** — no trecho: caix, corrig, etiquet, fiscal, for, formulari, gondol, menor, prec, repositor · fora: faz, preench, quant, temp
- **A35P** — no trecho: mais · fora: alto, baix, cobr, leitor, lib, marc, mesm, mudanc, pass, prateleir, saba, terminal, valor, vinh
- **A36L** — no trecho: compr, cpf, dia, encart, gondol, limit, pont, val · fora: mont
- **A36P** — no trecho: mesm · fora: entrou, fard, fregu, garraf, inteir, lev, pass, pod, quant, quer, refriger, seman, tabloid, tet
- **A37L** — no trecho: 2, 3, aplic, automat, combin, descont, diferent, itens, lev, marc, nao, oper, pag, pdv · fora: faz, promoca
- **A37P** — no trecho: so · fora: avis, brind, cartazinh, compr, fabric, mistur, moc, peg, praquel, promoca, sabonet, sair, vari
- **A38L** — no trecho: 30, ate, avis, coloc, consult, etiquet, fiscal, minut, oper, pdv, prec · fora: produt, sem
- **A38P** — no trecho: — · fora: algu, client, cust, marc, nad, papelzinh, pot, prateleir, praz, quant, sem, terminal, troux, valor, vej
