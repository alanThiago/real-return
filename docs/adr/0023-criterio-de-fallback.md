# 0023 — Quando a ingestão usa a amostra

- **Status:** Aceito. Detalha o ADR 0011 sem substituí-lo.

## Contexto

O ADR 0011 decidiu que, se a API continuar indisponível na última tentativa, a ingestão usa o retrato de amostra em vez de falhar. Na implementação, ficaram três perguntas abertas:

1. **O que conta como "indisponível"?** Nem todo erro de uma chamada HTTP quer dizer que a API está fora do ar. Um `400` ou um `404` de URL errada quer dizer que o pipeline pediu errado: um parâmetro trocado, uma URL com erro de digitação no `.env`. Se esses erros também levassem à amostra, a DAG terminaria verde, com dado antigo, e o defeito nunca apareceria.
2. **Com que janela a amostra entra na Bronze?** A amostra é um retrato de um período passado, e não contém a janela pedida pela execução.
3. **Como demonstrar o retry e o fallback?** O ADR 0011 prevê a variável `SIMULATE_FAILURE`, mas uma falha em todas as tentativas só mostra o fallback, e não o retry se recuperando.

## Decisão

**1. Só a indisponibilidade leva à amostra:**

| Erro | Usa a amostra na última tentativa? |
| --- | --- |
| Erro de conexão, tempo esgotado | Sim |
| HTTP 5xx | Sim |
| HTTP 429 (excesso de requisições) e 418 (bloqueio por limite na Binance) | Sim |
| HTTP 404 de "sem dados" do Banco Central | Não se aplica: é resultado normal, lista vazia (ADR 0007) |
| Qualquer outro 4xx | Não: a tarefa falha |
| Reprovação no contrato | Não: a tarefa falha na hora, sem retry |

A decisão fica numa função pura, testada para cada linha desta tabela.

**2. A amostra entra na Bronze com as janelas dela mesma.** Cada página da amostra tem a sua janela real (`window_start` e `window_end`), e é com ela que a página é gravada, com `origin = 'sample'`. Assim, a amostra nunca finge ser o dado da janela pedida, e um backfill daquele período depois substitui essas linhas pelas reais, pelo upsert (ADR 0005).

**3. A amostra é um retrato real, atualizável.** Os arquivos ficam em `packages/pipeline/src/pipeline/samples/`, no mesmo formato de páginas que os clientes devolvem. Eles são gerados a partir das APIs pelo módulo `pipeline.samples.refresh`, que só roda quando alguém o chama.

**4. A simulação tem dois modos:**

- `SIMULATE_FAILURE`: as fontes que falham de propósito (vazio desliga);
- `SIMULATE_FAILURE_ATTEMPTS`: quantas tentativas falham. Com `0`, todas falham e a última usa a amostra, o que demonstra o fallback. Com um número menor que o total de tentativas, as primeiras falham e a seguinte busca o dado real, o que demonstra o retry se recuperando.

A falha simulada é um erro de conexão, então segue exatamente o caminho de uma queda real.

## Alternativas consideradas

- **Usar a amostra em qualquer erro.** O pipeline nunca falharia por causa da extração, mas esconderia erros de configuração e de código atrás de dado antigo.
- **Gravar a amostra na janela pedida.** A Bronze teria, na janela da execução, dados de outro período, e o backfill não substituiria a amostra.
- **Ajustar os horários da amostra para a janela pedida.** Seria dado sintético, descartado no ADR 0011.
- **Simular só a falha total.** O vídeo não mostraria o retry resolvendo uma falha passageira, que é o caso mais comum.

## Consequências

- Um erro de configuração ou de código aparece como falha na interface do Airflow e na auditoria, mesmo com o fallback ativo.
- Depois de um fallback, a Bronze tem linhas de amostra fora da janela da execução. Isso é esperado e aparece com `origin = 'sample'`.
- O retrato envelhece. Ele serve para o projeto rodar com uma API fora do ar, não para substituir dado atual, e pode ser renovado com `pipeline.samples.refresh`.
