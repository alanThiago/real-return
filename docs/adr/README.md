# Registros de Decisão de Arquitetura (ADRs)

Cada arquivo registra uma decisão: o contexto, as opções avaliadas, a escolha e as consequências.
Um ADR aceito não é editado; se a decisão mudar, um novo ADR o substitui.

| Nº | Decisão | Status |
| --- | --- | --- |
| [0001](0001-orquestrador-airflow.md) | Airflow como orquestrador | Aceito |
| [0002](0002-localexecutor-postgres-unico.md) | LocalExecutor e Postgres único | Aceito |
| [0003](0003-arquitetura-medalhao.md) | Arquitetura medalhão | Aceito |
| [0004](0004-fontes-binance-bcb.md) | Binance e Banco Central como fontes | Aceito |
| [0005](0005-idempotencia-chaves-naturais-upsert.md) | Idempotência por chaves naturais e upsert | Aceito |
| [0006](0006-fuso-horario-dia-de-referencia.md) | Fuso horário e dia de referência | Proposto |
| [0007](0007-dolar-dias-sem-cotacao.md) | Dólar em dias sem cotação e dado atrasado | Aceito |
| [0008](0008-somente-velas-fechadas.md) | Somente velas fechadas | Aceito |
| [0009](0009-retornos-logaritmicos.md) | Retornos logarítmicos na decomposição | Proposto |
| [0010](0010-dags-agendamento-por-dados.md) | DAGs e agendamento orientado a dados | Aceito |
| [0011](0011-resiliencia-apis-externas.md) | Resiliência às APIs externas | Aceito (detalhado pelos 0023 e 0026) |
| [0012](0012-observabilidade-de-dados.md) | Observabilidade de dados | Aceito |
| [0013](0013-contrato-fontes-pandera.md) | Contrato com as fontes com Pandera | Aceito |
| [0014](0014-painel-streamlit.md) | Painel em Streamlit | Aceito |
| [0015](0015-carga-historica.md) | Carga histórica em DAG própria | Aceito |
| [0016](0016-bronze-sem-object-storage.md) | Bronze no Postgres, sem object storage | Aceito |
| [0017](0017-fabrica-de-ingestao.md) | Fábrica de ingestão reutilizável | Aceito |
| [0018](0018-estrutura-repositorio-uv-workspace.md) | Estrutura do repositório com uv workspace | Aceito (regra de nomes de arquivo substituída pelo 0020; montagem das DAGs substituída pelo 0022) |
| [0019](0019-granularidade-gold.md) | Granularidade da Gold e regras do modelo de dados | Aceito |
| [0020](0020-nomes-arquivos-documentacao.md) | Nomes dos arquivos de documentação em português | Aceito |
| [0021](0021-configuracao-variaveis-de-ambiente.md) | Configuração por variáveis de ambiente com pydantic-settings | Aceito |
| [0022](0022-imagem-autossuficiente.md) | Imagem autossuficiente, sem código montado do host | Aceito |
| [0023](0023-criterio-de-fallback.md) | Quando a ingestão usa a amostra | Aceito |
| [0024](0024-carga-silver-e-portoes.md) | Carga da Silver em SQL e portões no intervalo carregado | Aceito |
| [0025](0025-recomputacao-da-gold.md) | Regras da recomputação da Gold | Aceito |
| [0026](0026-margem-da-marca-dagua-e-resposta-invalida.md) | Margem da marca d'água e resposta inválida das APIs | Aceito |
| [0027](0027-indicadores-alertas-e-portoes-da-gold.md) | Indicadores deterministas, alertas que deixam de valer e portões da Gold | Aceito |
| [0028](0028-painel-atualidade-e-calendario.md) | Painel: atualidade, calendário de feriados e apresentação | Aceito |

Convenção: código e nomes de arquivos de código são em inglês. A documentação em `docs/`, inclusive o nome dos arquivos, é em português ([ADR 0020](0020-nomes-arquivos-documentacao.md)).
