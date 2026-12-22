# ADR 0020 — Nomes dos arquivos de documentação em português

**Status:** Aceito. Substitui a regra "Todo nome de arquivo é em inglês" do ADR 0018.

## Contexto

O ADR 0018 definiu que todo nome de arquivo do repositório é em inglês. A regra faz sentido para o código, cujos nomes viram imports, caminhos e nomes de pacote. Mas a documentação é escrita em português para quem avalia e opera o projeto, e o nome do arquivo é a primeira coisa que essa pessoa lê ao navegar por `docs/`. Um documento em português com nome em inglês obriga a traduzir mentalmente para achar o que se procura.

## Decisão

- **Tudo em `docs/` tem nome de arquivo em português**: documentos, ADRs e imagens. Exemplos: `arquitetura.md`, `visao.md`, `modelo-de-dados.md`, `adr/0003-arquitetura-medalhao.md`.
- Os nomes seguem o padrão de arquivo do resto do repositório: minúsculas, sem acento, palavras separadas por hífen.
- **Ficam com o nome padrão** dois arquivos cujo nome é exigido por uma ferramenta, e não escolhido pelo projeto:
  - `README.md`, que o GitHub abre sozinho ao exibir uma pasta;
  - `c4/workspace.dsl`, que é o nome que o Structurizr procura.
- **Fora de `docs/`, nada muda:** código, nomes de arquivos de código, tabelas e colunas continuam em inglês.

## Alternativas consideradas

- **Manter tudo em inglês, como no ADR 0018.** Mantém uma regra só, mas com o custo de leitura descrito acima.
- **Traduzir também `README.md` e `workspace.dsl`.** O GitHub deixaria de mostrar o índice dos ADRs, e o Structurizr Lite deixaria de achar o modelo.

## Consequências

- Os documentos de `docs/` foram renomeados, e os links entre eles, atualizados.
- O `AGENTS.md` e o índice dos ADRs registram as duas regras de nome: inglês no código e português em `docs/`.
