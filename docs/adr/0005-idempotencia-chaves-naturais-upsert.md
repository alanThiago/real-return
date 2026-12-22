# 0005 — Idempotência por chaves naturais e upsert

- **Status:** Aceito

## Contexto

Reexecutar o pipeline não pode duplicar dados. Reexecuções acontecem por retry, por backfill,
por reprocessamento manual e pela janela de reconsulta do dólar (ADR 0007).

As duas fontes já entregam identificadores naturais: cada vela da Binance é identificada pelo horário
de abertura, e cada cotação do Banco Central, pela data.

## Decisão

Cada tabela tem uma chave primária formada pelas chaves naturais do dado, e toda gravação é um
upsert (`INSERT ... ON CONFLICT (...) DO UPDATE`):

| Tabela | Chave |
| --- | --- |
| Respostas brutas (Bronze, `bronze.api_responses`) | `(source, window_start)` |
| Velas (Silver, `silver.candles`) | `(symbol, open_time)` |
| Dólar (Silver, `silver.usd_brl`) | `date` |
| BTC em reais e indicadores (Gold) | `(symbol, reference_date)` ou `(symbol, open_time)`, conforme a granularidade |
| Alertas (Gold, `gold.alerts`) | `(alert_type, symbol, reference_time)` |

A chave dos alertas impede que a mesma condição, vista em execuções seguidas, gere alertas repetidos.

## Alternativas consideradas

- **Apagar e regravar a janela da execução (delete + insert).** Também é idempotente, mas abre uma janela
  em que os dados somem para quem está lendo, e exige transação cuidadosa.
- **Chave artificial (id sequencial) com checagem de existência no código.** Desloca para o código uma garantia
  que o banco dá sozinho, e falha com execuções concorrentes.

## Consequências

- Rodar o mesmo intervalo duas vezes produz o mesmo resultado; o teste é comparar contagens antes e depois.
- Um dado corrigido na fonte (como uma vela que fechou) sobrescreve a versão anterior.
- Na Bronze, a chave `(source, window_start)` faz com que reexecutar a mesma janela substitua a resposta guardada, em vez de acumular cópias.
