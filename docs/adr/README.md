# Registros de Decisão de Arquitetura (ADRs)

Cada arquivo registra uma decisão: o contexto, as opções avaliadas, a escolha e as consequências.
Um ADR aceito não é editado; se a decisão mudar, um novo ADR o substitui.

| Nº | Decisão | Status |
| --- | --- | --- |
| [0001](0001-orchestrator-airflow.md) | Airflow como orquestrador | Aceito |
| [0002](0002-localexecutor-single-postgres.md) | LocalExecutor e Postgres único | Aceito |
| [0003](0003-medallion-architecture.md) | Arquitetura medalhão | Aceito |
| [0004](0004-sources-binance-bcb.md) | Binance e Banco Central como fontes | Aceito |
| [0005](0005-idempotency-natural-keys-upsert.md) | Idempotência por chaves naturais e upsert | Aceito |
| [0006](0006-timezone-reference-date.md) | Fuso horário e dia de referência | Proposto |
| [0007](0007-usd-missing-days-late-data.md) | Dólar em dias sem cotação e dado atrasado | Aceito |
| [0008](0008-closed-candles-only.md) | Somente velas fechadas | Aceito |
| [0009](0009-log-returns.md) | Retornos logarítmicos na decomposição | Proposto |
| [0010](0010-dags-data-aware-scheduling.md) | DAGs e agendamento orientado a dados | Aceito |
| [0011](0011-external-api-resilience.md) | Resiliência às APIs externas | Aceito |
| [0012](0012-data-observability.md) | Observabilidade de dados | Aceito |
| [0013](0013-source-contracts-pandera.md) | Contrato com as fontes com Pandera | Aceito |
| [0014](0014-streamlit-dashboard.md) | Painel em Streamlit | Aceito |
| [0015](0015-historical-load.md) | Carga histórica em DAG própria | Aceito |
| [0016](0016-bronze-without-object-storage.md) | Bronze no Postgres, sem object storage | Aceito |
| [0017](0017-ingestion-factory.md) | Fábrica de ingestão reutilizável | Aceito |
| [0018](0018-repository-structure-uv-workspace.md) | Estrutura do repositório com uv workspace | Aceito |
| [0019](0019-gold-model-granularity.md) | Granularidade da Gold e regras do modelo de dados | Aceito |

Convenção: todo nome em código e todo nome de arquivo são em inglês.
O conteúdo da documentação é em português.
