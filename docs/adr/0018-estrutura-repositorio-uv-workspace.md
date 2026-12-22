# 0018 — Estrutura do repositório com uv workspace

- **Status:** Aceito

## Contexto

O projeto tem dois tipos de código Python com dependências muito diferentes:

- o pipeline, que roda no Airflow e depende de `apache-airflow`, pandas, Pandera e requests;
- o painel, que roda no Streamlit e não deve carregar o Airflow, que é pesado e fixa versões de muitas bibliotecas.

Os dois compartilham algumas regras: o calendário de dias úteis (usado na janela do dólar e no cálculo de atualidade do painel) e os nomes de schemas e tabelas. Se essas regras forem duplicadas, podem divergir.

O repositório também precisa de uma estrutura previsível, sem código solto na raiz, e de um único jeito de gerenciar a versão do Python e as dependências.

## Decisão

Usar um **uv workspace** com três membros, todos em src layout:

| Membro | Pacote | Depende de | Vai para |
| --- | --- | --- | --- |
| `packages/core` | `core` | biblioteca padrão | as duas imagens |
| `packages/pipeline` | `pipeline` | `core`, `apache-airflow==3.4.1`, pandas, Pandera, requests | imagem do Airflow |
| `packages/dashboard` | `dashboard` | `core`, Streamlit, pandas, psycopg | imagem do painel |

```
real-return/
├── pyproject.toml          # raiz do workspace: membros e ferramentas de desenvolvimento
├── uv.lock
├── .python-version
├── docker-compose.yml
├── packages/
│   ├── core/src/core/
│   ├── pipeline/src/pipeline/
│   │   ├── dags/           # montada como pasta de DAGs do Airflow
│   │   ├── sql/            # DDL das tabelas (package data)
│   │   └── samples/        # retrato das APIs para o fallback (package data)
│   └── dashboard/src/dashboard/
├── docker/                 # Dockerfiles e scripts de inicialização do Postgres
└── docs/
```

Regras:

- **A versão do Python é gerenciada pelo uv** (`uv python pin`) e é a mesma da imagem do Airflow.
- **Toda dependência entra pelo uv** (`uv add --package <membro> <pacote>`, ou `uv add --dev` para ferramentas). Nenhuma dependência é editada à mão nem instalada com pip.
- **As imagens são montadas a partir do lock** (`--frozen`), cada uma com o seu membro e o `core`. Na imagem do Airflow, os pacotes do projeto são instalados por cima do Airflow da imagem, sem alterar as dependências dele.
- **As DAGs ficam dentro do pacote** (`pipeline/dags/`), e essa pasta contém só arquivos de DAG, porque o DAG Processor lê todos os `.py` dela.
- **A criação do banco é dividida:** `docker/postgres/init/` cria os bancos e o usuário somente leitura; o `airflow-init` aplica o DDL que está no pacote `pipeline`.
- **Todo nome de arquivo é em inglês.** O conteúdo da documentação é em português.

## Alternativas consideradas

- **Um único pacote com tudo.** A imagem do painel levaria o Airflow inteiro.
- **Projetos independentes ligados por dependência de caminho.** Cada um teria o seu lock, e as versões compartilhadas poderiam divergir. Fica como plano B caso o lock único não resolva (ver Consequências).
- **Dois membros, sem o `core`.** O calendário de dias úteis e os nomes de tabelas seriam duplicados no painel.
- **Layout plano, com `dags/` e módulos na raiz.** Mistura código com arquivos de projeto e dificulta empacotar o código para as imagens.
- **pip com `requirements.txt`.** Sem lock de verdade e sem gerenciar a versão do Python.

## Consequências

- Cada imagem leva só o que precisa: o painel não tem Airflow, e o Airflow não tem Streamlit.
- Um único `uv.lock` garante as mesmas versões das bibliotecas compartilhadas nos dois containers.
- **Risco: o lock é resolvido para o workspace inteiro.** O Airflow 3.4.1 e o Streamlit precisam caber no mesmo conjunto de versões, mesmo rodando em containers separados. O primeiro passo da implementação é criar os três `pyproject.toml` e rodar `uv lock`. Se não resolver, o `dashboard` sai do workspace e passa a ser um projeto independente.
- **Risco: nomes de pacote genéricos.** `core`, `pipeline` e `dashboard` podem colidir com módulos de mesmo nome entre os pacotes instalados na imagem do Airflow. Antes de usar os nomes, confirmar dentro da imagem que `import core`, `import pipeline` e `import dashboard` falham. Se algum existir, renomear o pacote.
