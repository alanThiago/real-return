# 0001 — Airflow como orquestrador

- **Status:** Aceito

## Contexto

O pipeline precisa de um orquestrador, e a disciplina estudou dois: Apache Airflow e Prefect.
As características do pipeline definem a escolha:

- é batch e agendado por tempo (BTC de hora em hora, dólar uma vez por dia útil);
- cada execução processa uma janela de tempo de séries históricas;
- precisa de backfill para carregar o histórico e reprocessar dias específicos;
- a estrutura das tarefas é fixa (Bronze → Silver → Gold), sem ramificações criadas em tempo de execução;
- consome APIs externas com limite de requisições.

## Decisão

Usar o **Apache Airflow**.

1. **Execução baseada em intervalos de dados.** Cada execução recebe `data_interval_start` e `data_interval_end`.
   Reexecutar a janela de um dia processa exatamente os mesmos dados, o que torna a idempotência estrutural (ver ADR 0005).
2. **Reprocessamento nativo.** Qualquer janela passada pode ser reexecutada pela interface (Clear) ou por backfill, de forma rastreável.
   A carga histórica inicial, pelo volume, tem DAG própria (ADR 0015).
3. **Requisitos da disciplina como configuração declarativa:** `retries`, `retry_exponential_backoff`,
   `on_failure_callback` e pools para limitar as chamadas às APIs.

## Alternativas consideradas

**Prefect.** Seus pontos fortes são fluxos dinâmicos, código Python sem DSL, `.map()` e Automations orientadas a eventos.
O pipeline não usa nenhum deles: a estrutura é fixa e o gatilho é o tempo. Além disso, a execução no Prefect não carrega
a semântica de intervalo de dados, e o controle de janela (watermark) teria de ser construído e persistido à mão.

O argumento a favor do Prefect para encadear fluxos (as Automations) é atendido no Airflow pelo agendamento orientado a dados (ADR 0010).

## Consequências

- Idempotência e backfill vêm do modelo de execução, não de código próprio.
- O Airflow tem custo operacional maior (mais serviços e memória), mitigado no ADR 0002.
- **Versão:** Airflow 3.4.1, a versão estável mais recente da linha 3.x. A linha 2.x chegou ao fim do suporte em abril de 2026.
  As aulas usaram o 2.x. As diferenças que afetam o projeto são: Assets no lugar de Datasets, imports do Task SDK
  (`airflow.sdk`), o API Server no lugar do webserver, o DAG Processor como serviço próprio e a remoção do SLA.
