# 0006 — Fuso horário e dia de referência

- **Status:** Proposto

## Contexto

As fontes usam referências de tempo diferentes:

- a Binance devolve horários em milissegundos, em UTC;
- o Banco Central devolve datas (`dd/mm/aaaa`) do calendário brasileiro, sem horário.

Para converter o bitcoin em reais, cada vela precisa ser ligada a um dia de cotação do dólar.
Sem uma regra explícita, a vela das 22h de Brasília, que em UTC já pertence ao dia seguinte,
seria convertida com o dólar do dia errado, e o erro passaria despercebido.

## Decisão

- Todo horário é gravado em UTC, em colunas `timestamptz`.
- O **dia de referência** de uma vela é a data do calendário de `America/Sao_Paulo` no seu horário de abertura.
  É o mesmo calendário da cotação do dólar e o do investidor brasileiro.
- As agregações diárias da Gold usam esse dia de referência.
- As DAGs declaram o fuso explicitamente, para que os agendamentos não dependam do fuso do servidor.

## Alternativas consideradas

- **Dia de referência em UTC.** É mais simples de calcular, mas desalinha 3 horas por dia com o calendário do dólar
  e com o dia que o investidor enxerga.
- **Gravar horários no fuso local.** Complica comparações e cálculos e esconde o fuso dentro do dado.

## Consequências

- Exemplo: uma vela aberta em 21/12 às 01h UTC (20/12 às 22h em Brasília) pertence ao domingo, 20/12, e não à segunda, 21/12. Como domingo não tem cotação, ela usa o dólar de sexta, 18/12 (ADR 0007).
- O dia de referência é calculado num só lugar, na Silver, e reutilizado nas camadas seguintes.
