# 0003 — Arquitetura medalhão

- **Status:** Aceito

## Contexto

Os dados chegam de duas fontes externas, em formatos diferentes e com os valores como texto.
Antes de virar informação para o investidor, eles passam por tipagem, limpeza, junção e cálculo de indicadores.
Se uma regra de cálculo mudar, o histórico precisa ser recalculado sem chamar as APIs de novo.

## Decisão

Organizar os dados em três camadas, cada uma num schema do Postgres:

- **Bronze:** a resposta da API como chegou (JSON), com metadados da ingestão (origem, horário, execução).
- **Silver:** dados tipados, normalizados e sem duplicatas, com uma linha por vela e uma por dia de cotação do dólar.
- **Gold:** dados de negócio prontos para consumo: BTC em reais, decomposição do retorno, indicadores e alertas.

O painel lê apenas a Gold e a tabela de auditoria.

## Alternativas consideradas

- **Gravar direto o resultado final.** É mais simples, mas perde o dado original: um erro de transformação
  só se corrige chamando a API de novo, e o histórico antigo pode não estar mais disponível.
- **Duas camadas (bruto e final).** Mistura no mesmo passo a limpeza técnica e a regra de negócio,
  e dificulta saber se um erro veio do dado ou do cálculo.

## Consequências

- A Silver e a Gold podem ser reconstruídas a partir da Bronze, sem depender das APIs.
- Cada camada tem um portão de qualidade antes da seguinte (ADR 0012).
- O mesmo dado é guardado em três formas. No volume deste projeto, o custo de armazenamento é desprezível.
