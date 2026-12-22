# 0011 — Resiliência às APIs externas

- **Status:** Aceito

## Contexto

O pipeline depende de duas APIs que podem falhar de forma passageira (tempo esgotado, erro 5xx, excesso de requisições)
ou ficar fora do ar por mais tempo. Exceder o limite da Binance pode bloquear o IP.

O projeto também precisa funcionar na máquina de quem o avalia, mesmo que uma API esteja indisponível naquele momento.

## Decisão

1. **Retry com backoff exponencial** nas tarefas de ingestão: `retries=3`, `retry_exponential_backoff=True`
   e um `retry_delay` inicial curto. O intervalo cresce a cada tentativa e dá tempo para a API se recuperar.
2. **Pool `external_apis`** com poucas vagas: limita quantas tarefas chamam as APIs ao mesmo tempo, inclusive no backfill.
3. **Callbacks:** `on_retry_callback` e `on_failure_callback` registram cada tentativa e falha na tabela de auditoria (ADR 0012).
4. **Fallback para amostra.** O repositório traz um retrato real de respostas das duas APIs, em `packages/pipeline/src/pipeline/samples/`, como package data.
   Na última tentativa (identificada pelo `try_number`), se a API continuar indisponível, a tarefa usa esse retrato em vez de falhar, e cada linha é gravada com `origin = 'sample'`.
5. **`SIMULATE_FAILURE`:** variável de ambiente que força falhas na ingestão, para demonstrar retry e fallback.

## Alternativas consideradas

- **Retry sem espera.** Repete a chamada imediatamente, enquanto o problema provavelmente continua, e aumenta a carga sobre a API.
- **Falhar sem fallback.** É o comportamento mais "puro", mas uma API fora do ar no momento da avaliação deixaria o projeto sem dados para mostrar.
- **Dados sintéticos como fallback.** Valores inventados poderiam ser confundidos com dados reais.

## Consequências

- Falhas passageiras se resolvem sozinhas, sem intervenção manual.
- O retrato de amostra tem as mesmas chaves dos dados reais: quando a API volta, um backfill do mesmo período substitui essas linhas pelas reais, via upsert (ADR 0005).
- O uso do fallback fica visível na auditoria, na página "Saúde dos dados" e no selo do painel. Ninguém confunde amostra com dado atual.
