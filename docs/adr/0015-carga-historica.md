# 0015 — Carga histórica em DAG própria

- **Status:** Aceito

## Contexto

Na primeira subida do projeto, o banco está vazio. Os indicadores precisam de histórico para fazer sentido
(uma média de 20 períodos precisa de 20 velas), e a decomposição do retorno precisa de pelo menos alguns dias.
Quem avalia o projeto roda `docker compose up` uma vez e espera ver o painel com dados.

O catchup nativo do Airflow na DAG de hora em hora resolveria, mas 90 dias de histórico são 90 × 24 = 2.160 execuções.
Com o LocalExecutor e o pool que limita as chamadas às APIs, isso levaria muito tempo e encheria a interface.
A Binance devolve até 1.000 velas por chamada: o mesmo histórico cabe em 3 chamadas. O Banco Central aceita até 10 anos numa consulta.

## Decisão

- Uma DAG `historical_load`, agendada como `@once` e ativa ao nascer: roda sozinha na primeira subida.
- O período é um parâmetro (`days`, padrão 90), ajustável ao disparar a DAG manualmente.
- Ela reutiliza as funções das DAGs de ingestão, só com janela longa: blocos de até 1.000 velas para o bitcoin
  e uma consulta para o dólar. Passa pelo mesmo contrato, portões e auditoria.
- Ao terminar, atualiza os Assets das Silvers, e a Gold recalcula tudo pela regra do ADR 0010.
- As DAGs de ingestão regulares usam `catchup=False`.

## Alternativas consideradas

- **Catchup na DAG de hora em hora.** 2.160 execuções para 90 dias, contra 3 chamadas.
- **Script de carga fora do Airflow.** Fica sem retry, sem auditoria e sem observabilidade, e vira um passo manual
  a mais para quem roda o projeto.
- **Carregar o histórico só do retrato de amostra.** Funcionaria offline, mas o painel mostraria dados antigos
  mesmo com as APIs disponíveis. A amostra fica como fallback (ADR 0011).

## Consequências

- O painel tem dados completos poucos minutos depois da primeira subida, sem nenhum clique.
- Pelo upsert (ADR 0005), rodar a carga de novo, ou ao mesmo tempo que a DAG de hora em hora, é seguro.
- O reprocessamento de um dia específico continua sendo feito na DAG regular, pela interface (ADR 0001).
