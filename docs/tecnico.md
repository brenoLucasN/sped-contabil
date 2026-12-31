# Documentação técnica

## Claude Code

```bash
claude plugin marketplace add brenoLucasN/sped-contabil
claude plugin install sped-contabil-ecd@sped-contabil
```

## SPED Contábil: linha de comando

Requer Python 3 e `openpyxl` (`pip install openpyxl`).

```bash
cd skills/sped-contabil-ecd/scripts
python ecd.py modelo exemplo.xlsx --exemplo                      # empresa fictícia
python ecd.py pendencias exemplo.xlsx                            # o que falta e o que confirmar
python ecd.py preencher entrada.xlsx pasta_csv --acrescentar     # leva CSVs para a planilha
python ecd.py gerar exemplo.xlsx ECD.txt
python ecd.py validar ECD.txt --json erros.json
python ecd.py resumo ECD.txt
python ecd.py aproveitar ECD.txt proximo-ano.xlsx
```

A planilha é a única fonte do arquivo final: `gerar` lê o que está nela e nada mais. Os cabeçalhos podem ser os nomes da planilha ("Conta que recebe o resultado") ou as chaves curtas (`conta_resultado`), definidas em `entrada.py`. Débito e crédito aceitam duas colunas (`debito`, `credito`) ou `valor` com `dc`.

`preencher` substitui as abas que vierem na pasta. Com `--acrescentar`, soma as linhas e recusa número de lançamento repetido. `pendencias` atualiza a aba Início.

`gerar` aceita uma planilha ou uma pasta com um CSV por aba. Opções: `--encerrar CONTA_PL`, `--trimestral`, `--so-movimentadas` e `--anterior ECD.txt`.

`gerar` se recusa a rodar enquanto houver pendência. Mês sem lançamento e falta de saldo de abertura exigem confirmação na aba Empresa, em **Meses sem movimento** e **Começa sem saldos**.

Código de saída: 0 sem erros ou pendências, 1 com erros de validação ou pendências, 2 quando a entrada impede a execução.

## Arquivos

| Arquivo | Papel |
|---|---|
| `SKILL.md` | instruções que o Claude segue |
| `scripts/ecd.py` | linha de comando |
| `scripts/entrada.py` | leitura e desenho da planilha |
| `scripts/painel.py` | aba Início, com o andamento |
| `scripts/pendencias.py` | etapas prontas, o que falta e o que confirmar |
| `scripts/gerar.py` | montagem do arquivo e das demonstrações |
| `scripts/validar.py` | regras de conferência |
| `references/` | obrigação e prazos, plano referencial, erros e correções |

## Cobertura

- **Gera:** 0000, 0001, 0007 (código 00), 0990, I001, I010, I030, I050, I051, I052, I100, I150, I155, I200, I250, I350, I355, I990, J001, J005, J100, J150, J900, J930, J990 e bloco 9.
- **Não gera:** 0020, 0035, 0150, 0180, I012, I015, I020, I053, I075, I157, I300, I310, I5xx, J210, J215, J800, J801, J932, J935 e bloco K. O bloco C é preenchido pelo próprio PGE.
- **Confere:** as principais regras do manual para o livro G. Passar aqui não garante aprovação no PGE.

Os scripts não acessam a rede: só leem e gravam os arquivos indicados.

# SPED Fiscal: códigos de item

```bash
cd skills/sped-fiscal-itens/scripts
python efd.py exemplo pasta_exemplo
python efd.py conferir conferencia.xlsx --efd EFD.txt --xml notas.zip --cadastro produtos.csv
python efd.py corrigir EFD.txt conferencia.xlsx EFD_corrigida.txt    # --retificadora, se já foi transmitida
python efd.py validar EFD.txt                                        # --exigir-0221, se o estado exige
```

| Arquivo | Papel |
|---|---|
| `scripts/arquivo.py` | leitura e gravação da EFD, e posição do código de item em cada registro |
| `scripts/notas.py` | XML de NF-e e NFC-e, e cadastro de produtos |
| `scripts/conferir.py` | cruzamento e sugestões |
| `scripts/planilha.py` | planilha de decisões |
| `scripts/corrigir.py` | aplica as decisões e recusa o que criaria erro novo |
| `scripts/validar.py` | regras de item, unidades e contadores |

- **Como sugere:** código de barras, depois código igual sem zeros e pontuação, depois descrição parecida com o mesmo NCM. Sugestão nunca é aplicada sozinha.
- **Troca de código:** alcança todos os registros com código de item, incluindo blocos C, D, E, G, H, K e 1. Linhas repetidas de K200 e H010 são somadas.
- **Leiautes:** 017 a 021. O campo COD_PROD do C180, novo no 021, não é conferido.
- **Notas canceladas** são ignoradas quando o XML do evento está na mesma pasta.
- **Auditoria:** cada alteração vai para um CSV ao lado do arquivo corrigido.
