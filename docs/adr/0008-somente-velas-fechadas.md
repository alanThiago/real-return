# 0008 — Somente velas fechadas

- **Status:** Aceito

## Contexto

A última vela devolvida pela Binance costuma estar em formação: o preço de fechamento, a máxima, a mínima
e o volume mudam até o fim do período. Indicadores calculados sobre ela mudariam a cada execução
e poderiam disparar alertas que depois deixam de valer.

## Decisão

- A Bronze guarda a resposta completa, inclusive a vela aberta.
- A Silver aceita só velas fechadas: `close_time` anterior ao fim da janela da execução.
- Indicadores e alertas da Gold são calculados só sobre velas fechadas.

## Alternativas consideradas

- **Gravar a vela aberta e sobrescrevê-la depois com o upsert.** O resultado final fica correto, mas entre uma execução
  e outra o painel mostra um valor provisório, e um alerta pode ser disparado por um preço que não se confirma.

## Consequências

- Os dados da Silver e da Gold não mudam depois de gravados, salvo correções da fonte.
- O dado mais recente do painel tem até uma hora de atraso. Para o público do produto, que acompanha a posição ao longo dos dias, isso é aceitável.
- Usar o fim da janela da execução, e não o relógio, mantém o resultado determinístico em reexecuções.
