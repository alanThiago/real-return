# 0017 — Fábrica de ingestão reutilizável

- **Status:** Aceito

## Contexto

A mesma sequência de ingestão aparece quatro vezes no projeto: extrair, gravar a Bronze, validar o contrato,
carregar a Silver, rodar os portões e registrar na auditoria. Muda apenas a fonte e a janela de tempo:

| DAG | Fonte | Janela |
| --- | --- | --- |
| `btc_ingestion` | Binance | a última hora |
| `usd_brl_ingestion` | Banco Central | os últimos 5 dias úteis |
| `historical_load` | Binance | o período do parâmetro `days` |
| `historical_load` | Banco Central | o período do parâmetro `days` |

Copiar a sequência em cada DAG espalharia a mesma regra em quatro lugares. Uma correção poderia chegar a uns
e não a outros, e a carga histórica poderia virar um atalho sem contrato nem portões.

## Decisão

Um único TaskGroup, `ingestion_pipeline(source, window)`, no módulo `pipeline.ingestion`, com a TaskFlow API:

- `source` é um `SourceConfig` com tudo o que é específico da fonte: cliente da API, contrato Pandera,
  tabela Silver e Asset produzido;
- `window` é o intervalo a processar, calculado por cada DAG;
- a fábrica conhece só a sequência, nunca as fontes.

Cada arquivo de DAG declara apenas o agendamento, a fonte e a janela, e chama a fábrica.

**Regra:** se aparecer uma condição por fonte dentro da fábrica, esse comportamento pertence ao `SourceConfig`.

## Alternativas consideradas

- **Copiar a sequência em cada DAG.** É o problema que esta decisão resolve.
- **Uma DAG com mapeamento dinâmico (`.expand()`) sobre as fontes.** Juntaria fontes com agendamentos diferentes
  numa só DAG, o que contraria o ADR 0010.
- **Operador customizado (subclasse de `BaseOperator`).** Faz o mesmo com mais código e herança; a TaskFlow API
  resolve com funções.
- **DAGs geradas a partir de YAML.** Útil com dezenas de fontes; com duas, é complexidade sem retorno.

## Consequências

- A carga histórica passa pelo mesmo contrato, pelos mesmos portões e pela mesma auditoria que a ingestão regular.
- Uma mudança na sequência (um portão novo, por exemplo) vale para todas as ingestões de uma vez.
- As DAGs ficam curtas, e na interface do Airflow todas mostram as mesmas tarefas, agrupadas do mesmo jeito.
- Extração e transformação podem ser testadas com pytest, sem subir o Airflow.
- Um erro na fábrica afeta todas as ingestões: mudanças nela pedem mais cuidado e, quando houver, testes.
