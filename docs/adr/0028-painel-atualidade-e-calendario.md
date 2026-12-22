# 0028 — Painel: atualidade, calendário de feriados e apresentação

- **Status:** Aceito. Detalha os ADRs 0007, 0009, 0012 e 0014 sem substituí-los.

## Contexto

O painel em Streamlit (ADR 0014) lê só a Gold e a auditoria e mostra o selo de atualidade calculado na leitura (ADR 0012). Ao especificá-lo, ficaram em aberto:

1. **Quando um dado está atrasado.** O bitcoin tem vela a cada hora; o dólar só tem cotação em dia útil. Sem feriados no calendário, o selo acusaria o dólar como atrasado em todo feriado, e a janela da ingestão do dólar contaria um feriado como dia útil.
2. **Como mostrar a decomposição do retorno.** Os log-retornos somam exatamente (ADR 0009), mas o investidor lê porcentagens simples.
3. **Como deixar claro que um dado é de amostra** (ADR 0011).
4. **Com que ferramenta fazer os gráficos** e de quanto em quanto tempo atualizar.

## Decisão

**1. O calendário de dias úteis do `core` inclui os feriados nacionais e o Carnaval.** Dia útil é de segunda a sexta, menos: 1º de janeiro, 21 de abril, 1º de maio, 7 de setembro, 12 de outubro, 2 de novembro, 15 de novembro, 20 de novembro, 25 de dezembro, a segunda e a terça de Carnaval, a Sexta-feira Santa e Corpus Christi. As datas móveis são calculadas a partir da Páscoa, com a biblioteca padrão. A janela da ingestão do dólar e o selo de atualidade usam o mesmo calendário. A lista é conferida contra os dias úteis sem cotação nos últimos três anos da série 1 do Banco Central.

**2. Regras de atualidade, calculadas pelo painel na leitura:**

| Fonte | Em dia quando | Referência |
| --- | --- | --- |
| BTC | a última vela da Gold fechou há no máximo 2 horas | `max(open_time)` de `gold.hourly_metrics` |
| Dólar | a Gold já tem a cotação do último dia útil anterior a hoje (São Paulo) | `max(usd_brl_quote_date)` de `gold.hourly_metrics` |

Para o dólar, o dia corrente não conta, porque o Banco Central só publica a cotação depois do fechamento (ADR 0007). Os limites são regras do produto e ficam no código.

**3. A decomposição aparece como efeitos multiplicativos.** O retorno total do dia é `exp(log_return_brl) − 1`. O efeito do BTC é `exp(log_return_btc) − 1` e o do câmbio, `exp(log_return_fx) − 1`, de modo que `(1 + efeito BTC) × (1 + efeito câmbio) = 1 + total`. Os três são porcentagens simples, e a relação entre eles é exata.

**4. Dado de amostra é sinalizado no topo de todas as páginas.** Se algum dado exibido tiver `origin = 'sample'`, uma faixa de aviso diz isso e de que período é o retrato.

**5. Gráficos com Altair**, que já vem com o Streamlit, sem dependência nova. O conteúdo é atualizado por `st.fragment(run_every=...)` no intervalo de `DASHBOARD_REFRESH_SECONDS`, que é configuração de ambiente (ADR 0021). As consultas usam cache com o mesmo prazo.

## Alternativas consideradas

- **Calendário só de segunda a sexta.** Simples, mas gera alarme falso em todo feriado.
- **Biblioteca de feriados** (por exemplo, `holidays`). Resolve, mas dá ao `core` uma dependência, contra o ADR 0018, para uma lista curta e estável.
- **Mostrar os log-retornos como porcentagem.** São próximos dos retornos simples em movimentos pequenos, mas não são o que o investidor entende por "subiu 3%".
- **Plotly.** Mais recursos interativos, mas é uma dependência nova sem ganho para estes gráficos.
- **Atualidade pela auditoria** (horário da última execução). Mostraria que o pipeline rodou, não que o dado chegou: uma execução que cai na amostra tem sucesso e dado velho.

## Consequências

- O selo não acusa atraso em fim de semana nem em feriado nacional. Feriados que não estão na lista, como um feriado bancário extraordinário, podem gerar um alerta de atraso, que é o comportamento conservador.
- A janela da ingestão do dólar passa a pular feriados: os "5 dias úteis" do ADR 0007 são dias com cotação esperada.
- A decomposição exibida fecha exatamente com o total.
- Quem olha o painel sempre sabe se está vendo dado atual, atrasado ou de amostra.
