# 0007 — Dólar em dias sem cotação e dado atrasado

- **Status:** Aceito

## Contexto

O bitcoin tem preço todos os dias, mas o Banco Central só publica a cotação do dólar em dias úteis.
Fins de semana e feriados não têm cotação.

Além disso, a cotação do dia só sai depois do fechamento. Uma execução pode rodar antes de o dado existir,
e os valores em reais já calculados com a cotação anterior precisam ser corrigidos quando a nova chegar.

## Decisão

1. **Última cotação disponível.** Cada dia de referência (ADR 0006) usa a cotação mais recente com data
   menor ou igual a ele. Na Gold, é uma junção "as of": a última data `<=` o dia da vela.
2. **Janela de reconsulta.** Cada execução da DAG do dólar busca os últimos 5 dias úteis, não só o dia corrente.
   Com o upsert (ADR 0005), um dado que chega atrasado entra na próxima execução sem duplicar nada.
3. **"Sem dados novos" é resultado normal.** A ingestão do dia corrente vazia não é erro: é registrada na auditoria e a execução termina com sucesso.
4. **Reprocessamento da Gold.** Quando chega uma cotação, a recomputação guiada por alterações (ADR 0010) recalcula na Gold os dias a partir dessa data até a véspera
   da próxima cotação conhecida (ou até hoje, se não houver outra). Exemplo: o dólar de sexta corrige sexta, sábado e domingo.

## Alternativas consideradas

- **Deixar sem valor em reais os dias sem cotação.** Abre buracos justamente nos fins de semana, quando o bitcoin
  continua sendo negociado.
- **Interpolar entre duas cotações.** Inventa um valor que não foi publicado e depende de uma cotação futura.
- **Buscar só o dia corrente.** Perde o dado que chega atrasado e exige reprocessamento manual.

## Consequências

- Todo dia tem valor em reais, sempre com uma cotação oficial publicada.
- Um valor em reais pode mudar depois de calculado, quando a cotação daquele dia chega. O painel mostra a data da cotação usada.
- A verificação de atualidade do dólar precisa conhecer o calendário de dias úteis, para não acusar atraso nos fins de semana (ADR 0012).
