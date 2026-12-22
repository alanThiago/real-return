# 0010 — DAGs e agendamento orientado a dados

- **Status:** Aceito

## Contexto

O pipeline tem quatro trabalhos com ritmos e gatilhos diferentes:

- trazer o bitcoin, que tem uma vela nova por hora;
- trazer o dólar, que tem uma cotação por dia útil e pode chegar atrasado (ADR 0007);
- carregar o histórico na primeira subida (ADR 0015);
- recalcular a Gold sempre que qualquer fonte mudar.

Uma execução disparada por dado, e não por horário, não tem janela de tempo: a Gold precisa descobrir sozinha o que recalcular.

## Decisão

Quatro DAGs, todas ativas ao nascer (`DAGS_ARE_PAUSED_AT_CREATION=false`), para que o projeto rode sem nenhum clique:

| DAG | Gatilho | Tarefas | Atualiza |
| --- | --- | --- | --- |
| `btc_ingestion` | de hora em hora | extrair → Bronze → contrato (Pandera) → Silver → verificações SQL | `silver.candles` |
| `usd_brl_ingestion` | dias úteis, no fim do dia, com janela de 5 dias úteis | extrair → Bronze → contrato (Pandera) → Silver → verificações SQL | `silver.usd_brl` |
| `historical_load` | `@once`, na primeira subida | as mesmas funções de ingestão, com janela longa | `silver.candles` e `silver.usd_brl` |
| `gold` | `silver.candles` **ou** `silver.usd_brl` | descobrir o que mudou → BTC em reais → decomposição → indicadores → alertas → verificações SQL | — |

As tabelas Silver são declaradas como Assets do Airflow 3. As ingestões não conhecem a Gold:
a dependência é declarada pelo dado.

**Recomputação da Gold guiada por alterações:**

1. Cada linha da Silver tem a coluna `updated_at`, preenchida pelo upsert.
2. A tabela `control.gold_watermark` guarda a marca d'água da Gold: o momento em que começou a última execução bem-sucedida.
3. Cada execução registra o próprio início, procura o dia de referência mais antigo com `updated_at` posterior
   à marca d'água e recua o período de aquecimento do indicador mais longo.
4. A Gold é recalculada desse ponto até o presente, com upsert.
5. Só depois do sucesso, a marca d'água avança para o início registrado no passo 3. Assim, linhas gravadas
   durante a execução não se perdem.

A mesma regra cobre a vela nova de cada hora, o dólar que chega atrasado e a carga histórica completa.

Cada fonte é agrupada em TaskGroups por camada, para manter o grafo legível na interface.

## Alternativas consideradas

- **Uma DAG única de hora em hora.** Consulta o dólar 24 vezes por dia, e uma queda do Banco Central impediria
  a atualização do bitcoin.
- **Gold no fim da DAG do bitcoin.** O dólar novo entraria em até uma hora, o que é aceitável para o negócio,
  mas uma falha do bitcoin impediria o recálculo quando o dólar chegasse, e a ingestão ficaria acoplada à Gold.
- **TriggerDagRunOperator ou ExternalTaskSensor.** Acoplam as DAGs, e o sensor ocupa um slot enquanto espera.
- **Gold agendada por horário.** Roda sem dado novo e atrasa quando o dado chega fora do horário.
- **Janela fixa de recálculo (por exemplo, os últimos 7 dias).** É mais simples, mas não cobre a carga histórica
  sem um modo especial e recalcula dias que não mudaram.
- **DAGs separadas para Bronze e Silver.** As duas camadas de uma fonte têm o mesmo ritmo e rodam sempre juntas:
  separá-las só acrescenta saltos entre DAGs.
- **Verificações de qualidade numa DAG própria.** Os portões precisam bloquear a camada seguinte, então são tarefas do fluxo.
- **DAG de monitoramento da atualidade.** Descartada no ADR 0012.

## Consequências

- Uma falha numa fonte não bloqueia a outra.
- A interface do Airflow mostra a linhagem entre as DAGs pelos Assets.
- A Gold nunca recalcula menos do que mudou nem precisa de modo especial para a carga histórica.
- Uma DAG agendada por uma lista de Assets espera que **todos** sejam atualizados. Por isso a Gold usa a expressão
  condicional `schedule=(silver_candles | silver_usd_brl)`, que dispara quando qualquer um dos dois muda.
