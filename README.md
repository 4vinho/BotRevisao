# BotRevisao

Bot local em Python para gerar revisoes diarias a partir de uma planilha do Google Sheets e de PDFs de estudo, com saida pronta em Markdown para uso no Obsidian.

## O que o projeto faz

- le a planilha com os estudos do dia
- identifica o conteudo correspondente em PDFs locais
- seleciona o contexto mais relevante via sumario ou fallback
- gera perguntas com respostas e comentarios usando IA
- salva arquivos Markdown prontos para revisao
- registra auditoria do prompt, do sumario e dos logs de execucao

## Fluxo

```text
Google Sheets -> filtro por data -> busca do PDF -> selecao de conteudo
-> geracao de perguntas -> arquivos Markdown no Obsidian -> logs e auditoria
```

## Estrutura do projeto

```text
BotRevisao/
|-- main.py
|-- config.yaml
|-- .env.example
|-- requirements.txt
|-- README.md
|-- extract_toc.py
`-- src/
    |-- audit_writer.py
    |-- config.py
    |-- content_selector.py
    |-- date_utils.py
    |-- logger.py
    |-- models.py
    |-- obsidian_writer.py
    |-- pdf_extractor.py
    |-- pdf_finder.py
    |-- pdf_reader.py
    |-- pdf_toc_extractor.py
    |-- question_generator.py
    |-- review_service.py
    |-- sheets_reader.py
    |-- summary_writer.py
    |-- text_normalizer.py
    |-- toc_matcher.py
    `-- token_estimator.py
```

## Requisitos

- Python 3.11 ou superior
- acesso de leitura a uma planilha do Google Sheets publicada ou exportavel em CSV
- PDFs organizados em uma pasta local
- Codex CLI autenticado localmente, ou chave da OpenAI para o backend alternativo

## Formato esperado da planilha

Campos canonicos:

- `Data`
- `Disciplina`
- `Assunto`
- `PDF`

O leitor tambem aceita mapeamento por posicao. No caso documentado no projeto:

- coluna `A` = `PDF`
- coluna `B` = `Aula`, tratada como `Assunto`
- coluna `C` = `Disciplina`
- coluna `D` = `Data`

Exemplo:

```text
Data | Disciplina | Assunto | PDF
09/06/2026 | Banco de Dados | 2PL e schedules | banco_de_dados.pdf
```

## Instalacao

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Configuracao

Edite o arquivo `config.yaml` com os caminhos e opcoes do ambiente:

- `GOOGLE_SHEET_URL`
- `PDF_FOLDER_PATH`
- `OBSIDIAN_OUTPUT_PATH`
- `TIMEZONE`
- `TARGET_DATE`
- `QUESTIONS_PER_SUBJECT`
- `CONTENT_SELECTION_MODE`
- `TOC_MAX_SCAN_PAGES`
- `TOC_MAX_SECTION_PAGES`
- `TOC_MIN_MATCH_SCORE`
- `MAX_SOURCE_CHARS`

### Backend de IA

O projeto suporta dois backends:

- `codex_cli`: padrao, usando `codex exec`
- `openai_api`: opcional, usando `OPENAI_API_KEY`

Exemplo de configuracao:

```yaml
LLM_BACKEND: "codex_cli"
CODEX_COMMAND: "C:/Users/Administrator/AppData/Local/Volta/bin/codex.cmd"
CODEX_MODEL: "gpt-5.4-mini"
```

Se quiser usar a API da OpenAI, crie um `.env` com base no `.env.example`:

```env
OPENAI_API_KEY=sua_chave_aqui
OPENAI_MODEL=gpt-4.1-mini
```

## Execucao

Rodando com a data padrao:

```powershell
python main.py
```

Rodando com uma data explicita:

```powershell
python main.py 25/05/2026
```

Se a data for passada pela linha de comando, ela sobrescreve o `TARGET_DATE` do `config.yaml`.

## Modos de selecao de conteudo

- `toc_only`: envia apenas os itens detectados no sumario
- `toc_required`: exige sumario utilizavel, faz match com o assunto e extrai a secao correspondente
- `snippet_fallback`: usa a estrategia antiga de recorte por relevancia como fallback

## Saidas geradas

Na pasta configurada em `OBSIDIAN_OUTPUT_PATH`:

- `YYYY-MM-DD - Perguntas.md`
- `YYYY-MM-DD - Perguntas e Respostas.md`

Na pasta `logs/`:

- logs de execucao
- auditoria dos prompts enviados
- auditoria do sumario e ranking de candidatos
- arquivos de resumo do sumario extraido

## Como funciona internamente

1. Resolve a data alvo.
2. Exporta a planilha do Google Sheets como CSV.
3. Filtra os estudos da data.
4. Encontra o PDF correspondente.
5. Extrai o sumario quando necessario.
6. Seleciona o contexto mais relevante.
7. Estima tokens e registra auditoria.
8. Gera perguntas, respostas e comentarios com IA.
9. Escreve os arquivos finais em Markdown.

## Tratamento de erros

O projeto registra e trata:

- planilha inacessivel
- colunas obrigatorias ausentes
- ausencia de estudos na data consultada
- PDF nao encontrado
- falhas de extracao de texto ou sumario
- falhas na geracao das perguntas
- falhas de escrita no destino do Obsidian

Falhas em um item nao interrompem o processamento dos demais.

## Agendamento no Windows

Exemplo de configuracao no Task Scheduler:

- Programa/script: `C:\caminho\para\python.exe`
- Argumentos: `main.py`
- Iniciar em: `C:\caminho\para\BotRevisao`

Se usar ambiente virtual, aponte para `.venv\Scripts\python.exe`.

## Observacoes

- o link da planilha precisa permitir exportacao em CSV
- a busca dos PDFs e recursiva
- o campo `PDF` pode ser nome de arquivo ou identificador auxiliar
- no modo `codex_cli`, o executavel configurado em `CODEX_COMMAND` precisa estar autenticado e funcional
