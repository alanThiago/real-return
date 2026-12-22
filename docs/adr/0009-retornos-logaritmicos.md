# 0009 — Retornos logarítmicos na decomposição

- **Status:** Proposto

## Contexto

O produto separa o retorno do investidor em reais em duas partes: a variação do bitcoin em dólar
e a variação do dólar em reais. O preço em reais é o produto dos dois:

    BTC_BRL = BTC_USD × USD_BRL

Com retornos simples, as partes não somam o total, porque sobra um termo cruzado:

    (1 + r_total) = (1 + r_btc) × (1 + r_cambio)
    r_total = r_btc + r_cambio + r_btc × r_cambio

Exemplo: BTC +5% e dólar −4% dão um total de +0,8%, e não +1%.
Uma decomposição que não fecha a conta confunde justamente o usuário que o produto quer esclarecer.

## Decisão

Calcular a decomposição com **retornos logarítmicos**, em que a soma é exata:

    ln(BTC_BRL_t / BTC_BRL_t-1) = ln(BTC_USD_t / BTC_USD_t-1) + ln(USD_BRL_t / USD_BRL_t-1)

No exemplo: ln(1,05) + ln(0,96) = 0,0488 − 0,0408 = 0,0080, ou seja, +0,8% no total.

O painel mostra o total como retorno simples, em porcentagem, e a participação de cada fator calculada pelos log-retornos.

## Alternativas consideradas

- **Retornos simples, com o termo cruzado como terceira parcela ("efeito combinado").** É exato, mas a terceira parcela
  é difícil de explicar a um investidor.
- **Retornos simples, ignorando o termo cruzado.** A decomposição não fecha com o total, e o erro cresce com a volatilidade.

## Consequências

- As parcelas somam exatamente o total em qualquer período, e os log-retornos de períodos seguidos também se somam.
- O painel precisa converter os valores para porcentagem ao exibir, com uma nota curta sobre o método.
