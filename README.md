# Real Return

Pipeline de dados que mostra ao investidor brasileiro **quanto o bitcoin vale em reais e de onde vem o resultado dele**: da variação do bitcoin ou da variação do dólar. Os dados se atualizam sozinhos, ficam guardados em histórico, geram indicadores técnicos e alertas, e aparecem num painel.

Projeto final da disciplina **Orquestração de Workflows** (PUC Minas). Orquestrado com **Apache Airflow 3.4.1**, todo em Docker. Combina dois temas sugeridos no enunciado: **Pipeline Financeiro** (4.5) e **Arquitetura Medalhão** (4.2).

> **Vídeo de apresentação:** [assistir no Google Drive](https://drive.google.com/file/d/1RqO3ctF9s_bvgqZaJvBGH3im-xWTzayJ/view?usp=sharing). O link abre direto no navegador, sem login; se o Drive pedir para baixar, use o botão de download no canto superior direito.

---

## Sumário

1. [O problema](#1-o-problema)
2. [Como executar](#2-como-executar)
3. [O que ver depois de subir](#3-o-que-ver-depois-de-subir)
4. [Arquitetura](#4-arquitetura)
5. [Ferramentas e por que foram escolhidas](#5-ferramentas-e-por-que-foram-escolhidas)
6. [Principais decisões técnicas](#6-principais-decisões-técnicas)
7. [Requisitos da disciplina](#7-requisitos-da-disciplina)
8. [Demonstrações](#8-demonstrações)
9. [Configuração](#9-configuração)
10. [Testes](#10-testes)
11. [Estrutura do repositório](#11-estrutura-do-repositório)
12. [Documentação](#12-documentação)

---

## 1. O problema

O bitcoin é cotado em dólar no mundo inteiro, mas o investidor brasileiro compra e vende em reais. O resultado dele depende de duas variações ao mesmo tempo:

| Situação no período | Variação |
| --- | --- |
| Bitcoin em dólar | +5,0% |
| Dólar em reais | −4,0% |
| Resultado do investidor, em reais | cerca de +0,8% |

Para entender esse número, hoje o investidor junta à mão a cotação de uma corretora e a cotação oficial do dólar no Banco Central. As duas fontes têm calendários diferentes: o bitcoin é negociado a toda hora, e o dólar oficial só sai em dia útil.

O Real Return faz isso sozinho e responde a quatro perguntas:

1. Quanto o bitcoin vale em reais, hoje e em qualquer dia do passado?
2. Quanto do ganho ou da perda veio do bitcoin e quanto veio do câmbio?
3. O mercado está num momento extremo (RSI, Bandas de Bollinger)?
4. Aconteceu algo que merece atenção (alertas)?

O produto é informativo: **não é recomendação de investimento**. O problema completo está no [Documento de Visão](docs/visao.md).

---

## 2. Como executar

### Pré-requisitos

- **Docker** com **Docker Compose v2** (`docker compose version`).
- Pelo menos **4 GB de memória** disponíveis para o Docker.
- As portas **8080** (Airflow) e **8501** (painel) livres. Elas podem ser trocadas no `.env`.
- Acesso à internet para as APIs públicas. Sem internet, o pipeline usa um retrato de amostra guardado no repositório ([ADR 0011](docs/adr/0011-resiliencia-apis-externas.md)).

Nenhuma conta, cadastro ou chave de API é necessária.

### Subir do zero

```bash
git clone https://github.com/alanThiago/real-return.git
cd real-return
cp .env.example .env
docker compose up -d --build
```

O `.env.example` já traz valores de desenvolvimento que funcionam: não é preciso editar nada. Sem o `.env`, o `docker compose` para logo e avisa qual variável falta ([ADR 0021](docs/adr/0021-configuracao-variaveis-de-ambiente.md)).

Acompanhe a subida:

```bash
docker compose ps
```

Em poucos minutos, o `airflow-init` termina com `Exited (0)` (ele migra o banco, cria as tabelas, o usuário e o pool) e os outros cinco serviços ficam `healthy`:

| Serviço | O que faz |
| --- | --- |
| `postgres` | Banco de metadados do Airflow e banco do projeto (`realreturn`) |
| `airflow-apiserver` | Interface e APIs do Airflow |
| `airflow-scheduler` | Agenda e executa as tarefas (LocalExecutor) |
| `airflow-dag-processor` | Lê os arquivos das DAGs |
| `dashboard` | Painel em Streamlit |

### Acessos

| O quê | Endereço | Login |
| --- | --- | --- |
| Airflow | http://localhost:8080 | `airflow` / `airflow` |
| Painel | http://localhost:8501 | sem login |

### Primeira carga

Nenhum clique é necessário. As DAGs nascem ativas, e a `historical_load` roda sozinha na primeira subida: carrega 90 dias de velas do bitcoin e de cotações do dólar. Ao terminar, ela dispara a `gold`, que calcula tudo o que o painel mostra. Enquanto isso, o painel exibe uma mensagem de que o histórico está sendo carregado.

### Derrubar e recomeçar

```bash
docker compose down        # para os serviços e mantém os dados
docker compose down -v     # para e apaga os dados (o próximo "up" recomeça do zero)
```

### Subir como num servidor

O `docker-compose.override.yml` só existe para desenvolvimento: ele monta as DAGs do repositório para que uma edição apareça na hora. Num servidor, suba só com o arquivo principal, e tudo vem da imagem ([ADR 0022](docs/adr/0022-imagem-autossuficiente.md)):

```bash
docker compose -f docker-compose.yml up -d --build
```

---

## 3. O que ver depois de subir

### No Airflow (http://localhost:8080)

Quatro DAGs, todas com a tag `real-return`:

| DAG | Gatilho | O que faz |
| --- | --- | --- |
| `btc_ingestion` | De hora em hora | Busca a última vela de 1 hora do BTCUSDT na Binance |
| `usd_brl_ingestion` | Dias úteis, às 19h de Brasília | Busca os últimos 5 dias úteis do dólar no Banco Central |
| `historical_load` | Uma vez, na primeira subida | Carrega o histórico (padrão: 90 dias) |
| `gold` | Sempre que a Silver do bitcoin **ou** a do dólar muda | Recalcula o BTC em reais, a decomposição, os indicadores e os alertas |

A `gold` não tem horário: ela é disparada pelos **Assets** das tabelas Silver. A tela de Assets do Airflow mostra essa ligação.

Na tela inicial do Airflow (Dashboard), o item **Triggerer** aparece em vermelho em **Health**. Isso é esperado: o projeto não sobe o Triggerer, porque ele só serve para tarefas adiáveis e sensores, que este pipeline não usa ([ADR 0002](docs/adr/0002-localexecutor-postgres-unico.md)).

Abrindo o grafo de uma DAG de ingestão, todas as fontes mostram a mesma sequência, vinda de uma única fábrica ([ADR 0017](docs/adr/0017-fabrica-de-ingestao.md)):

```
extract → write_bronze → validate_contract → load_silver → portões de qualidade → publish_silver
```

### No painel (http://localhost:8501)

- **Investidor:** BTC em reais e em dólar, cotação usada, retorno do último dia com o efeito do BTC e o do câmbio, preço com Bandas de Bollinger, decomposição diária, RSI e últimos alertas.
- **Saúde dos dados:** atualidade de cada fonte, últimas execuções, volume por dia e os problemas dos últimos 7 dias (novas tentativas, falhas, portões reprovados e uso da amostra).

No topo de todas as páginas, um selo mostra se cada fonte está **em dia** ou **atrasada**, e uma faixa avisa quando algum dado exibido vem do retrato de amostra.

---

## 4. Arquitetura

```mermaid
flowchart LR
    BIN[Binance<br/>velas BTCUSDT] --> ING
    BCB[Banco Central<br/>dólar, série SGS 1] --> ING
    subgraph AF[Apache Airflow 3.4.1]
        ING[Ingestão<br/>fábrica reutilizável] --> BR[(Bronze<br/>resposta bruta)]
        BR --> SV[(Silver<br/>dado limpo)]
        SV -- Assets --> GD[Gold<br/>recomputação por alterações]
    end
    GD --> GO[(Gold<br/>BTC em reais, indicadores, alertas)]
    ING -.-> AU[(Auditoria)]
    GO --> PA[Painel Streamlit]
    AU --> PA
```

O pipeline segue a **arquitetura medalhão**, num único PostgreSQL:

| Camada | Tabelas | Conteúdo |
| --- | --- | --- |
| Bronze | `bronze.api_responses` | Resposta das APIs como chegou, em `jsonb` |
| Silver | `silver.candles`, `silver.usd_brl` | Dados tipados, só velas fechadas, dia de referência em Brasília |
| Gold | `gold.hourly_metrics`, `gold.daily_returns`, `gold.alerts` | BTC em reais e indicadores por vela, retorno decomposto por dia, alertas |
| Auditoria e controle | `audit.pipeline_runs`, `control.gold_watermark` | Cada tentativa de cada tarefa; marca d'água da Gold |

Os pontos principais:

- **Bronze → Silver:** a resposta bruta é validada por um **contrato em Pandera** e carregada na Silver com um upsert em SQL que só grava o que mudou. Em seguida, **portões de qualidade** em SQL conferem o intervalo carregado. Só se todos passarem a Silver é publicada e a Gold disparada.
- **Silver → Gold:** a Gold é **recalculada só a partir do dia mais antigo alterado**, guiada por uma marca d'água que só avança depois do sucesso. A mesma regra cobre a vela nova de cada hora, o dólar que chega atrasado e a carga histórica.
- **BTC em reais:** cada vela usa a última cotação publicada até o seu dia. O domingo usa o dólar de sexta.
- **Decomposição:** feita com retornos logarítmicos, em que o efeito do BTC e o do câmbio fecham exatamente com o total.
- **Valores em dinheiro** são `numeric` no banco e `Decimal` no Python, sem arredondamento de `float`.

A descrição completa, com os diagramas C4 (contexto, containers, componentes, fluxos e implantação), está no [Documento de Arquitetura](docs/arquitetura.md). As tabelas, colunas e chaves estão no [Modelo de dados](docs/modelo-de-dados.md).

---

## 5. Ferramentas e por que foram escolhidas

| Ferramenta | Uso | Por quê | Decisão |
| --- | --- | --- | --- |
| **Apache Airflow 3.4.1** | Orquestração | Agendamento por horário e **por dados** (Assets), retry com backoff, callbacks, pools e uma interface madura para acompanhar execuções. O Airflow 2 saiu de suporte em abril de 2026 | [ADR 0001](docs/adr/0001-orquestrador-airflow.md), [ADR 0010](docs/adr/0010-dags-agendamento-por-dados.md) |
| **LocalExecutor** | Execução das tarefas | O volume cabe numa máquina. Sem Celery, Redis nem workers: menos peças para subir na máquina de quem avalia | [ADR 0002](docs/adr/0002-localexecutor-postgres-unico.md) |
| **PostgreSQL 16** | Bronze, Silver, Gold, auditoria e metadados do Airflow | Um banco só para tudo. A Bronze em `jsonb` dispensa object storage para poucos megabytes | [ADR 0002](docs/adr/0002-localexecutor-postgres-unico.md), [ADR 0016](docs/adr/0016-bronze-sem-object-storage.md) |
| **Binance e Banco Central** | Fontes | APIs públicas, sem chave ou cadastro. O Banco Central é a referência oficial do dólar | [ADR 0004](docs/adr/0004-fontes-binance-bcb.md) |
| **Pandera** | Contrato com as fontes | Valida o lote inteiro em DataFrame, inclusive regras do conjunto, como unicidade | [ADR 0013](docs/adr/0013-contrato-fontes-pandera.md) |
| **Operadores SQL do Airflow** | Portões de qualidade | Verificações declaradas como tarefas, que bloqueiam a camada seguinte | [ADR 0012](docs/adr/0012-observabilidade-de-dados.md), [ADR 0024](docs/adr/0024-carga-silver-e-portoes.md) |
| **Streamlit e Altair** | Painel | Painel em Python, sem frontend separado. O Altair já vem com o Streamlit | [ADR 0014](docs/adr/0014-painel-streamlit.md), [ADR 0028](docs/adr/0028-painel-atualidade-e-calendario.md) |
| **uv (workspace)** | Python e dependências | Um lock único para os três pacotes e a versão do Python gerenciada pelo próprio uv. O lock respeita as versões fixadas pelo Airflow | [ADR 0018](docs/adr/0018-estrutura-repositorio-uv-workspace.md) |
| **pydantic-settings** | Configuração | Toda configuração vem do ambiente, com tipos e validação | [ADR 0021](docs/adr/0021-configuracao-variaveis-de-ambiente.md) |
| **Docker Compose** | Implantação | Tudo sobe com um comando, e a imagem do Airflow leva o código e as DAGs | [ADR 0022](docs/adr/0022-imagem-autossuficiente.md) |

Todas as decisões, com as alternativas descartadas, estão no [índice de ADRs](docs/adr/README.md).

---

## 6. Principais decisões técnicas

Cada decisão tem um ADR com o contexto, as alternativas descartadas e as consequências. As que mais pesam:

**Por que Airflow e não Prefect.** O pipeline é batch, tem estrutura fixa (Bronze → Silver → Gold) e trabalha com janelas de tempo de séries históricas. O Airflow dá a cada execução a sua janela de dados (`data_interval_start` e `data_interval_end`): reexecutar uma janela processa exatamente os mesmos dados, e o reprocessamento de qualquer período é nativo. Os pontos fortes do Prefect (fluxos dinâmicos, `.map()`, Automations por evento) não seriam usados aqui, e a janela de cada execução teria de ser controlada à mão. O encadeamento por evento, que seria o argumento a favor do Prefect, o Airflow 3 resolve com os Assets. ([ADR 0001](docs/adr/0001-orquestrador-airflow.md), [ADR 0010](docs/adr/0010-dags-agendamento-por-dados.md))

**Estratégia de idempotência.** Três regras juntas:
- toda tabela tem chave natural, e toda gravação é upsert por ela;
- o upsert só regrava a linha quando algum valor mudou, então uma reexecução grava zero linhas e não mexe no `updated_at`;
- só entram velas fechadas, porque uma vela em formação mudaria de valor entre duas execuções da mesma janela.

O resultado é verificável: a auditoria registra `rows_written = 0` numa reexecução. ([ADR 0005](docs/adr/0005-idempotencia-chaves-naturais-upsert.md), [ADR 0008](docs/adr/0008-somente-velas-fechadas.md), [ADR 0024](docs/adr/0024-carga-silver-e-portoes.md))

**Gold por alterações, não por horário.** A Gold não recalcula tudo a cada execução nem só o último dia. Ela procura na Silver o dia mais antigo alterado desde a última execução bem-sucedida (marca d'água) e recalcula dali em diante. Assim, uma cotação do dólar que chega atrasada ou é corrigida pelo Banco Central atualiza exatamente os dias afetados. A marca d'água só avança depois que os portões da Gold passam, e relê alguns minutos antes dela para não perder linhas gravadas durante a execução. É, na prática, uma captura de mudanças (CDC) entre a Silver e a Gold. ([ADR 0010](docs/adr/0010-dags-agendamento-por-dados.md), [ADR 0025](docs/adr/0025-recomputacao-da-gold.md), [ADR 0026](docs/adr/0026-margem-da-marca-dagua-e-resposta-invalida.md))

**Resiliência que não esconde defeito.** Retry com backoff só para indisponibilidade da API (conexão, tempo esgotado, 5xx, 429, resposta sem JSON). Se a API continuar fora na última tentativa, entra um retrato real de amostra, marcado como tal até o painel. Um erro nosso, como uma URL errada (404), falha na primeira tentativa, sem retry e sem amostra: o fallback nunca encobre um erro de configuração. ([ADR 0011](docs/adr/0011-resiliencia-apis-externas.md), [ADR 0023](docs/adr/0023-criterio-de-fallback.md))

**Qualidade em duas camadas.** Um contrato em Pandera valida o formato da fonte antes da Silver, e portões em SQL conferem o que foi gravado: na Silver, antes de disparar a Gold; na Gold, antes de avançar a marca d'água. Um portão reprovado para o fluxo, e a regra que falhou aparece na página "Saúde dos dados". ([ADR 0012](docs/adr/0012-observabilidade-de-dados.md), [ADR 0013](docs/adr/0013-contrato-fontes-pandera.md), [ADR 0027](docs/adr/0027-indicadores-alertas-e-portoes-da-gold.md))

**Números exatos e reprodutíveis.** Valores em dinheiro passam de texto direto para `numeric` no Postgres e são `Decimal` no Python, sem arredondamento de `float`. O RSI é calculado sobre uma janela fixa de velas, para que recalcular do zero ou só a partir de um dia dê exatamente o mesmo número. ([ADR 0019](docs/adr/0019-granularidade-gold.md), [ADR 0027](docs/adr/0027-indicadores-alertas-e-portoes-da-gold.md))

**Simples de rodar.** Um único Postgres, sem object storage, sem Celery nem Redis. Toda configuração vem do `.env`, que já traz valores que funcionam, e a imagem leva o código, para subir igual em qualquer máquina. ([ADR 0002](docs/adr/0002-localexecutor-postgres-unico.md), [ADR 0016](docs/adr/0016-bronze-sem-object-storage.md), [ADR 0021](docs/adr/0021-configuracao-variaveis-de-ambiente.md), [ADR 0022](docs/adr/0022-imagem-autossuficiente.md))

---

## 7. Requisitos da disciplina

| Requisito | Como o projeto atende |
| --- | --- |
| **Agendamento ou trigger** | Horário (`btc_ingestion`), calendário de dias úteis (`usd_brl_ingestion`), execução única (`historical_load`) e disparo por dados, via Assets (`gold`) |
| **Resiliência** | Retry com backoff exponencial, pool que limita chamadas às APIs, callbacks de auditoria, fallback para um retrato de amostra quando a API continua fora na última tentativa, e erros nossos (URL errada) que falham na hora, sem esconder o problema |
| **Idempotência** | Upsert por chave natural em todas as camadas, gravando só o que mudou. Reexecutar uma janela grava zero linhas |
| **Modularidade** | Três pacotes (`core`, `pipeline`, `dashboard`), uma fábrica de ingestão reutilizada pelas duas fontes e cálculos da Gold em funções puras, testadas sem banco |
| **Persistência** | PostgreSQL, em camadas Bronze, Silver e Gold |
| **Observabilidade** | Do processo: interface do Airflow. Dos dados: auditoria de cada tentativa, contrato, portões de qualidade, selo de atualidade e a página "Saúde dos dados" |

A [Matriz de requisitos](docs/matriz-de-requisitos.md) liga cada exigência do enunciado ao ponto do projeto que a cumpre e diz como verificar.

---

## 8. Demonstrações

Os comandos abaixo rodam com o projeto no ar.

### Resiliência: a Binance fora do ar

No `.env`, defina:

```bash
SIMULATE_FAILURE=binance_btcusdt
SIMULATE_FAILURE_ATTEMPTS=0
```

Aplique e dispare a ingestão:

```bash
docker compose up -d
docker compose exec airflow-scheduler airflow dags trigger btc_ingestion
```

A tarefa `binance.extract` falha nas três primeiras tentativas, com espera crescente entre elas, e na quarta usa o retrato de amostra. A DAG termina com sucesso, a "Saúde dos dados" mostra as novas tentativas e o uso da amostra, e o painel exibe a faixa de aviso.

Com `SIMULATE_FAILURE_ATTEMPTS=2`, só as duas primeiras tentativas falham, e a terceira busca o dado real: é o retry resolvendo uma falha passageira.

No fim, volte o `.env` para `SIMULATE_FAILURE=` (vazio) e rode `docker compose up -d`.

As regras de quando a amostra é usada estão no [ADR 0023](docs/adr/0023-criterio-de-fallback.md).

### Idempotência: reexecutar não duplica

Conte as linhas da Silver:

```bash
docker compose exec -T postgres psql -U pipeline -d realreturn \
  -c "SELECT 'candles' AS table_name, count(*) AS row_count, max(updated_at) AS max_updated_at FROM silver.candles UNION ALL SELECT 'usd_brl', count(*), max(updated_at) FROM silver.usd_brl ORDER BY table_name;"
```

Na interface do Airflow, abra a execução da `historical_load`, use **Clear** para reexecutá-la inteira e espere terminar. Rode a contagem de novo: o número de linhas e o `max(updated_at)` não mudam, e a auditoria registra `rows_written = 0` nas tarefas `load_silver`.

### Dado atrasado: o Banco Central corrige uma cotação

Altere uma cotação na Silver, como se o Banco Central a tivesse corrigido. Troque a data por uma sexta-feira presente no histórico:

```bash
docker compose exec -T postgres psql -U pipeline -d realreturn -c "
UPDATE silver.usd_brl
SET rate = rate + 0.1000, updated_at = now()
WHERE quote_date = DATE '2026-12-18'
RETURNING quote_date, rate;"

docker compose exec airflow-scheduler airflow dags trigger gold
```

A `gold` recalcula só a partir dessa sexta: sexta, sábado e domingo passam a usar a cotação nova, e os dias anteriores não são tocados. Se a mudança passar de 1% no dia, aparece um alerta de movimento do dólar. Para restaurar, reexecute a ingestão do dólar, e o alerta some:

```bash
docker compose exec airflow-scheduler airflow dags trigger usd_brl_ingestion
```

A janela da ingestão do dólar cobre os últimos 5 dias úteis. Se a data alterada for mais antiga que isso, restaure com uma nova execução da `historical_load`.

---

## 9. Configuração

Toda a configuração vem do `.env` ([ADR 0021](docs/adr/0021-configuracao-variaveis-de-ambiente.md)). O `.env.example` lista e comenta todas as variáveis. As principais:

| Variável | Padrão | Para quê |
| --- | --- | --- |
| `AIRFLOW_API_PORT`, `DASHBOARD_PORT` | `8080`, `8501` | Portas na máquina |
| `HISTORICAL_LOAD_DAYS` | `90` | Dias da carga histórica |
| `BTC_INGESTION_SCHEDULE`, `USD_BRL_INGESTION_SCHEDULE` | a cada hora; dias úteis às 22h UTC | Agendamentos, em cron, em UTC |
| `INGESTION_RETRIES`, `INGESTION_RETRY_DELAY_SECONDS` | `3`, `10` | Novas tentativas da extração e espera inicial |
| `SIMULATE_FAILURE`, `SIMULATE_FAILURE_ATTEMPTS` | vazio, `0` | Falha simulada, para demonstração |
| `DASHBOARD_REFRESH_SECONDS` | `60` | Intervalo de atualização do painel |

Senhas e segredos do `.env.example` são só para desenvolvimento. Em outro ambiente, troque-os no `.env`, que não é versionado.

---

## 10. Testes

Os testes cobrem a lógica pura: calendário de dias úteis e feriados, janelas e paginação, contratos, regras de resiliência, cálculos da Gold (junção com o dólar, decomposição, indicadores, determinismo e alertas), regras de atualidade do painel e a renderização das páginas. Eles não acessam a rede nem o banco e não dependem do `.env`.

Requer o [uv](https://docs.astral.sh/uv/):

```bash
uv sync --all-packages
uv run pytest
```

O comportamento integrado (DAGs, banco e portões) foi verificado com o projeto no ar, pelos critérios de aceite de cada fase.

---

## 11. Estrutura do repositório

```
real-return/
├── packages/
│   ├── core/          # regras compartilhadas: calendário, nomes de fontes e tabelas
│   ├── pipeline/      # tudo o que roda no Airflow
│   │   └── src/pipeline/
│   │       ├── dags/          # só a definição das quatro DAGs
│   │       ├── ingestion/     # fábrica de ingestão, janelas e resiliência
│   │       ├── clients/       # clientes da Binance e do Banco Central
│   │       ├── contracts/     # contratos Pandera
│   │       ├── gold/          # recomputação, BTC em reais, decomposição, indicadores e alertas
│   │       ├── sql/           # DDL e carga da Silver
│   │       └── samples/       # retrato real das APIs para o fallback
│   └── dashboard/     # painel Streamlit
├── docker/            # Dockerfiles e inicialização do Postgres
├── docs/              # visão, arquitetura, modelo de dados, matriz de requisitos e ADRs
├── docker-compose.yml
├── docker-compose.override.yml   # só desenvolvimento
├── .env.example
├── pyproject.toml     # raiz do uv workspace
└── uv.lock
```

---

## 12. Documentação

| Documento | Conteúdo |
| --- | --- |
| [Documento de Visão](docs/visao.md) | O problema de negócio, o público e o que o produto entrega |
| [Documento de Arquitetura](docs/arquitetura.md) | Diagramas C4, fluxos, observabilidade e implantação |
| [Modelo de dados](docs/modelo-de-dados.md) | Tabelas, colunas, chaves e regras |
| [Matriz de requisitos](docs/matriz-de-requisitos.md) | Cada exigência do enunciado, onde é atendida e como verificar |
| [ADRs](docs/adr/README.md) | As decisões de arquitetura, com contexto, alternativas e consequências |
| [Modelo C4 (Structurizr DSL)](docs/c4/workspace.dsl) | Fonte de todos os diagramas |
