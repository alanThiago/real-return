# 0012 — Observabilidade de dados

- **Status:** Aceito

## Contexto

A interface do Airflow mostra se as tarefas rodaram, mas não se os dados estão certos. Uma ingestão que grava
zero linhas termina verde: é uma falha silenciosa, e o painel passaria a mostrar dado velho como se fosse atual.

A observabilidade de dados costuma ser dividida em cinco pilares: atualidade, volume, esquema, distribuição e linhagem.

## Decisão

| Pilar | Como é coberto |
| --- | --- |
| Atualidade | Calculada na leitura, pelo painel: idade do dado mais recente de cada fonte, com calendário de dias úteis para o dólar. Funciona mesmo com o Airflow parado |
| Volume | Tabela de auditoria (`audit.pipeline_runs`): linhas lidas, gravadas e descartadas por execução, e uso do fallback |
| Esquema | Contrato com as fontes em Pandera (ADR 0013) |
| Distribuição | Portões de qualidade com os operadores SQL do Airflow (`SQLColumnCheckOperator`, `SQLTableCheckOperator`, `SQLCheckOperator`): nulos, duplicatas, preços positivos, buracos na sequência de velas |
| Linhagem | Camadas Bronze → Silver → Gold (ADR 0003) e dependências declaradas por dados (ADR 0010) |

Os portões são tarefas da DAG: se um reprova, a camada seguinte não roda.

Cada público vê o que precisa:

| Público | Pergunta | Onde vê |
| --- | --- | --- |
| Quem opera o pipeline | As tarefas rodaram? Qual regra falhou? | Interface do Airflow |
| Quem cuida dos dados | Os dados estão em dia, completos e corretos? | Página "Saúde dos dados" do painel |
| Investidor | Posso confiar no que estou vendo? | Selo de atualidade no painel |

## Alternativas consideradas

- **Great Expectations.** É o framework mais completo, mas tem contexto, fontes e suítes para configurar:
  complexidade desproporcional para quatro tabelas.
- **Soda Core.** Regras em YAML com verificação de atualidade pronta. É uma dependência a mais, e as versões 3 e 4
  têm sintaxes diferentes. Seria a evolução natural se o número de tabelas crescesse.
- **Coletor (OpenTelemetry, Prometheus, Loki e Grafana).** Serve para observar processos e sistemas, e transporta
  sinais sem produzir as verificações de dados. Seriam três ou quatro serviços a mais, em cima do Airflow.
- **Apenas logs.** Bons para investigar um caso, ruins para responder "como variou o volume nos últimos 30 dias".
- **DAG de monitoramento da atualidade.** Para junto com o scheduler: se o Airflow cair, que é o cenário mais grave,
  ninguém fica sabendo. Calcular a atualidade na leitura cobre esse caso sem uma DAG a mais.

## Consequências

- Nenhuma dependência nova além do Pandera: os operadores SQL vêm no provider Common SQL.
- Dado ruim não chega ao investidor: o portão bloqueia a camada seguinte.
- As métricas ficam numa tabela consultável por SQL. Se o projeto crescer, podem ser exportadas para um coletor
  sem mudar a lógica das verificações.
