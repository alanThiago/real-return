# 0024 — Carga da Silver em SQL e portões no intervalo carregado

- **Status:** Aceito. Detalha os ADRs 0005, 0010 e 0012 sem substituí-los.

## Contexto

Ao implementar a Silver, quatro pontos ficaram em aberto:

1. **Onde converter o payload.** As APIs entregam preços e cotações como texto (`"97123.45000000"`). Convertidos para `float` em Python, esses valores podem ser arredondados antes de chegar às colunas `numeric` da Silver (ADR 0019).
2. **O que o upsert grava numa reexecução.** Um upsert que regrava toda linha recebida atualiza o `updated_at` mesmo quando nada mudou. A Gold usa o `updated_at` para saber o que recalcular (ADR 0010), e recalcularia dias que não mudaram.
3. **O que os portões checam.** Com `catchup=False`, um período com o Airflow desligado deixa um buraco no histórico da Silver, o que é esperado. Um portão sobre a tabela inteira reprovaria para sempre depois disso e travaria a Gold.
4. **Quando o Asset da Silver é atualizado.** A Gold é disparada pelo Asset. Se ele for atualizado na carga, a Gold roda mesmo que um portão reprove depois.

## Decisão

**1. A carga da Silver é um `INSERT ... SELECT` a partir da Bronze, no Postgres.** O payload `jsonb` é expandido e convertido dentro do banco: os textos vão direto para `numeric`, os horários em milissegundos para `timestamptz`, e o `reference_date` é calculado na mesma instrução (ADR 0006). Os valores não passam por `float`, e a Silver sempre nasce da Bronze. O SQL de cada fonte fica num arquivo do pacote e é referenciado no `SourceConfig` (ADR 0017).

**2. O upsert só grava o que mudou.** O `ON CONFLICT ... DO UPDATE` tem uma condição `WHERE ... IS DISTINCT FROM`: uma linha com os mesmos valores (inclusive a origem) não é regravada e não tem o `updated_at` alterado. Reexecutar uma janela grava zero linhas, e isso aparece na auditoria.

**3. Os portões checam só o intervalo carregado na execução**, do início da primeira página gravada ao fim da última. No fallback, esse é o intervalo da amostra (ADR 0023). As regras são as do ADR 0012: nulos, duplicatas, valores positivos e, para as velas, nenhum buraco no intervalo.

**4. O Asset da Silver é atualizado por uma tarefa final, `publish_silver`, que só roda se todos os portões passarem.** Um portão reprovado impede o disparo da Gold.

## Alternativas consideradas

- **Converter em Python com `Decimal`.** Evita o `float`, mas leva a conversão para fora do banco e exige ler a Bronze de novo em Python, linha a linha.
- **Upsert sem condição.** É mais simples, mas faz a Gold recalcular dias sem mudança e esconde, na auditoria, se a reexecução alterou algo.
- **Portões sobre a tabela inteira.** Detectariam também buracos antigos, mas um buraco esperado (Airflow desligado) travaria o pipeline. A atualidade dos dados, que mostra esses períodos, é calculada pelo painel (ADR 0012).
- **Asset atualizado na carga da Silver.** A Gold seria disparada com dado que acabou de ser reprovado.

## Consequências

- A Silver tem exatamente os dígitos que a fonte enviou.
- A idempotência pode ser demonstrada com números: a reexecução registra `rows_written = 0`.
- Um buraco dentro do intervalo de uma execução reprova o portão, inclusive quando a própria Binance ficou sem velas. Nesse caso a reprovação está certa, e o caso precisa ser decidido por uma pessoa.
- Buracos entre execuções não são verificados pelos portões. Enquanto o Airflow está parado, o painel mostra o dado como atrasado; depois, o período sem dados fica visível nos gráficos.
