# 0022 — Imagem autossuficiente, sem código montado do host

- **Status:** Aceito. Substitui, no ADR 0018, a regra de que a pasta de DAGs é montada como pasta de DAGs do Airflow.

## Contexto

Na primeira versão do ambiente, dois diretórios do host eram montados nos containers do Airflow:

- a pasta `packages/pipeline/src/pipeline/dags/`, como pasta de DAGs;
- a pasta `./logs`, para os logs das tarefas.

Em desenvolvimento, a montagem das DAGs é cômoda: uma DAG editada é lida na hora, sem rebuild. Fora da máquina de quem desenvolve, ela traz três problemas:

- **A imagem deixa de ser a fonte da verdade.** O que roda é o arquivo que estiver no disco do servidor, que pode ser uma versão que nunca passou pelo build.
- **O servidor precisa do repositório clonado**, e não só da imagem.
- **A DAG e o pacote podem divergir.** A DAG viria do disco, e o pacote `pipeline` que ela importa viria da imagem.

A montagem de `./logs` tem outro problema: a pasta nasce com o dono do host. No Linux, o usuário do Airflow dentro do container não consegue gravar nela, e as tarefas falham.

## Decisão

1. **A imagem do Airflow é autossuficiente.** O Dockerfile coloca as DAGs do pacote `pipeline` em `/opt/airflow/dags`. O `docker-compose.yml` não monta nenhum código do host.
2. **A montagem das DAGs para desenvolvimento fica no `docker-compose.override.yml`.** O Docker Compose aplica esse arquivo sozinho quando ele está presente, então quem desenvolve continua vendo as DAGs editadas na hora. Num servidor, a subida usa só o arquivo principal (`docker compose -f docker-compose.yml up -d`), e a imagem leva tudo.
3. **Os logs ficam num volume nomeado do Docker**, compartilhado pelos serviços do Airflow. O volume nasce com o dono certo em qualquer sistema operacional.
4. **Continuam como montagem** só os arquivos de configuração lidos uma vez e somente leitura, como os scripts de `docker/postgres/init/`.

## Alternativas consideradas

- **Manter a montagem das DAGs no arquivo principal.** É mais simples, mas tem os problemas descritos no contexto.
- **Só a imagem, sem override.** Garante que ambiente nenhum roda código de fora da imagem, mas obriga a rebuild a cada edição de DAG durante o desenvolvimento.
- **Manter `./logs` e acertar as permissões no `airflow-init`, rodando como root,** como faz o compose oficial do Airflow. Resolve o problema no Linux, mas mantém os logs presos a uma pasta do host e põe um passo com root na subida.
- **Logs remotos (remote logging para S3, GCS ou Elasticsearch).** É o certo em produção com mais de uma máquina, mas exige um serviço externo, e a stack deste projeto é local (ADR 0002).

## Consequências

- Mudar uma DAG fora do desenvolvimento exige rebuild da imagem, como qualquer outro código do pacote.
- O ambiente local continua com atualização imediata das DAGs, por causa do override.
- Em produção, os logs devem ir para um destino remoto, com o remote logging do Airflow. Neste projeto, ficam no volume nomeado.
