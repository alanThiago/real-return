# ADR 0019 — Granularidade da Gold e regras do modelo de dados

**Status:** Aceito

## Contexto

O ADR 0005 deixou a chave da Gold em aberto: `(symbol, reference_date)` ou `(symbol, open_time)`, conforme a granularidade. Ao detalhar o modelo de dados, essa escolha passou a ser necessária, e ela depende do que cada informação precisa:

- **Indicadores técnicos** (médias móveis, RSI e Bollinger) são calculados sobre as velas de 1 hora. Calculados por dia, a carga histórica padrão de 90 dias daria só 90 pontos: pouco para uma média de 50 períodos e lento demais para um alerta de RSI.
- **O retorno decomposto** responde à pergunta do investidor ("quanto ganhei ou perdi em reais, e por quê"), e essa pergunta é diária. O dólar também só muda uma vez por dia útil.

Junto com isso, ficaram abertas outras quatro questões: como evitar alertas repetidos quando uma condição dura várias horas, o que a auditoria registra em um retry, se as camadas se ligam por chave estrangeira e que tipos numéricos usar.

## Decisão

**1. A Gold tem três tabelas, em duas granularidades.**

| Tabela | Chave | Uma linha por |
| --- | --- | --- |
| `gold.hourly_metrics` | `(symbol, open_time)` | vela fechada |
| `gold.daily_returns` | `(symbol, reference_date)` | dia de referência |
| `gold.alerts` | `(alert_type, symbol, reference_time)` | entrada em uma condição |

As três são recalculadas juntas pelo `gold_builder` (ADR 0010). O recálculo recua 100 velas antes do primeiro dia alterado, o dobro da janela mais longa (`sma_50`).

**2. O alerta é disparado quando a condição começa, não a cada vela em que ela continua.** O `reference_time` é a vela em que a condição começou. Com a chave do ADR 0005, isso impede alertas repetidos tanto em reexecuções quanto em condições que duram várias horas.

**3. A auditoria grava uma linha por tentativa.** A chave de `audit.pipeline_runs` é `(dag_id, run_id, task_id, try_number)`, para que uma falha seguida de recuperação apareça no painel como dois eventos. Os portões de qualidade são tarefas e são registrados nessa mesma tabela.

**4. Não há chave estrangeira entre camadas.** As camadas se ligam pelas chaves naturais.

**5. Preços e cotações usam `numeric`, e indicadores usam `double precision`.**

**6. A coluna de data de `silver.usd_brl` se chama `quote_date`**, não `date` como no ADR 0005, porque `date` é o nome de um tipo do SQL.

O detalhamento de cada tabela está em [docs/modelo-de-dados.md](../modelo-de-dados.md).

## Alternativas consideradas

- **Uma tabela Gold só, diária.** Dá indicadores com poucos pontos e alertas atrasados em até um dia.
- **Uma tabela Gold só, horária, com o retorno diário repetido em cada vela.** Duplica o dado diário 24 vezes, e o painel precisaria escolher uma das linhas para mostrar o dia.
- **Alerta a cada vela em que a condição vale.** O painel ficaria cheio de alertas iguais.
- **Uma linha por execução na auditoria, sobrescrita a cada retry.** Esconde a falha que foi recuperada, justamente o que a observabilidade precisa mostrar (ADR 0012).
- **Chaves estrangeiras entre Silver e Gold.** Reprocessar a Silver obrigaria a apagar a Gold antes, o que vai contra o reprocessamento por upsert (ADR 0005).
- **`double precision` em tudo.** Arredonda preços e cotações que a fonte entrega em decimal exato.

## Consequências

- O painel lê os indicadores e alertas na tabela horária e o retorno na tabela diária, sem agregar nada na hora da leitura.
- O `gold_builder` grava três tabelas na mesma execução. Por isso, a marca d'água só avança depois que as três terminam.
- Para disparar só na entrada da condição, o cálculo de alertas compara cada vela com a anterior, e o período de aquecimento precisa incluir essa vela anterior.
- A tabela de auditoria cresce com cada retry, o que é irrelevante no volume deste projeto.
