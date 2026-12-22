# 0013 — Contrato com as fontes com Pandera

- **Status:** Aceito

## Contexto

As fontes são externas e podem mudar o formato da resposta sem aviso: um campo a mais, um tipo diferente,
um valor fora do esperado. Os operadores SQL do ADR 0012 checam tabelas que o próprio projeto criou;
uma mudança na fonte quebraria antes, na transformação, com um erro confuso, ou passaria com um campo trocado.

Falta uma verificação do pilar **esquema**: o dado que chegou de fora está no formato combinado?

## Decisão

Validar com **Pandera** o DataFrame de cada fonte na transformação Bronze → Silver, antes de gravar:

- colunas esperadas e seus tipos;
- faixas de valor (preços positivos, volume não negativo);
- regras por linha (máxima maior ou igual à mínima);
- regras do lote (`open_time` sem repetição).

A validação roda sobre a resposta lida da Bronze. Se ela falha, a tarefa falha e nada é gravado na Silver;
a resposta fica guardada na Bronze para investigação. A Silver é sempre carregada a partir da Bronze, o que permite
reconstruí-la com o mesmo código, sem chamar as APIs (ADR 0003).

A divisão com o ADR 0012: o Pandera garante o contrato com as fontes externas, no lote da execução;
os operadores SQL garantem a saúde das tabelas ao longo do histórico.

## Alternativas consideradas

- **Pydantic.** Valida registros individualmente e se destaca em payloads aninhados, APIs e mensagens.
  As fontes entregam listas planas, processadas em lote, e todas as transformações seguintes são em Pandas.
  Regras sobre o conjunto, como unicidade, teriam de ser escritas fora do modelo.
- **Somente os operadores SQL.** Deixariam o pilar esquema descoberto e só detectariam problemas depois de gravar.

## Consequências

- Uma mudança de formato numa fonte falha na hora, com uma mensagem que diz qual regra quebrou.
- O Pandera entra como dependência da imagem do Airflow. Usar `import pandera.pandas as pa`: o import antigo gera aviso nas versões atuais.
- A ferramenta é a mesma usada na disciplina para validação de dados.
