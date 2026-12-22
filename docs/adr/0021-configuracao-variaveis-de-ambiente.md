# 0021 — Configuração por variáveis de ambiente com pydantic-settings

- **Status:** Aceito

## Contexto

O projeto tem valores que mudam de um ambiente para outro: usuários e senhas do banco, segredos do Airflow, portas, agendamentos, o tamanho da carga histórica. Se esses valores ficam escritos no código ou no `docker-compose.yml`:

- para levar o projeto a outro ambiente, é preciso caçar e editar valores em vários arquivos;
- o mesmo valor (o nome do banco, por exemplo) aparece em mais de um lugar e pode divergir;
- uma senha de produção acaba em um arquivo versionado.

Ao mesmo tempo, quem avalia o projeto precisa subi-lo sem preencher nada.

## Decisão

**1. Toda configuração vem de variáveis de ambiente.** Nenhum valor que possa mudar entre ambientes fica escrito no código ou no `docker-compose.yml`.

**2. O `.env.example` é versionado e lista todas as variáveis** necessárias para rodar o projeto, agrupadas e comentadas, com valores de desenvolvimento que funcionam sem alteração. O `.env` não é versionado. Para rodar:

```bash
cp .env.example .env
docker compose up -d
```

Para outro ambiente, basta trocar os valores no `.env`.

**3. O `docker-compose.yml` lê o `.env` sem valor padrão.** Toda variável é obrigatória (`${VAR:?mensagem}`). Sem o `.env`, a subida falha logo, com uma mensagem que manda copiar o `.env.example`. Cada serviço recebe só as variáveis de que precisa: o painel não recebe a senha do superusuário nem a do pipeline.

**4. O código Python lê a configuração com pydantic-settings.** Cada pacote que precisa de configuração tem a sua classe `Settings`, com tipos e validação: `pipeline.settings` e `dashboard.settings`. A classe é instanciada uma vez, numa função com cache, e um valor ausente ou inválido falha na leitura, com o nome da variável. O `core` continua sem dependências (ADR 0018).

**5. A configuração do próprio Airflow** (`AIRFLOW__...`) e a conexão do Airflow com o banco do projeto (`AIRFLOW_CONN_REALRETURN_DB`) são montadas no `docker-compose.yml` a partir das variáveis do `.env`.

## Alternativas consideradas

- **Valores padrão no `docker-compose.yml`** (`${VAR:-padrão}`). O projeto sobe sem o passo de cópia, mas os valores ficam espalhados no compose e no código, que é o problema que esta decisão resolve.
- **`os.environ` direto no código.** Sem tipos, sem validação e com a leitura espalhada pelos módulos.
- **Variables do Airflow.** Ficam no banco de metadados, só servem ao pipeline e são lidas a cada análise das DAGs.
- **Uma classe `Settings` no `core`.** Evitaria repetir os campos de conexão no pipeline e no painel, mas daria ao `core` uma dependência e entregaria a cada serviço variáveis de que ele não precisa.

## Consequências

- Rodar o projeto passa a exigir um comando antes do `docker compose up`: copiar o `.env.example` para `.env`. Nenhum valor precisa ser preenchido, então o projeto continua sem cadastro e sem chave de API.
- Toda variável nova entra no mesmo commit no `.env.example`, na classe `Settings` que a lê e, quando for o caso, no `docker-compose.yml`.
- Os campos de conexão com o banco aparecem nas classes do pipeline e do painel. É uma repetição pequena e deliberada (ver alternativas).
