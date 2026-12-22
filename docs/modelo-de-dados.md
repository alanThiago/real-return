# Modelo de dados — Real Return

Este documento descreve as tabelas do banco `realreturn`: o que cada uma guarda, suas colunas, chaves e regras. A visão geral da arquitetura está em [Documento de Arquitetura](arquitetura.md), e o porquê de cada regra está nos [ADRs](adr/README.md).

## Visão geral

O PostgreSQL tem dois bancos:

- `airflow`: metadados do Airflow. É gerenciado pelo próprio Airflow e não é descrito aqui.
- `realreturn`: os dados do projeto, em cinco schemas.

| Schema | Tabelas | Papel |
| --- | --- | --- |
| `bronze` | `api_responses` | Resposta das APIs como chegou |
| `silver` | `candles`, `usd_brl` | Dados tipados, limpos e sem duplicatas |
| `gold` | `hourly_metrics`, `daily_returns`, `alerts` | Dados de negócio prontos para o painel |
| `audit` | `pipeline_runs` | Registro de cada tentativa de cada tarefa |
| `control` | `gold_watermark` | Marca d'água do recálculo da Gold |

```mermaid
flowchart LR
    API[(APIs)] --> B[bronze.api_responses]
    B --> SC[silver.candles]
    B --> SU[silver.usd_brl]
    SC --> GH[gold.hourly_metrics]
    SU --> GH
    GH --> GD[gold.daily_returns]
    GH --> GA[gold.alerts]
    GD --> GA
    W[control.gold_watermark] -. controla .-> GH
```

## Convenções

- **Nomes em inglês**, em `snake_case`.
- **Horários em UTC**, sempre em `timestamptz`. O dia de referência (`reference_date`) é a data em `America/Sao_Paulo` e é calculado uma única vez, na Silver (ADR 0006).
- **Preços e cotações em `numeric`**, com a precisão da fonte, para não perder casas decimais. **Indicadores em `double precision`**, porque são resultados de cálculo, não valores de origem.
- **Toda tabela tem chave primária natural**, e toda gravação é upsert por ela (ADR 0005).
- **`updated_at`** é preenchido pelo upsert em toda linha gravada ou regravada. É ele que guia o recálculo da Gold (ADR 0010).
- **`origin`** (`'api'` ou `'sample'`) acompanha o dado da Bronze até a Gold, para o painel avisar quando há dado de amostra (ADR 0011).
- **Não há chave estrangeira entre camadas.** A ligação entre elas é feita pelas chaves naturais. Uma chave estrangeira impediria reprocessar uma camada sem apagar as seguintes.
- O DDL fica em `packages/pipeline/src/pipeline/sql/` e é aplicado pelo `airflow-init` (ADR 0018).

---

## Bronze

### `bronze.api_responses`

Uma linha por resposta de API, por fonte e janela. Reexecutar a mesma janela substitui a resposta guardada.

| Coluna | Tipo | Nulo | Descrição |
| --- | --- | --- | --- |
| `source` | `text` | não | Fonte: `binance_btcusdt` ou `bcb_usd_brl` |
| `window_start` | `timestamptz` | não | Início da janela pedida |
| `window_end` | `timestamptz` | não | Fim da janela pedida |
| `payload` | `jsonb` | não | Resposta da API, sem alteração |
| `origin` | `text` | não | `api` ou `sample` |
| `run_id` | `text` | não | Execução do Airflow que gravou |
| `ingested_at` | `timestamptz` | não | Momento da gravação |

- **Chave primária:** `(source, window_start)`
- **Regras:** `origin IN ('api', 'sample')`; `window_end > window_start`

---

## Silver

### `silver.candles`

Uma linha por vela de 1 hora **fechada** do BTCUSDT (ADR 0008).

| Coluna | Tipo | Nulo | Descrição |
| --- | --- | --- | --- |
| `symbol` | `text` | não | `BTCUSDT` |
| `open_time` | `timestamptz` | não | Abertura da vela |
| `close_time` | `timestamptz` | não | Fechamento da vela |
| `open` | `numeric(20,8)` | não | Preço de abertura, em USDT |
| `high` | `numeric(20,8)` | não | Máxima |
| `low` | `numeric(20,8)` | não | Mínima |
| `close` | `numeric(20,8)` | não | Preço de fechamento |
| `volume` | `numeric(28,8)` | não | Volume em BTC |
| `quote_volume` | `numeric(28,8)` | não | Volume em USDT |
| `trade_count` | `integer` | não | Número de negócios |
| `reference_date` | `date` | não | Data da abertura em `America/Sao_Paulo` |
| `origin` | `text` | não | `api` ou `sample` |
| `updated_at` | `timestamptz` | não | Última gravação |

- **Chave primária:** `(symbol, open_time)`
- **Índices:** `reference_date`; `updated_at`
- **Regras:** preços `> 0`; `high >= low`; `volume >= 0`; `close_time > open_time`

### `silver.usd_brl`

Uma linha por dia útil com cotação publicada pelo Banco Central (série SGS 1, dólar comercial, venda).

| Coluna | Tipo | Nulo | Descrição |
| --- | --- | --- | --- |
| `quote_date` | `date` | não | Data da cotação |
| `rate` | `numeric(10,4)` | não | Reais por dólar |
| `origin` | `text` | não | `api` ou `sample` |
| `updated_at` | `timestamptz` | não | Última gravação |

- **Chave primária:** `quote_date`
- **Índices:** `updated_at`
- **Regras:** `rate > 0`

---

## Gold

Todas as tabelas da Gold são recalculadas pelo `gold_builder`, a partir do dia mais antigo alterado na Silver, recuando o período de aquecimento dos indicadores (ADR 0010).

### `gold.hourly_metrics`

Uma linha por vela fechada, com o preço em reais e os indicadores técnicos.

| Coluna | Tipo | Nulo | Descrição |
| --- | --- | --- | --- |
| `symbol` | `text` | não | `BTCUSDT` |
| `open_time` | `timestamptz` | não | Abertura da vela |
| `reference_date` | `date` | não | Dia de referência |
| `close_usd` | `numeric(20,8)` | não | Fechamento em dólar (USDT) |
| `usd_brl_rate` | `numeric(10,4)` | não | Cotação usada na conversão |
| `usd_brl_quote_date` | `date` | não | Data da cotação usada: a última `<= reference_date` (ADR 0007) |
| `close_brl` | `numeric(24,8)` | não | Fechamento em reais |
| `sma_20` | `double precision` | sim | Média móvel simples de 20 horas |
| `sma_50` | `double precision` | sim | Média móvel simples de 50 horas |
| `rsi_14` | `double precision` | sim | RSI de 14 períodos |
| `bb_upper` | `double precision` | sim | Banda de Bollinger superior (20 períodos, 2 desvios) |
| `bb_lower` | `double precision` | sim | Banda de Bollinger inferior |
| `origin` | `text` | não | `sample` se algum dado de entrada for de amostra; senão `api` |
| `updated_at` | `timestamptz` | não | Última gravação |

- **Chave primária:** `(symbol, open_time)`
- **Índices:** `reference_date`
- Os indicadores ficam nulos até haver velas suficientes para calculá-los. A banda central de Bollinger é a `sma_20` e não é repetida.
- **Aquecimento:** o recálculo recua 100 velas antes do primeiro dia alterado. É o dobro da janela mais longa (`sma_50`), o que também dá margem para o RSI estabilizar.

### `gold.daily_returns`

Uma linha por dia de referência, com o retorno do investidor em reais e a decomposição entre BTC e câmbio (ADR 0009).

| Coluna | Tipo | Nulo | Descrição |
| --- | --- | --- | --- |
| `symbol` | `text` | não | `BTCUSDT` |
| `reference_date` | `date` | não | Dia de referência |
| `close_usd` | `numeric(20,8)` | não | Fechamento da última vela do dia, em dólar |
| `usd_brl_rate` | `numeric(10,4)` | não | Cotação usada |
| `usd_brl_quote_date` | `date` | não | Data da cotação usada |
| `close_brl` | `numeric(24,8)` | não | Fechamento em reais |
| `log_return_btc` | `double precision` | sim | `ln(close_usd / close_usd do dia anterior)` |
| `log_return_fx` | `double precision` | sim | `ln(usd_brl_rate / usd_brl_rate do dia anterior)` |
| `log_return_brl` | `double precision` | sim | Soma dos dois: o retorno total em reais |
| `is_complete` | `boolean` | não | `false` enquanto o dia ainda não terminou |
| `origin` | `text` | não | `api` ou `sample` |
| `updated_at` | `timestamptz` | não | Última gravação |

- **Chave primária:** `(symbol, reference_date)`
- Os retornos do primeiro dia do histórico são nulos.
- O painel mostra o retorno total como porcentagem simples: `exp(log_return_brl) - 1`.

### `gold.alerts`

Uma linha por alerta disparado.

| Coluna | Tipo | Nulo | Descrição |
| --- | --- | --- | --- |
| `alert_type` | `text` | não | Tipo do alerta (tabela abaixo) |
| `symbol` | `text` | não | `BTCUSDT` ou `USDBRL` |
| `reference_time` | `timestamptz` | não | Vela (ou dia da cotação) em que a condição começou |
| `observed_value` | `double precision` | não | Valor que disparou o alerta |
| `threshold` | `double precision` | não | Limite usado |
| `message` | `text` | não | Texto exibido no painel, em português |
| `updated_at` | `timestamptz` | não | Última gravação |

- **Chave primária:** `(alert_type, symbol, reference_time)`

| `alert_type` | Condição |
| --- | --- |
| `rsi_overbought` | `rsi_14` passa de 70 |
| `rsi_oversold` | `rsi_14` cai abaixo de 30 |
| `bb_upper_break` | `close_usd` fecha acima de `bb_upper` |
| `bb_lower_break` | `close_usd` fecha abaixo de `bb_lower` |
| `usd_brl_daily_move` | `|log_return_fx|` passa de 1% no dia |

**O alerta é disparado na entrada da condição, não a cada vela em que ela continua.** Se o RSI fica acima de 70 por cinco horas seguidas, há um alerta só, com `reference_time` na vela em que ele cruzou 70. Junto com a chave primária, isso garante que reexecuções e condições prolongadas não gerem alertas repetidos.

---

## Auditoria e controle

### `audit.pipeline_runs`

Uma linha por **tentativa** de cada tarefa monitorada. Retries aparecem como linhas separadas, o que permite ver no painel quando uma fonte falhou e se recuperou.

| Coluna | Tipo | Nulo | Descrição |
| --- | --- | --- | --- |
| `dag_id` | `text` | não | DAG |
| `run_id` | `text` | não | Execução |
| `task_id` | `text` | não | Tarefa |
| `try_number` | `smallint` | não | Tentativa |
| `source` | `text` | sim | Fonte, nas tarefas de ingestão |
| `window_start` | `timestamptz` | sim | Início da janela processada |
| `window_end` | `timestamptz` | sim | Fim da janela processada |
| `status` | `text` | não | `success`, `retry` ou `failed` |
| `origin` | `text` | sim | `api` ou `sample`, nas tarefas de ingestão |
| `rows_read` | `integer` | sim | Linhas lidas |
| `rows_written` | `integer` | sim | Linhas gravadas |
| `rows_rejected` | `integer` | sim | Linhas descartadas (vela aberta, duplicata, contrato) |
| `error_message` | `text` | sim | Erro, quando houver |
| `started_at` | `timestamptz` | não | Início da tentativa |
| `finished_at` | `timestamptz` | não | Fim da tentativa |

- **Chave primária:** `(dag_id, run_id, task_id, try_number)`
- **Índices:** `finished_at`; `(source, finished_at)`
- **Regras:** `status IN ('success', 'retry', 'failed')`
- O resultado dos portões de qualidade aparece aqui: cada portão é uma tarefa, e uma reprovação fica registrada com `status = 'failed'` e a regra que falhou em `error_message`.

### `control.gold_watermark`

Uma linha só, com a marca d'água do recálculo da Gold.

| Coluna | Tipo | Nulo | Descrição |
| --- | --- | --- | --- |
| `pipeline` | `text` | não | `gold` |
| `watermark` | `timestamptz` | não | Início da última execução bem-sucedida da Gold |
| `updated_at` | `timestamptz` | não | Última gravação |

- **Chave primária:** `pipeline`
- Começa vazia: sem marca d'água, a Gold recalcula todo o histórico.

---

## Acesso

| Papel | Uso | Permissões |
| --- | --- | --- |
| `pipeline` | Conexão do Airflow | Leitura e escrita em todos os schemas de `realreturn` |
| `dashboard_reader` | Conexão do painel | Somente leitura em `gold` e `audit` |

O painel não enxerga `bronze`, `silver` nem `control` (ADR 0014). A atualidade dos dados é calculada a partir da Gold: a última `open_time` de `gold.hourly_metrics` para o BTC e a última `usd_brl_quote_date` para o dólar.
