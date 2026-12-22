# Matriz de requisitos — Real Return

Esta matriz liga cada exigência do enunciado do projeto final ao ponto do projeto que a cumpre e a uma forma de comprovar isso. A primeira coluna segue o enunciado: regras de uso das ferramentas, requisitos mínimos do pipeline, tema escolhido, itens de entrega e dicas para um projeto de destaque.

Como ler as colunas:

- **Como o projeto atende:** a solução, em uma frase.
- **Onde está:** o documento que explica a decisão e o lugar do repositório onde ela está implementada.
- **Como verificar:** o que fazer, depois de subir o projeto, para ver o requisito funcionando.

Todas as verificações partem do projeto rodando com `cp .env.example .env` e `docker compose up -d`. A interface do Airflow fica em `http://localhost:8080`, e o painel, em `http://localhost:8501`.

---

## 1. Regras de uso das ferramentas

| Requisito | Como o projeto atende | Onde está | Como verificar |
| --- | --- | --- | --- |
| Usar pelo menos um orquestrador da disciplina (Airflow ou Prefect) | Apache Airflow 3.4.1 orquestra todo o pipeline, com quatro DAGs | [ADR 0001](adr/0001-orquestrador-airflow.md); `packages/pipeline/dags/` | Abrir a interface do Airflow e ver as DAGs `btc_ingestion`, `usd_brl_ingestion`, `historical_load` e `gold` |
| MLflow só com orquestrador | Não se aplica: o projeto não usa MLflow | — | — |
| Pipeline dockerizado, funcionando com comandos Docker | A stack inteira sobe com `cp .env.example .env` e `docker compose up`, sem cadastro, chave de API ou valor a preencher: as fontes são públicas, o `.env.example` traz valores que funcionam, e o `airflow-init` cria banco, tabelas, usuário, pool e conexões | [ADR 0002](adr/0002-localexecutor-postgres-unico.md), [ADR 0018](adr/0018-estrutura-repositorio-uv-workspace.md), [ADR 0021](adr/0021-configuracao-variaveis-de-ambiente.md), [Arquitetura, seção 6](arquitetura.md#6-implantação); `docker-compose.yml`, `docker/` | Em um clone limpo, rodar `cp .env.example .env`, `docker compose up -d` e `docker compose ps`: todos os serviços ficam `healthy` |

## 2. Requisitos mínimos do pipeline

| Requisito | Como o projeto atende | Onde está | Como verificar |
| --- | --- | --- | --- |
| **Agendamento ou trigger** | Três formas de disparo: horário (`btc_ingestion`, a cada hora), calendário de dias úteis (`usd_brl_ingestion`) e evento de dado (`gold`, disparada pela atualização das tabelas da Silver via Assets). A `historical_load` roda uma vez na subida | [ADR 0010](adr/0010-dags-agendamento-por-dados.md), [ADR 0015](adr/0015-carga-historica.md); `packages/pipeline/dags/` | Na interface do Airflow, ver o agendamento de cada DAG e, na tela de Assets, a `gold` disparada depois de cada ingestão |
| **Resiliência** | Retry com backoff exponencial nas chamadas às APIs; pool `external_apis` limitando chamadas simultâneas; `on_retry_callback` e `on_failure_callback` gravando na auditoria; fallback para dado de amostra na última tentativa; portões de qualidade que impedem dado ruim de seguir adiante | [ADR 0011](adr/0011-resiliencia-apis-externas.md), [ADR 0013](adr/0013-contrato-fontes-pandera.md), [Arquitetura, seção 4.1](arquitetura.md#41-resiliência-falha-da-binance-e-fallback) | Ativar a falha simulada (`SIMULATE_FAILURE`, como descrito no README) e ver, no Airflow, as tentativas com espera crescente; no painel, o aviso de dado de amostra e a falha recuperada na página "Saúde dos dados" |
| **Idempotência** | Toda gravação é upsert por chave natural, em todas as camadas; a Bronze guarda uma resposta por fonte e janela; só velas fechadas entram; alertas são únicos por tipo, ativo e momento de início | [ADR 0005](adr/0005-idempotencia-chaves-naturais-upsert.md), [ADR 0008](adr/0008-somente-velas-fechadas.md), [ADR 0019](adr/0019-granularidade-gold.md), [Modelo de dados](modelo-de-dados.md) | Limpar (Clear) uma execução já concluída de qualquer DAG, deixar rodar de novo e comparar a contagem de linhas das tabelas antes e depois: fica igual |
| **Modularidade** | Código em três pacotes (`core`, `pipeline`, `dashboard`); uma fábrica de ingestão reutilizada pelas duas fontes; tarefas pequenas, cada uma com uma responsabilidade: extrair, gravar a Bronze, validar o contrato, carregar a Silver, checar a qualidade, calcular a Gold | [ADR 0017](adr/0017-fabrica-de-ingestao.md), [ADR 0018](adr/0018-estrutura-repositorio-uv-workspace.md), [Arquitetura, seção 3](arquitetura.md#3-componentes-do-airflow-scheduler); `packages/` | Abrir o grafo de uma DAG de ingestão no Airflow: as duas fontes têm a mesma sequência de tarefas, vinda da mesma fábrica |
| **Persistência** | PostgreSQL com cinco schemas: `bronze` (resposta bruta), `silver` (dado limpo), `gold` (dado de negócio), `audit` e `control` | [ADR 0003](adr/0003-arquitetura-medalhao.md), [ADR 0016](adr/0016-bronze-sem-object-storage.md), [Modelo de dados](modelo-de-dados.md) | Consultar as tabelas no banco `realreturn` ou ver os dados no painel |
| **Observabilidade** | Do processo: interface do Airflow. Dos dados: auditoria de cada tentativa, contrato com as fontes, portões de qualidade, selo de atualidade e página "Saúde dos dados" no painel | [ADR 0012](adr/0012-observabilidade-de-dados.md), [Arquitetura, seção 5](arquitetura.md#5-observabilidade) | No Airflow, acompanhar execuções e logs; no painel, ver o selo de atualidade e a página "Saúde dos dados" |

## 3. Tema escolhido

O projeto combina dois temas sugeridos: **4.5 Pipeline Financeiro** e **4.2 Arquitetura Medalhão**.

| Elemento do tema | Como o projeto atende | Onde está | Como verificar |
| --- | --- | --- | --- |
| Consumir cotações de uma API pública | Velas de 1 hora do BTCUSDT na Binance e dólar comercial na série 1 do SGS do Banco Central, ambas sem chave | [ADR 0004](adr/0004-fontes-binance-bcb.md) | Ver as respostas guardadas em `bronze.api_responses` |
| Calcular indicadores técnicos | Médias móveis de 20 e 50 horas, RSI de 14 períodos e Bandas de Bollinger, por vela | [Modelo de dados](modelo-de-dados.md#goldhourly_metrics) | Gráficos do painel |
| Persistir o histórico | Carga histórica inicial (90 dias por padrão) e acúmulo contínuo pelas ingestões | [ADR 0015](adr/0015-carga-historica.md) | Gráficos do painel cobrindo o período inteiro |
| Disparar alertas | Alertas de RSI, rompimento das Bandas de Bollinger e variação forte do dólar, um por entrada na condição | [ADR 0019](adr/0019-granularidade-gold.md), [Modelo de dados](modelo-de-dados.md#goldalerts) | Lista de alertas no painel |
| Bronze: dado bruto | Resposta da API guardada sem alteração, em `jsonb` | [ADR 0003](adr/0003-arquitetura-medalhao.md), [ADR 0016](adr/0016-bronze-sem-object-storage.md) | Tabela `bronze.api_responses` |
| Silver: limpeza, tipagem e deduplicação | Contrato com a fonte em Pandera, tipagem, descarte de vela aberta e upsert por chave natural | [ADR 0013](adr/0013-contrato-fontes-pandera.md), [Arquitetura, seção 3.3](arquitetura.md#33-carga-da-bronze-até-a-silver) | Tabelas `silver.candles` e `silver.usd_brl` |
| Gold: métricas prontas para consumo | BTC em reais, indicadores, retorno decomposto entre BTC e câmbio e alertas | [ADR 0009](adr/0009-retornos-logaritmicos.md), [ADR 0019](adr/0019-granularidade-gold.md) | Painel |
| Orquestrador gerencia as dependências entre camadas | A Gold só roda quando a Silver muda, por Assets; o recálculo parte do dia mais antigo alterado | [ADR 0010](adr/0010-dags-agendamento-por-dados.md), [Arquitetura, seção 3.4](arquitetura.md#34-gold) | Tela de Assets do Airflow |

## 4. Entrega

### 4.1 Repositório

| Requisito | Como o projeto atende | Onde está |
| --- | --- | --- |
| Repositório público | GitHub, público | `https://github.com/alanThiago/real-return` |
| Todo o código necessário para executar | Código, Dockerfiles, compose, DDL e dado de amostra estão no repositório; nada é baixado à mão | Raiz do repositório |

### 4.2 Documentação

| Conteúdo mínimo | Onde está |
| --- | --- |
| Descrição do problema que o pipeline resolve | [Documento de Visão](visao.md) e resumo no README |
| Arquitetura da solução | [Documento de Arquitetura](arquitetura.md), com diagramas C4, e [Modelo de dados](modelo-de-dados.md) |
| Ferramentas utilizadas e justificativa | Tabela de ferramentas no README, com link para o ADR de cada escolha |
| Instruções de execução, do zero | README, seção de execução |
| Decisões técnicas relevantes | [ADRs](adr/README.md), um por decisão, com alternativas consideradas e consequências |
| Documentação incluída no repositório | Pasta `docs/` e `README.md` na raiz |

### 4.3 Pitch em vídeo

| Requisito | Como o projeto atende |
| --- | --- |
| Duração de 5 a 10 minutos | Roteiro dimensionado para cerca de 8 minutos |
| O problema que o pipeline resolve | Abertura com a pergunta do investidor, a partir do Documento de Visão |
| A arquitetura escolhida | Diagramas C4 de contexto, containers e fluxo de dados |
| Demonstração do pipeline rodando | Gravação de tela: `docker compose up`, DAGs no Airflow, falha simulada com recuperação, reexecução sem duplicar dados, painel |
| Principais decisões técnicas | Airflow, Assets, idempotência por upsert, resiliência com fallback e observabilidade de dados |
| Link e instruções de acesso na documentação | README, seção do vídeo |

## 5. Dicas para um projeto de destaque

| Dica do enunciado | Como o projeto responde |
| --- | --- |
| Idempotência real | Upsert por chave natural em todas as camadas, demonstrado com reexecução no vídeo |
| Resiliência testada | Falha simulada por variável de ambiente, com retry, fallback e registro na auditoria visíveis no painel |
| Documentação clara | README como porta de entrada, Documento de Arquitetura com C4 e um ADR por decisão |
| Rodar com `docker compose up` e entender a arquitetura em 5 minutos | Subida com uma cópia do `.env.example` e um `docker compose up`, sem nada a preencher; o README resume problema, arquitetura e execução |
| Mostrar o pipeline rodando no pitch | A demonstração ocupa a maior parte do vídeo |
| Documentar as decisões, não só as ferramentas | Cada ADR registra o contexto, a decisão, as alternativas descartadas e as consequências |
