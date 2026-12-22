# 0014 — Painel em Streamlit

- **Status:** Aceito

## Contexto

A Gold existe para ser consumida. O produto precisa mostrar ao investidor o BTC em reais, a decomposição do retorno
e os alertas, e mostrar a quem cuida dos dados a saúde do pipeline (ADR 0012).

O painel tem de subir junto com o resto em `docker compose up`, já pronto, sem nenhuma configuração manual.

## Decisão

Usar **Streamlit**, com o painel definido em código no repositório:

- **Página do investidor:** BTC em reais e em dólar com as Bandas de Bollinger, decomposição do retorno,
  últimos alertas com o RSI atual e um selo de atualidade no topo.
- **Página "Saúde dos dados":** atualidade por fonte, volume por execução, resultado das verificações e uso do fallback.
- O painel só **lê** a Gold e a tabela de auditoria, com um usuário de banco somente leitura.
  Não chama APIs, não calcula nada e não é tarefa do Airflow.
- A atualização é automática, com `st.fragment(run_every=...)` a cada poucos minutos e cache com prazo de validade.
  A frequência acompanha a produção dos dados: de hora em hora para o bitcoin, diária para o dólar.

## Alternativas consideradas

- **Metabase ou Superset.** Têm visual mais corporativo, mas guardam os painéis no próprio banco interno:
  num ambiente novo, a ferramenta subiria vazia sem um passo extra de provisionamento.
- **Grafana.** Aceita painéis provisionados por arquivo, mas é voltado a monitorar séries operacionais;
  contar a história da decomposição do retorno ao investidor fica menos natural.
- **Sem painel, só consultas SQL.** Prova que o pipeline funciona, mas não mostra o valor do produto.

## Consequências

- O painel é versionado e reproduzível a partir do repositório.
- Produção e consumo de dados ficam separados: se o painel cair, o pipeline continua funcionando.
- O Streamlit roda o script inteiro a cada interação; consultas pesadas precisam de cache.
