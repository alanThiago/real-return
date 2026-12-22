# 0016 — Bronze no Postgres, sem object storage

- **Status:** Aceito

## Contexto

Na arquitetura medalhão de mercado, a camada Bronze costuma ficar num object storage (S3, ou MinIO em ambiente local),
em arquivos imutáveis. A pergunta é se este projeto precisa disso.

As características do dado bruto:

- **volume:** a resposta de uma vela tem algumas centenas de bytes; 90 dias de histórico somam poucos megabytes;
- **formato:** JSON pequeno e plano;
- **consumidor:** um só, o próprio pipeline, lendo com SQL.

## Decisão

- A Bronze fica no Postgres, na tabela `bronze.api_responses`, com o payload numa coluna `jsonb`
  e as colunas `source`, `window_start`, `origin`, `ingested_at` e `run_id`.
- Toda gravação na Bronze passa por uma única função, `write_bronze(source, window, payload)`.
  Nenhuma outra parte do código sabe onde a Bronze é guardada.

## Alternativas consideradas

**Object storage (MinIO) para a Bronze.** Faz sentido com volumes de gigabytes ou mais, arquivos que não são tabela
(imagens, Parquet, modelos) ou vários consumidores com engines diferentes (Spark, Trino, DuckDB). Aqui, acrescentaria
um serviço ao compose, uma tarefa para criar o bucket, credenciais e uma Connection no Airflow. Seria mais um ponto
de falha na subida do projeto, e a Bronze e a Silver ficariam em lugares diferentes, sem ganho para este volume.

## Consequências

- Um serviço a menos na stack.
- O dado bruto pode ser consultado com SQL, inclusive dentro do JSON, o que ajuda a depurar.
- **Caminho de evolução:** se o volume crescer, trocar o destino da Bronze para um object storage muda apenas
  `write_bronze` e a leitura correspondente, sem alterar as DAGs.
