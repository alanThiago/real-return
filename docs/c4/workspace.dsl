workspace "Real Return" "Arquitetura do Real Return: quanto do retorno do bitcoin, em reais, veio do BTC e quanto veio do dólar." {

    !identifiers hierarchical

    # "true" para o documento de arquitetura; "false" para exportar as imagens dos slides.
    !const SHOW_DESCRIPTIONS "true"

    model {

        # ---------------------------------------------------------------
        # Pessoas
        # ---------------------------------------------------------------
        investor = person "Investidor" "Investidor brasileiro de criptomoedas que mede o resultado em reais."
        dataEngineer = person "Engenheiro de dados" "Opera o pipeline e cuida da qualidade dos dados."

        # ---------------------------------------------------------------
        # Sistemas externos
        # ---------------------------------------------------------------
        binance = softwareSystem "Binance API" "Dados públicos de mercado (data-api.binance.vision). Velas OHLCV do BTCUSDT, sem chave." "External"
        bcb = softwareSystem "Banco Central do Brasil (SGS)" "Séries temporais oficiais. Série 1: dólar comercial, venda, diário. Sem chave." "External"

        # ---------------------------------------------------------------
        # Sistema
        # ---------------------------------------------------------------
        realReturn = softwareSystem "Real Return" "Mostra o BTC em reais, decompõe o retorno em BTC e câmbio, calcula indicadores e gera alertas." {

            scheduler = container "Airflow Scheduler" "Agenda as DAGs e executa as tarefas como subprocessos (LocalExecutor); as tarefas usam o Task SDK." "Apache Airflow 3.4, Python" {

                group "DAGs" {
                    btcIngestion = component "btc_ingestion" "Ingestão do BTC de hora em hora. Atualiza o Asset silver.candles." "Airflow DAG" "DAG"
                    usdBrlIngestion = component "usd_brl_ingestion" "Ingestão do dólar nos dias úteis, com janela de reconsulta de 5 dias úteis. Atualiza o Asset silver.usd_brl." "Airflow DAG" "DAG"
                    historicalLoad = component "historical_load" "Carga histórica @once na primeira subida (parâmetro days, padrão 90)." "Airflow DAG" "DAG"
                    gold = component "gold" "Disparada por silver.candles OU silver.usd_brl. Recalcula a Gold a partir do dia mais antigo alterado." "Airflow DAG" "DAG"
                }

                group "Pacote pipeline" {
                    ingestionPipeline = component "ingestion_pipeline" "Fábrica de tarefas reutilizável: extrair, gravar a Bronze, carregar a Silver (com contrato) e rodar os portões, para uma janela qualquer." "Python, TaskGroup"
                    binanceClient = component "binance_client" "Busca velas da janela em blocos de até 1.000. Na última tentativa, usa o retrato de amostra." "Python, requests"
                    bcbClient = component "bcb_client" "Busca a série 1 com dataInicial e dataFinal. Na última tentativa, usa o retrato de amostra." "Python, requests"
                    contracts = component "contracts" "Contrato com as fontes: colunas, tipos, faixas e unicidade." "Pandera"
                    bronzeWriter = component "bronze_writer" "write_bronze(source, window, payload): único ponto de gravação da Bronze." "Python"
                    silverLoader = component "silver_loader" "Tipagem, somente velas fechadas, reference_date em America/Sao_Paulo, upsert com updated_at." "Python, pandas"
                    goldBuilder = component "gold_builder" "Marca d'água, BTC em reais (último dólar disponível), decomposição com log-retornos, indicadores e alertas." "Python, pandas"
                    qualityChecks = component "quality_checks" "Portões entre camadas: nulos, duplicatas, preços positivos, buracos na sequência de velas." "Airflow SQL check operators"
                    audit = component "audit" "Callbacks de retry e falha; registra linhas lidas, gravadas, descartadas e uso do fallback." "Python"
                }
            }

            dagProcessor = container "Airflow DAG Processor" "Lê os arquivos de DAG e grava a versão serializada no banco de metadados." "Apache Airflow 3.4"
            apiServer = container "Airflow API Server" "Interface web (execuções, logs, reprocessamento, linhagem dos Assets), API REST e Execution API usada pelas tarefas." "Apache Airflow 3.4"

            dashboard = container "Painel" "Página do investidor (BTC em reais, decomposição, alertas, selo de atualidade) e página Saúde dos dados. Somente leitura." "Streamlit" "Web"

            airflowDb = container "Metadados do Airflow" "Estado das DAGs, execuções, Assets e pools." "PostgreSQL" "Database"
            group "Banco do projeto (realreturn)" {
                bronzeDb = container "Bronze" "bronze.api_responses: resposta das APIs como chegou (jsonb), com source, window_start, origin e run_id." "PostgreSQL, schema bronze" "Database,Bronze"
                silverDb = container "Silver" "silver.candles e silver.usd_brl: dados tipados, só velas fechadas, reference_date e updated_at." "PostgreSQL, schema silver" "Database,Silver"
                goldDb = container "Gold" "gold.hourly_metrics (por vela), gold.daily_returns (por dia) e gold.alerts." "PostgreSQL, schema gold" "Database,Gold"
                auditDb = container "Auditoria e controle" "audit.pipeline_runs (volume, falhas, fallback) e control.gold_watermark." "PostgreSQL, schemas audit e control" "Database"
            }
            sample = container "Retrato de amostra" "Respostas reais das duas APIs, guardadas no repositório para o fallback." "Package data em pipeline/samples/" "Files"
        }

        # ---------------------------------------------------------------
        # Relações de nível 1 (definidas primeiro para fixar as descrições)
        # ---------------------------------------------------------------
        investor -> realReturn "Acompanha o BTC em reais e de onde veio o resultado"
        dataEngineer -> realReturn "Opera o pipeline e acompanha a saúde dos dados"
        realReturn -> binance "Busca velas do BTCUSDT" "HTTPS/JSON"
        realReturn -> bcb "Busca a cotação do dólar" "HTTPS/JSON"

        # ---------------------------------------------------------------
        # Relações de nível 2
        # ---------------------------------------------------------------
        investor -> realReturn.dashboard "Consulta o painel" "HTTPS"
        dataEngineer -> realReturn.dashboard "Consulta a página Saúde dos dados" "HTTPS"
        dataEngineer -> realReturn.apiServer "Acompanha execuções e reprocessa janelas" "HTTPS"

        realReturn.scheduler -> binance "Busca velas" "HTTPS/JSON"
        realReturn.scheduler -> bcb "Busca cotações" "HTTPS/JSON"
        realReturn.scheduler -> realReturn.sample "Fallback"
        realReturn.scheduler -> realReturn.bronzeDb "Grava" "SQL"
        realReturn.scheduler -> realReturn.silverDb "Carrega" "SQL"
        realReturn.scheduler -> realReturn.goldDb "Recalcula" "SQL"
        realReturn.scheduler -> realReturn.auditDb "Registra" "SQL"
        realReturn.scheduler -> realReturn.airflowDb "Lê e grava o estado das execuções" "SQL"
        realReturn.scheduler -> realReturn.apiServer "Tarefas reportam estado e leem conexões pela Execution API" "HTTP"
        realReturn.apiServer -> realReturn.airflowDb "Lê e grava o estado das execuções" "SQL"
        realReturn.dagProcessor -> realReturn.airflowDb "Grava as DAGs serializadas" "SQL"
        realReturn.dashboard -> realReturn.goldDb "Lê (somente leitura)" "SQL"
        realReturn.dashboard -> realReturn.auditDb "Lê (somente leitura)" "SQL"

        # ---------------------------------------------------------------
        # Relações de nível 3 (Airflow Scheduler)
        # ---------------------------------------------------------------
        realReturn.scheduler.btcIngestion -> realReturn.scheduler.ingestionPipeline "Usa: última hora"
        realReturn.scheduler.usdBrlIngestion -> realReturn.scheduler.ingestionPipeline "Usa: 5 dias úteis"
        realReturn.scheduler.historicalLoad -> realReturn.scheduler.ingestionPipeline "Usa: período inteiro"

        realReturn.scheduler.btcIngestion -> realReturn.scheduler.gold "silver.candles" "Asset" "Asset"
        realReturn.scheduler.usdBrlIngestion -> realReturn.scheduler.gold "silver.usd_brl" "Asset" "Asset"
        realReturn.scheduler.historicalLoad -> realReturn.scheduler.gold "as duas Silvers" "Asset" "Asset"

        realReturn.scheduler.ingestionPipeline -> realReturn.scheduler.binanceClient "Extrai velas"
        realReturn.scheduler.ingestionPipeline -> realReturn.scheduler.bcbClient "Extrai cotações"
        realReturn.scheduler.ingestionPipeline -> realReturn.scheduler.bronzeWriter "Grava a resposta bruta"
        realReturn.scheduler.ingestionPipeline -> realReturn.scheduler.silverLoader "Carrega na Silver"
        realReturn.scheduler.ingestionPipeline -> realReturn.scheduler.qualityChecks "Roda os portões"
        realReturn.scheduler.ingestionPipeline -> realReturn.scheduler.audit "Registra a execução"

        realReturn.scheduler.gold -> realReturn.scheduler.goldBuilder "Recalcula"
        realReturn.scheduler.gold -> realReturn.scheduler.qualityChecks "Roda os portões"
        realReturn.scheduler.gold -> realReturn.scheduler.audit "Registra a execução"

        realReturn.scheduler.binanceClient -> binance "GET /api/v3/klines" "HTTPS/JSON"
        realReturn.scheduler.binanceClient -> realReturn.sample "Lê na última tentativa"
        realReturn.scheduler.bcbClient -> bcb "GET série 1" "HTTPS/JSON"
        realReturn.scheduler.bcbClient -> realReturn.sample "Lê na última tentativa"

        realReturn.scheduler.silverLoader -> realReturn.scheduler.contracts "Valida o contrato antes de gravar"

        realReturn.scheduler.bronzeWriter -> realReturn.bronzeDb "Upsert em bronze.api_responses" "SQL"
        realReturn.scheduler.silverLoader -> realReturn.bronzeDb "Lê a resposta bruta da janela" "SQL"
        realReturn.scheduler.silverLoader -> realReturn.silverDb "Upsert em silver.candles ou silver.usd_brl" "SQL"
        realReturn.scheduler.goldBuilder -> realReturn.silverDb "Lê as linhas alteradas desde a marca d'água" "SQL"
        realReturn.scheduler.goldBuilder -> realReturn.goldDb "Upsert de velas, dias e alertas" "SQL"
        realReturn.scheduler.goldBuilder -> realReturn.auditDb "Lê e avança control.gold_watermark" "SQL"
        realReturn.scheduler.qualityChecks -> realReturn.silverDb "Valida a Silver" "SQL"
        realReturn.scheduler.qualityChecks -> realReturn.goldDb "Valida a Gold" "SQL"
        realReturn.scheduler.audit -> realReturn.auditDb "Grava em audit.pipeline_runs" "SQL"

        # ---------------------------------------------------------------
        # Implantação (Docker Compose)
        # ---------------------------------------------------------------
        local = deploymentEnvironment "Local" {
            deploymentNode "Máquina de quem roda o projeto" "docker compose up" "Docker Compose" {
                deploymentNode "postgres" "Um servidor: banco airflow (metadados) e banco realreturn (schemas bronze, silver, gold, audit e control)" "Docker: postgres:16" {
                    containerInstance realReturn.airflowDb
                    containerInstance realReturn.bronzeDb
                    containerInstance realReturn.silverDb
                    containerInstance realReturn.goldDb
                    containerInstance realReturn.auditDb
                }
                deploymentNode "airflow-scheduler" "" "Docker: apache/airflow:3.4.1 + Pandera" {
                    containerInstance realReturn.scheduler
                    containerInstance realReturn.sample
                }
                deploymentNode "airflow-apiserver" "Porta 8080" "Docker: apache/airflow:3.4.1" {
                    containerInstance realReturn.apiServer
                }
                deploymentNode "airflow-dag-processor" "" "Docker: apache/airflow:3.4.1" {
                    containerInstance realReturn.dagProcessor
                }
                deploymentNode "dashboard" "Porta 8501" "Docker: Python + Streamlit" {
                    containerInstance realReturn.dashboard
                }
                infrastructureNode "airflow-init" "Roda uma vez: migra o banco, cria o usuário, o pool external_apis e as conexões." "Docker: apache/airflow:3.4.1"
            }
        }
    }

    views {

        systemContext realReturn "C1-Contexto" "Nível 1: quem usa o Real Return e de quais sistemas ele depende." {
            include *
            autolayout lr
        }

        container realReturn "C2a-Fluxo-de-dados" "Nível 2 (1/2): de onde vêm os dados, onde ficam em cada camada e quem os consome. O retrato de amostra do fallback aparece no C3b." {
            include binance bcb
            include realReturn.scheduler realReturn.dashboard
            include realReturn.bronzeDb realReturn.silverDb realReturn.goldDb realReturn.auditDb
            autolayout tb
        }

        container realReturn "C2b-Plataforma-Airflow" "Nível 2 (2/2): os serviços do Airflow 3 e como conversam entre si." {
            include dataEngineer
            include realReturn.scheduler realReturn.dagProcessor realReturn.apiServer realReturn.airflowDb
            autolayout tb
        }

        component realReturn.scheduler "C3a-Orquestracao" "Nível 3 (1/4): as quatro DAGs, como uma dispara a outra pelos Assets e o que cada uma usa." {
            include realReturn.scheduler.btcIngestion realReturn.scheduler.usdBrlIngestion realReturn.scheduler.historicalLoad realReturn.scheduler.gold
            include realReturn.scheduler.ingestionPipeline realReturn.scheduler.goldBuilder
            autolayout tb
        }

        component realReturn.scheduler "C3b-Extracao" "Nível 3 (2/4): da API até a Bronze, com o fallback para o retrato de amostra." {
            include realReturn.scheduler.ingestionPipeline realReturn.scheduler.binanceClient realReturn.scheduler.bcbClient realReturn.scheduler.bronzeWriter
            include binance bcb realReturn.sample realReturn.bronzeDb
            autolayout lr
        }

        component realReturn.scheduler "C3c-Carga-Silver" "Nível 3 (3/4): da Bronze até a Silver, com o contrato e o portão de qualidade." {
            include realReturn.scheduler.ingestionPipeline realReturn.scheduler.silverLoader realReturn.scheduler.contracts realReturn.scheduler.qualityChecks
            include realReturn.bronzeDb realReturn.silverDb
            autolayout tb
        }

        component realReturn.scheduler "C3d-Gold" "Nível 3 (4/4): o recálculo da Gold a partir da Silver." {
            include realReturn.scheduler.gold realReturn.scheduler.goldBuilder realReturn.scheduler.qualityChecks realReturn.scheduler.audit
            include realReturn.silverDb realReturn.goldDb realReturn.auditDb
            autolayout lr 250 100
        }

        dynamic realReturn.scheduler "Fluxo-BTC-falha-e-fallback" "Resiliência: a Binance falha, o Airflow tenta de novo e a última tentativa usa o retrato de amostra." {
            realReturn.scheduler.btcIngestion -> realReturn.scheduler.ingestionPipeline "Última hora"
            realReturn.scheduler.ingestionPipeline -> realReturn.scheduler.binanceClient "Extrai velas"
            realReturn.scheduler.binanceClient -> binance "Erro 5xx (tentativa 1)"
            realReturn.scheduler.binanceClient -> binance "Retry com backoff (tentativas 2 e 3)"
            realReturn.scheduler.binanceClient -> realReturn.sample "Última tentativa: lê a amostra"
            realReturn.scheduler.ingestionPipeline -> realReturn.scheduler.bronzeWriter "Grava a resposta"
            realReturn.scheduler.bronzeWriter -> realReturn.bronzeDb "Upsert com origin = 'sample'"
            realReturn.scheduler.ingestionPipeline -> realReturn.scheduler.audit "Registra o fallback"
            realReturn.scheduler.audit -> realReturn.auditDb "Grava em audit.pipeline_runs"
            autolayout lr
        }

        dynamic realReturn.scheduler "Fluxo-dolar-1-ingestao" "Dólar (1/2): o dólar de sexta chega atrasado e entra na Silver sem duplicar nada. Contrato e portão: ver C3c." {
            realReturn.scheduler.usdBrlIngestion -> realReturn.scheduler.ingestionPipeline "Últimos 5 dias úteis"
            realReturn.scheduler.ingestionPipeline -> realReturn.scheduler.bcbClient "Extrai cotações"
            realReturn.scheduler.bcbClient -> bcb "GET série 1"
            realReturn.scheduler.ingestionPipeline -> realReturn.scheduler.bronzeWriter "Grava a resposta"
            realReturn.scheduler.bronzeWriter -> realReturn.bronzeDb "Upsert"
            realReturn.scheduler.ingestionPipeline -> realReturn.scheduler.silverLoader "Carrega a Silver"
            realReturn.scheduler.silverLoader -> realReturn.bronzeDb "Lê a janela"
            realReturn.scheduler.silverLoader -> realReturn.silverDb "Upsert: entra o dia atrasado"
            autolayout lr
        }

        dynamic realReturn.scheduler "Fluxo-dolar-2-gold" "Dólar (2/2): o Asset dispara a Gold, que recalcula sexta, sábado e domingo em reais." {
            realReturn.scheduler.usdBrlIngestion -> realReturn.scheduler.gold "Atualiza o Asset silver.usd_brl"
            realReturn.scheduler.gold -> realReturn.scheduler.goldBuilder "Recalcula a partir do dia mais antigo alterado"
            realReturn.scheduler.goldBuilder -> realReturn.auditDb "Lê a marca d'água"
            realReturn.scheduler.goldBuilder -> realReturn.silverDb "Lê a cotação de sexta"
            realReturn.scheduler.goldBuilder -> realReturn.goldDb "Upsert de sexta, sábado e domingo em reais"
            realReturn.scheduler.goldBuilder -> realReturn.auditDb "Avança a marca d'água"
            realReturn.dashboard -> realReturn.goldDb "Lê a Gold corrigida"
            autolayout lr
        }

        deployment realReturn local "Implantacao-Local" "O que roda em cada container do docker compose up." {
            include *
            autolayout tb 300 80
        }

        styles {
            element "Element" {
                description ${SHOW_DESCRIPTIONS}
            }
            element "Person" {
                shape Person
                background #08427b
                color #ffffff
            }
            element "Software System" {
                background #1168bd
                color #ffffff
            }
            element "External" {
                background #8a8a8a
                color #ffffff
            }
            element "Container" {
                background #438dd5
                color #ffffff
            }
            element "Database" {
                shape Cylinder
            }
            element "Bronze" {
                background #a0522d
                color #ffffff
            }
            element "Silver" {
                background #a8a9ad
                color #000000
            }
            element "Gold" {
                background #d4af37
                color #000000
            }
            element "Files" {
                shape Folder
            }
            element "Web" {
                shape WebBrowser
            }
            element "Component" {
                background #85bbf0
                color #000000
            }
            element "DAG" {
                background #f2b134
                color #000000
            }
            relationship "Asset" {
                dashed true
                color #c27c0e
            }
        }
    }
}
