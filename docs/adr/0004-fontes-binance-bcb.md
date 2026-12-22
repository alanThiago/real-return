# 0004 — Binance e Banco Central como fontes

- **Status:** Aceito

## Contexto

O produto precisa do preço do bitcoin em dólar e da cotação do dólar em reais.
O critério principal é que o pipeline rode na máquina de qualquer pessoa sem cadastro, chave ou configuração manual.
Os critérios seguintes são estabilidade, limite de requisições e dados históricos.

## Decisão

- **Bitcoin:** API pública de dados de mercado da Binance (`data-api.binance.vision`), endpoint `/api/v3/klines`,
  símbolo `BTCUSDT`. Não exige chave. Devolve velas OHLCV identificadas pelo horário de abertura,
  com limite de 6.000 de peso de requisição por minuto por IP.
- **Dólar:** API do Sistema Gerenciador de Séries Temporais (SGS) do Banco Central, série 1
  (dólar comercial, venda, diário). É oficial, gratuita e não exige chave.
  Desde março de 2025, consultas de séries diárias exigem `dataInicial` e `dataFinal`, com intervalo máximo de 10 anos.

## Alternativas consideradas

| Fonte | Motivo da rejeição |
| --- | --- |
| brapi.dev | Sem token, só aceita quatro ações de teste; o plano gratuito tem histórico curto e atraso; a B3 só negocia em dias úteis |
| CoinGecko | Sem chave, o limite é de poucas chamadas por minuto, compartilhado por IP; com chave, quem avalia precisaria configurar uma |
| AwesomeAPI | Sem cadastro, os dados passam por cache |
| Alpha Vantage | Plano gratuito limitado a 25 requisições por dia |
| yfinance (Yahoo) | Não é API oficial; bloqueios por excesso de requisições são frequentes e sem limite documentado |

## Consequências

- Ninguém precisa de cadastro nem de chave para rodar o projeto.
- O bitcoin é negociado 24 horas por dia, então a demonstração funciona a qualquer hora.
- A Binance cota em USDT, não em dólar. O projeto assume USDT igual a USD.
- As fontes têm granularidades e calendários diferentes, tratados nos ADRs 0006 e 0007.
- Exceder o limite da Binance pode bloquear o IP; o pool do ADR 0011 limita as chamadas.

## Referências

- [Binance: Market Data Only URLs](https://developers.binance.com/docs/binance-spot-api-docs/faqs/market_data_only)
- [Binance: limites da API](https://www.binance.com/en/support/faq/360004492232)
- [Banco Central: série 1 no portal de dados abertos](https://dadosabertos.bcb.gov.br/dataset/1-taxa-de-cambio---livre---dolar-americano-venda---diario)
