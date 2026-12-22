# 0026 — Margem da marca d'água e resposta inválida das APIs

- **Status:** Aceito. Detalha os ADRs 0010 e 0023 sem substituí-los.

## Contexto

Dois casos apareceram depois que a ingestão e a Gold passaram a rodar juntas.

**1. Alterações gravadas durante uma execução da Gold.** O `updated_at` da Silver é o `now()` do Postgres, que é o horário de **início** da transação que grava, e não o do commit. Imagine uma carga da Silver que começa às 22:00:00 e faz o commit às 22:00:03, enquanto uma execução da Gold disparada pela outra fonte começa às 22:00:01. A Gold não enxerga essas linhas, porque elas ainda não tinham sido confirmadas, e grava 22:00:01 como marca d'água. Na execução seguinte, as linhas têm `updated_at` 22:00:00, anterior à marca, e nunca são recalculadas. As duas ingestões têm horários que coincidem (às 22h UTC em dias úteis), então o caso pode acontecer na operação normal.

**2. Resposta que não é JSON.** Numa execução da `usd_brl_ingestion`, o Banco Central respondeu com sucesso (HTTP 200), mas com um corpo que não era JSON válido. A regra do ADR 0023 classificou o erro como "não é indisponibilidade", e a tarefa falhou na primeira tentativa, sem retry e sem amostra. Uma resposta que não é JSON numa URL que funciona é uma falha do servidor (manutenção, página de erro), não um erro nosso.

## Decisão

**1. A Gold relê as alterações com uma margem antes da marca d'água.** O planejamento busca na Silver as linhas com `updated_at` posterior à marca d'água **menos uma margem**, configurada em `GOLD_WATERMARK_LOOKBACK_MINUTES` (padrão de desenvolvimento: 10 minutos). Uma carga da Silver leva segundos, então a margem cobre com folga qualquer transação ainda aberta quando a Gold leu. Reprocessar as linhas dessa margem não tem custo: o upsert só grava o que mudou (ADR 0024).

**2. Uma resposta HTTP de sucesso com corpo que não é JSON conta como indisponibilidade.** Ela entra na tabela do ADR 0023 junto com erro de conexão, tempo esgotado, 5xx, 429 e 418: tem retry e, na última tentativa, usa a amostra. O cliente registra no log o status, o tipo de conteúdo e o começo do corpo, para que o caso possa ser investigado.

## Alternativas consideradas

- **Marca d'água pelo commit, com o identificador de transação do Postgres.** É exata, mas depende de detalhes internos do banco e complica o código para um ganho que a margem já dá.
- **Gravar o `updated_at` com `clock_timestamp()`.** Diminui a janela, mas não a elimina: o commit continua acontecendo depois.
- **Tratar JSON inválido como erro nosso**, como estava. Uma falha passageira do servidor derrubaria a ingestão sem nenhuma nova tentativa.

## Consequências

- Nenhuma alteração da Silver fica sem recálculo, mesmo com ingestões e Gold rodando ao mesmo tempo.
- Cada execução da Gold reavalia os últimos minutos de alterações, o que não grava nada quando os valores não mudaram.
- Uma URL configurada errada que responda 200 com uma página que não é da API seria tratada como indisponibilidade e cairia na amostra. O caso é improvável, porque uma URL errada costuma responder 404, que continua sendo erro, e o log mostra o corpo recebido.
