# Arquitetura — Real Return

O Real Return é um pipeline de dados orquestrado pelo **Apache Airflow 3.4** que busca o preço do bitcoin na Binance e a cotação do dólar no Banco Central, organiza os dados em três camadas (**Bronze → Silver → Gold**) num PostgreSQL e entrega ao investidor, num painel em **Streamlit**, o BTC em reais, a decomposição do retorno entre BTC e câmbio, indicadores técnicos e alertas.

Tudo sobe com `cp .env.example .env` e `docker compose up`, sem cadastro, chave de API ou clique manual. A configuração vem toda de variáveis de ambiente ([ADR 0021](adr/0021-configuracao-variaveis-de-ambiente.md)).

> O problema de negócio está descrito no [Documento de Visão](visao.md). As decisões estão registradas nos [ADRs](adr/README.md), e as tabelas, no [Modelo de dados](modelo-de-dados.md).

## Como ler este documento

Os diagramas seguem o [modelo C4](https://c4model.com) e são gerados a partir de um único arquivo, [`c4/workspace.dsl`](c4/workspace.dsl), escrito em [Structurizr DSL](https://docs.structurizr.com/dsl). Cada elemento e cada relação são definidos uma única vez no modelo; os diagramas são visões (recortes) desse mesmo modelo. Por isso, uma mudança no modelo se reflete em todos os diagramas.

O documento segue o caminho do dado, do mais geral ao mais detalhado:

| Nível | Visões | Pergunta que respondem |
| --- | --- | --- |
| 1 — Contexto | C1 | Quem usa o sistema e de quais sistemas ele depende? |
| 2 — Containers | C2a, C2b | Quais peças sobem no `docker compose up` e como os dados passam por elas? |
| 3 — Componentes | C3a a C3d | O que acontece dentro do Airflow, camada por camada? |
| Dinâmicas | 3 fluxos | O que acontece numa execução real, passo a passo? |
| Implantação | 1 visão | Em qual container Docker roda cada peça? |

A organização do código em pacotes está no [ADR 0018](adr/0018-estrutura-repositorio-uv-workspace.md).

O nível 4 (código) não é desenhado: ele mudaria a cada commit, e o próprio C4 o trata como opcional.

---

## 1. Contexto

![C1 — Contexto](img/C1-Contexto.png)

Dois públicos usam o sistema:

- o **investidor**, que acompanha o BTC em reais e quer saber de onde veio o resultado;
- o **engenheiro de dados**, que opera o pipeline e acompanha a saúde dos dados.

O sistema depende de duas fontes públicas, sem chave de acesso: a API de dados de mercado da **Binance** (velas do BTCUSDT) e o **SGS do Banco Central** (série 1, dólar comercial). A escolha das fontes está no [ADR 0004](adr/0004-fontes-binance-bcb.md).

---

## 2. Containers

O nível 2 é apresentado em duas visões, uma para cada história.

### 2.1 Fluxo de dados

![C2a — Fluxo de dados](img/C2a-Fluxo-de-dados.png)

O **Airflow Scheduler** busca os dados nas fontes e os grava em camadas. O **Painel** só lê.

| Camada | Tabelas | Conteúdo | Quem escreve | Quem lê |
| --- | --- | --- | --- | --- |
| Bronze | `bronze.api_responses` | Resposta das APIs como chegou (`jsonb`) | Scheduler | Scheduler |
| Silver | `silver.candles`, `silver.usd_brl` | Dados tipados, só velas fechadas, com `reference_date` e `updated_at` | Scheduler | Scheduler |
| Gold | `gold.hourly_metrics`, `gold.daily_returns`, `gold.alerts` | BTC em reais e indicadores por vela, retorno decomposto por dia, alertas | Scheduler | Painel |
| Auditoria e controle | `audit.pipeline_runs`, `control.gold_watermark` | Volume, falhas e fallback por execução; marca d'água da Gold | Scheduler | Painel |

As quatro camadas são schemas do mesmo banco (`realreturn`) e aparecem separadas porque têm regras, chaves e consumidores diferentes. O Painel acessa o banco com um usuário somente leitura e nunca enxerga a Bronze nem a Silver.

Decisões relacionadas: arquitetura medalhão ([ADR 0003](adr/0003-arquitetura-medalhao.md)), Bronze no Postgres sem object storage ([ADR 0016](adr/0016-bronze-sem-object-storage.md)), idempotência ([ADR 0005](adr/0005-idempotencia-chaves-naturais-upsert.md)).

### 2.2 Plataforma Airflow

![C2b — Plataforma Airflow](img/C2b-Plataforma-Airflow.png)

O Airflow roda com os três serviços obrigatórios da versão 3:

| Serviço | Papel |
| --- | --- |
| Scheduler | Agenda as DAGs e executa as tarefas como subprocessos (LocalExecutor) |
| DAG Processor | Lê os arquivos de DAG e grava a versão serializada no banco de metadados |
| API Server | Interface web, API REST e Execution API, pela qual as tarefas reportam o estado |

Ficaram de fora, de propósito, os workers separados e o Redis (desnecessários com o LocalExecutor) e o Triggerer (nenhuma tarefa do projeto é adiável). Ver [ADR 0002](adr/0002-localexecutor-postgres-unico.md).

---

## 3. Componentes do Airflow Scheduler

O nível 3 do Scheduler é apresentado em quatro fatias, na ordem do caminho do dado. São recortes do mesmo container, não quatro containers diferentes.

### 3.1 Orquestração

![C3a — Orquestração](img/C3a-Orquestracao.png)

| DAG | Gatilho | O que faz |
| --- | --- | --- |
| `btc_ingestion` | De hora em hora | Ingere as velas da última hora e atualiza o Asset `silver.candles` |
| `usd_brl_ingestion` | Dias úteis, no fim do dia | Ingere os últimos 5 dias úteis do dólar e atualiza o Asset `silver.usd_brl` |
| `historical_load` | `@once`, na primeira subida | Carrega o histórico (parâmetro `days`, padrão 90) e atualiza os dois Assets |
| `gold` | `silver.candles` **ou** `silver.usd_brl` | Recalcula a Gold a partir do dia mais antigo alterado |

As três DAGs de ingestão usam a mesma fábrica, `ingestion_pipeline(source, window)`, e mudam apenas a fonte e a janela. Assim, a carga histórica passa pelo mesmo contrato, pelos mesmos portões e pela mesma auditoria que a ingestão regular.

Decisões relacionadas: DAGs e agendamento por dados ([ADR 0010](adr/0010-dags-agendamento-por-dados.md)), carga histórica ([ADR 0015](adr/0015-carga-historica.md)), fábrica de ingestão ([ADR 0017](adr/0017-fabrica-de-ingestao.md)).

### 3.2 Extração: da API até a Bronze

![C3b — Extração](img/C3b-Extracao.png)

Os clientes `binance_client` e `bcb_client` buscam os dados da janela. Se a API continuar indisponível na última tentativa, eles leem o **retrato de amostra** guardado no repositório (`packages/pipeline/src/pipeline/samples/`). Toda gravação na Bronze passa por uma única função, `write_bronze(source, window, payload)`.

Decisões relacionadas: resiliência e fallback ([ADR 0011](adr/0011-resiliencia-apis-externas.md)).

### 3.3 Carga: da Bronze até a Silver

![C3c — Carga Silver](img/C3c-Carga-Silver.png)

O `silver_loader` lê a resposta da janela na Bronze, valida o **contrato com a fonte** em Pandera e grava na Silver com um upsert feito em SQL, direto do `jsonb` da Bronze, que só regrava as linhas que mudaram. Em seguida, o `quality_checks` roda os portões de qualidade sobre o intervalo que acabou de ser carregado. Só se todos passarem, o Asset da Silver é atualizado e a Gold é disparada. Se o contrato ou um portão reprova, a camada seguinte não roda, e a resposta original continua na Bronze para investigação.

Decisões relacionadas: fuso horário e dia de referência ([ADR 0006](adr/0006-fuso-horario-dia-de-referencia.md)), somente velas fechadas ([ADR 0008](adr/0008-somente-velas-fechadas.md)), contrato com Pandera ([ADR 0013](adr/0013-contrato-fontes-pandera.md)), carga da Silver e portões ([ADR 0024](adr/0024-carga-silver-e-portoes.md)).

### 3.4 Gold

![C3d — Gold](img/C3d-Gold.png)

O `gold_builder` faz a **recomputação guiada por alterações**:

1. registra o horário de início da execução;
2. procura, na Silver, o dia mais antigo com `updated_at` posterior à marca d'água (`control.gold_watermark`);
3. recua o período de aquecimento do indicador mais longo;
4. recalcula a Gold desse ponto até o presente, com upsert;
5. só então avança a marca d'água para o horário registrado no passo 1.

A mesma regra cobre a vela nova de cada hora, o dólar que chega atrasado e a carga histórica completa. O BTC em reais usa o último dólar disponível, e a decomposição do retorno usa log-retornos.

A Gold tem três tabelas, em duas granularidades ([ADR 0019](adr/0019-granularidade-gold.md)):

| Tabela | Uma linha por | Conteúdo |
| --- | --- | --- |
| `gold.hourly_metrics` | vela | BTC em reais, médias móveis, RSI e Bandas de Bollinger |
| `gold.daily_returns` | dia de referência | Retorno em reais, decomposto entre BTC e câmbio |
| `gold.alerts` | entrada em uma condição | Alertas de RSI, Bollinger e variação do dólar |

As colunas, chaves e regras de cada tabela estão no [Modelo de dados](modelo-de-dados.md).

Decisões relacionadas: dólar em dias sem cotação ([ADR 0007](adr/0007-dolar-dias-sem-cotacao.md)), retornos logarítmicos ([ADR 0009](adr/0009-retornos-logaritmicos.md)), granularidade da Gold ([ADR 0019](adr/0019-granularidade-gold.md)), regras da recomputação ([ADR 0025](adr/0025-recomputacao-da-gold.md)), indicadores, alertas e portões ([ADR 0027](adr/0027-indicadores-alertas-e-portoes-da-gold.md)).

---

## 4. Fluxos em execução

### 4.1 Resiliência: falha da Binance e fallback

![Fluxo BTC — falha e fallback](img/Fluxo-BTC-falha-e-fallback.png)

A Binance responde com erro. O Airflow tenta de novo com backoff exponencial e, na última tentativa, o `binance_client` usa o retrato de amostra. A Bronze recebe as linhas com `origin = 'sample'`, e a auditoria registra o uso do fallback. Para reproduzir, suba o projeto com `SIMULATE_FAILURE=true`.

### 4.2 Dado atrasado: o dólar de sexta

![Fluxo dólar — ingestão](img/Fluxo-dolar-1-ingestao.png)

![Fluxo dólar — Gold](img/Fluxo-dolar-2-gold.png)

O Banco Central só publica a cotação depois do fechamento. A DAG do dólar sempre busca os últimos 5 dias úteis: o dia que faltava entra na Silver, e os dias já gravados são reescritos sem duplicar nada. A atualização do Asset `silver.usd_brl` dispara a Gold, que recalcula sexta, sábado e domingo em reais.

---

## 5. Observabilidade

A interface do Airflow mostra se as tarefas rodaram, mas não se os dados estão certos: uma ingestão que grava zero linhas termina verde. Por isso, o projeto cobre também a observabilidade **de dados**.

| Pilar | Como é coberto |
| --- | --- |
| Atualidade | Calculada na leitura, pelo painel, com calendário de dias úteis para o dólar. Funciona mesmo com o Airflow parado |
| Volume | `audit.pipeline_runs`: linhas lidas, gravadas e descartadas por execução, e uso do fallback |
| Esquema | Contrato com as fontes em Pandera |
| Distribuição | Portões com os operadores SQL do Airflow: nulos, duplicatas, preços positivos, buracos na sequência de velas |
| Linhagem | Camadas Bronze → Silver → Gold e dependências declaradas por Assets |

Cada público vê o que precisa:

| Público | Pergunta | Onde vê |
| --- | --- | --- |
| Quem opera o pipeline | As tarefas rodaram? Qual regra falhou? | Interface do Airflow |
| Quem cuida dos dados | Os dados estão em dia, completos e corretos? | Página "Saúde dos dados" do painel |
| Investidor | Posso confiar no que estou vendo? | Selo de atualidade no painel |

Ver [ADR 0012](adr/0012-observabilidade-de-dados.md) e, para as regras de atualidade e o calendário de feriados, o [ADR 0028](adr/0028-painel-atualidade-e-calendario.md).

---

## 6. Implantação

![Implantação local](img/Implantacao-Local.png)

| Container Docker | Imagem | O que roda |
| --- | --- | --- |
| `postgres` | `postgres:16` | Banco `airflow` (metadados) e banco `realreturn` (schemas `bronze`, `silver`, `gold`, `audit` e `control`) |
| `airflow-scheduler` | `apache/airflow:3.4.1` + Pandera | Scheduler e as tarefas (LocalExecutor); lê o retrato de amostra |
| `airflow-dag-processor` | `apache/airflow:3.4.1` | DAG Processor |
| `airflow-apiserver` | `apache/airflow:3.4.1` | Interface e APIs do Airflow, na porta 8080 |
| `dashboard` | Python + Streamlit | Painel, na porta 8501 |
| `airflow-init` | `apache/airflow:3.4.1` | Roda uma vez: migra o banco, cria o usuário, o pool `external_apis` e as conexões |

---

## Como abrir e regenerar os diagramas

1. Abra o [Structurizr Playground](https://playground.structurizr.com) e cole o conteúdo de [`c4/workspace.dsl`](c4/workspace.dsl).
2. Para os diagramas deste documento, deixe `!const SHOW_DESCRIPTIONS "true"`, no topo do arquivo.
3. Para slides, mude para `"false"`: as caixas mostram só nome e tecnologia e o texto fica legível em tela cheia.
4. Exporte cada visão como PNG para `docs/img/`, com o nome da visão (por exemplo, `C1-Contexto.png`).

Uma mudança na arquitetura começa no `workspace.dsl`. Se ela altera uma decisão, também ganha um novo ADR.
