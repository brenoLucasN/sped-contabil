# Documentação técnica

## Claude Code

```bash
claude plugin marketplace add brenoLucasN/sped-contabil
claude plugin install sped-contabil-ecd@sped-contabil
```

## Linha de comando, sem o Claude

Requer Python 3 e `openpyxl` (`pip install openpyxl`).

```bash
cd skills/sped-contabil-ecd/scripts
python ecd.py modelo exemplo.xlsx --exemplo                      # empresa fictícia
python ecd.py gerar exemplo.xlsx ECD.txt --encerrar 2.3.02.001
python ecd.py validar ECD.txt --json erros.json
python ecd.py resumo ECD.txt
python ecd.py aproveitar ECD.txt proximo-ano.xlsx
```

`gerar` aceita uma planilha ou uma pasta com um CSV por aba. Opções: `--encerrar CONTA_PL`, `--trimestral`, `--so-movimentadas` e `--anterior ECD.txt`.

Código de saída: 0 sem erros, 1 com erros de validação, 2 quando a entrada impede a execução.

## Arquivos

| Arquivo | Papel |
|---|---|
| `SKILL.md` | instruções que o Claude segue |
| `scripts/ecd.py` | linha de comando |
| `scripts/entrada.py` | leitura e modelo da planilha |
| `scripts/gerar.py` | montagem do arquivo e das demonstrações |
| `scripts/validar.py` | regras de conferência |
| `references/` | obrigação e prazos, plano referencial, erros e correções |

## Cobertura

- **Gera:** 0000, 0001, 0007 (código 00), 0990, I001, I010, I030, I050, I051, I052, I100, I150, I155, I200, I250, I350, I355, I990, J001, J005, J100, J150, J900, J930, J990 e bloco 9.
- **Não gera:** 0020, 0035, 0150, 0180, I012, I015, I020, I053, I075, I157, I300, I310, I5xx, J210, J215, J800, J801, J932, J935 e bloco K. O bloco C é preenchido pelo próprio PGE.
- **Confere:** as principais regras do manual para o livro G. Passar aqui não garante aprovação no PGE.

Os scripts não acessam a rede: só leem e gravam os arquivos indicados.
