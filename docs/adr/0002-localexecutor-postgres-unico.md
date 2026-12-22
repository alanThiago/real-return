# 0002 — LocalExecutor e Postgres único

- **Status:** Aceito

## Contexto

O projeto precisa subir inteiro com `docker compose up`, inclusive na máquina de quem for avaliá-lo.
O Airflow é a peça mais pesada da stack, e cada serviço a mais aumenta o consumo de memória e o risco de falha na subida.

O volume de trabalho é pequeno: quatro DAGs, poucas tarefas por execução e baixa concorrência.

## Decisão

- Usar o **LocalExecutor**: o scheduler executa as tarefas como subprocessos na própria máquina.
- Usar **um único Postgres**, com dois bancos: um para os metadados do Airflow e outro para os dados do projeto.
- Subir só os componentes obrigatórios do Airflow 3: scheduler, DAG processor e API server. **Sem Triggerer**:
  ele serve a tarefas adiáveis (deferrable), e nenhuma tarefa do projeto espera um evento externo.
  As ingestões rodam por horário, a Gold é disparada por Assets pelo scheduler, e o atraso do dólar é
  resolvido com a janela de reconsulta (ADR 0007), não com uma tarefa que espera.

## Alternativas consideradas

- **CeleryExecutor.** Distribui tarefas entre workers por meio de uma fila (Redis ou RabbitMQ) e escala horizontalmente.
  Exige fila e workers sempre ligados: custo fixo e mais pontos de falha, sem ganho para a carga deste pipeline.
- **KubernetesExecutor.** Cria um pod por tarefa e isola dependências. Exige um cluster Kubernetes, fora do escopo.
- **Um Postgres para metadados e outro para dados.** Isola melhor as cargas, mas dobra o serviço mais pesado depois do Airflow.
- **Manter o Triggerer, como no docker-compose oficial.** É leve, mas ficaria ocioso o tempo todo.

## Consequências

- A stack fica com menos serviços: Postgres, scheduler, DAG processor, API server, o painel e o `airflow-init`, que roda uma vez.
- Se uma tarefa adiável for adicionada no futuro (um sensor com `deferrable=True`, por exemplo), ela ficará parada
  sem erro até o Triggerer ser incluído. Quem adicionar uma tarefa assim precisa revisar este ADR.
- O pipeline não escala horizontalmente. Para esta carga, isso não é uma limitação.
- O código das DAGs não depende do executor: migrar para o CeleryExecutor é uma mudança de configuração, não de código.
