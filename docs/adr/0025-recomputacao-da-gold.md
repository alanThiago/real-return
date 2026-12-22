# 0025 — Regras da recomputação da Gold

- **Status:** Aceito. Detalha os ADRs 0007, 0009, 0010 e 0019 sem substituí-los.

## Contexto

O ADR 0010 definiu a recomputação da Gold guiada por alterações, com marca d'água. Ao implementá-la, quatro pontos ficaram em aberto:

1. **Execuções simultâneas.** A Gold é disparada pelos Assets das duas Silvers. A carga histórica atualiza os dois quase ao mesmo tempo, e o Airflow pode criar mais de uma execução da `gold` em sequência. Se duas rodarem juntas, a que terminar por último grava a sua marca d'água, que pode ser posterior a alterações que só a outra viu.
2. **Quando um dia está completo.** A `gold.daily_returns` tem a coluna `is_complete`. Calculada pelo relógio, ela daria resultados diferentes conforme a hora em que a execução roda, inclusive numa reexecução.
3. **Velas sem cotação.** O histórico do bitcoin pode começar antes da primeira cotação do dólar carregada, por exemplo num domingo. Essas velas não têm cotação anterior para a junção do ADR 0007, e o `close_brl` não pode ser nulo.
4. **Onde e como calcular.** A Gold tem a lógica de negócio do projeto: junção com a última cotação, conversão, agregação diária e log-retornos. Um erro ali passa despercebido, e o valor em reais não pode ser arredondado no caminho.

## Decisão

**1. A DAG `gold` roda uma execução por vez** (`max_active_runs=1`). Execuções disparadas enquanto outra roda esperam na fila. Cada uma vê as alterações a partir da marca d'água deixada pela anterior.

**2. Um dia está completo quando a Gold já tem a última vela dele**, a que abre às 23h de São Paulo. A regra depende do dado, e não do relógio: reexecutar dá sempre o mesmo resultado.

**3. Uma vela sem nenhuma cotação até a sua data fica fora da Gold.** Ela é contada como rejeitada na auditoria e registrada no log. Sem cotação publicada não existe valor em reais, e preencher com outra cotação contrariaria o ADR 0007.

**4. Os cálculos ficam em funções puras do módulo `pipeline.gold`, com dinheiro em `Decimal`.** As tarefas só leem do banco, chamam essas funções e gravam. `close_usd`, `usd_brl_rate` e `close_brl` são `Decimal` do começo ao fim; `float` só aparece nos log-retornos. A gravação segue o upsert que só grava o que mudou (ADR 0024).

**5. Os retornos diários são calculados em relação ao dia anterior presente na tabela**, e o primeiro dia recalculado lê o dia anterior a ele sem regravá-lo.

## Alternativas consideradas

- **Permitir execuções simultâneas e travar a marca d'água no banco.** Funciona, mas acrescenta controle de concorrência para um ganho que não existe neste volume: cada execução leva segundos.
- **`is_complete` pelo relógio** (o dia terminou em São Paulo). Simples, mas não determinístico, e marcaria como completo um dia com velas faltando.
- **Usar a primeira cotação disponível para as velas anteriores a ela.** Daria valor em reais a todas as velas, mas com uma cotação de um dia posterior, que não existia naquele momento.
- **Calcular a Gold em SQL.** A junção e a agregação caberiam em SQL, mas os indicadores da entrega seguinte (RSI com suavização) ficariam difíceis, e a lógica não poderia ser testada sem banco.

## Consequências

- Uma rajada de disparos da Gold é processada em fila, sem perder alterações.
- O último dia do histórico aparece como incompleto até a vela das 23h; um dia com vela faltando continua incompleto, o que é a informação correta.
- Os primeiros dias do histórico podem ter menos velas na Gold do que na Silver. A diferença aparece em `rows_rejected` na auditoria.
- A lógica de negócio tem testes que rodam em segundos, sem Docker, e a identidade da decomposição (ADR 0009) é verificada nos testes e nos critérios de aceite.
