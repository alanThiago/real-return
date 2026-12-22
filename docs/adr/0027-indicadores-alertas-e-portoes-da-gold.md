# 0027 — Indicadores deterministas, alertas que deixam de valer e portões da Gold

- **Status:** Aceito. Detalha os ADRs 0010, 0012, 0019 e 0025 sem substituí-los.

## Contexto

A Gold é recalculada só a partir do dia mais antigo alterado, com 100 velas de aquecimento (ADR 0025). Ao acrescentar indicadores, alertas e portões, três pontos ficaram em aberto:

1. **RSI e recomputação parcial.** O RSI de Wilder é recursivo: a média de ganhos e de perdas de uma vela depende da média da vela anterior, e assim por diante até o começo do histórico. Calculado a partir do aquecimento, o RSI de uma vela daria um valor ligeiramente diferente conforme o ponto de onde a Gold recalculou. O upsert regravaria valores que não mudaram de verdade, e uma recomputação completa não reproduziria a parcial.
2. **Alertas que deixam de valer.** Uma cotação corrigida pode desfazer um movimento de 1% do dólar. Gravando os alertas só com upsert, o alerta antigo continuaria no painel, de um movimento que nunca aconteceu.
3. **O que um portão da Gold bloqueia.** Na Silver, um portão reprovado impede a Gold de rodar (ADR 0024). Depois da Gold não há outra camada do pipeline: quem lê é o painel, direto das tabelas.

## Decisão

**1. O RSI de cada vela é calculado sobre uma janela fixa das últimas 101 velas** (100 variações), ou menos no começo do histórico. Dentro da janela, a primeira média é simples, sobre as 14 primeiras variações, e as seguintes seguem a suavização de Wilder. O resultado de uma vela depende só das velas da janela, e não de onde o cálculo começou: a recomputação parcial e a completa dão o mesmo número. As médias móveis e as Bandas de Bollinger (desvio padrão populacional, 2 desvios) já não dependem do ponto de partida.

**2. Dentro do intervalo recalculado, um alerta que o novo cálculo não gera mais é apagado.** Os alertas novos são gravados com upsert pela chave, e os que sobraram no intervalo são apagados, na mesma transação. Fora do intervalo, nenhum alerta é tocado.

**3. Os portões da Gold rodam depois do cálculo e antes da marca d'água.** Eles verificam, no intervalo recalculado: a correspondência entre Silver e Gold, o valor em reais, a faixa dos indicadores, a identidade da decomposição (ADR 0009) e a regra de entrada dos alertas. Um portão reprovado **não esconde o dado já gravado**: ele impede a marca d'água de avançar, então a próxima execução recalcula o mesmo intervalo, e a reprovação aparece na auditoria e na página "Saúde dos dados".

**4. Parâmetros dos indicadores e limites dos alertas são regras do produto**, em constantes nomeadas no código, e não variáveis de ambiente (ADR 0021): janelas de 20 e 50 velas, RSI de 14 períodos, Bollinger com 2 desvios, RSI 70/30 e 1% para o dólar.

## Alternativas consideradas

- **RSI de Wilder sobre o histórico inteiro.** É a definição clássica, mas obriga a recalcular desde o começo a cada execução ou a guardar o estado das médias, uma coluna que não existe no modelo de dados.
- **Aceitar a diferença do RSI entre recomputações.** Depois de 100 variações, o peso do ponto de partida na média cai para cerca de 0,2%, mas o resultado deixaria de ser reprodutível e a idempotência ficaria impossível de demonstrar.
- **Nunca apagar alertas.** Mais simples, mas deixaria no painel alertas que os dados atuais não sustentam.
- **Apagar a Gold do intervalo quando um portão reprova.** O painel mostraria um buraco em vez de um dado suspeito, e um problema no portão apagaria dado bom.
- **Limites dos alertas no `.env`.** Eles não mudam entre ambientes. Trocá-los muda o produto, e isso tem de passar por revisão de código.

## Consequências

- A Gold é reprodutível: recalcular do zero ou só a partir de um dia dá os mesmos indicadores, e isso é verificado nos testes e nos critérios de aceite.
- O RSI fica muito próximo do clássico nas velas com janela completa: o começo da janela pesa cerca de 0,2% nas médias de ganhos e perdas. No começo do histórico, com menos de 101 velas, o valor usa a janela disponível.
- Os alertas sempre refletem os dados atuais do intervalo recalculado, inclusive depois de uma correção da fonte.
- Um portão da Gold reprovado deixa o dado visível até a correção. Quem olha o painel vê a reprovação na página "Saúde dos dados".
