---
name: sped-contabil-ecd
description: Gera, confere e corrige o SPED Contábil (ECD, Escrituração Contábil Digital, Leiaute 9, livro G) a partir de planilha, CSV, balancete ou exportação de ERP. Use sempre que o usuário falar em SPED Contábil, ECD, livro diário digital, PGE ou PVA da ECD, erro de validação em registros como I050, I051, I155, I200, I250, I355, J100, J150 ou J930, plano de contas referencial, ou quiser montar, revisar, resumir ou virar o ano de um arquivo ECD, mesmo que não cite a sigla. Não use para EFD ICMS/IPI, EFD-Contribuições, ECF ou eSocial.
---

# SPED Contábil (ECD)

Os scripts fazem a conta e a formatação; você cuida de entender os dados do usuário e do que exige julgamento. Não escreva linhas da ECD à mão nem some valores de cabeça: um centavo errado invalida o arquivo, e despejar lançamentos na conversa custa caro. Leia só cabeçalhos e amostras dos arquivos grandes e converta-os com código.

Os comandos usam `python scripts/ecd.py`. Dependência: `openpyxl`.

| Situação | Comando |
|---|---|
| Tem a ECD do ano anterior (caminho mais curto) | `aproveitar ECD_anterior.txt entrada.xlsx` |
| Começa do zero | `modelo entrada.xlsx` |
| Gerar o arquivo | `gerar entrada.xlsx ECD.txt --encerrar CONTA_PL` |
| Conferir um arquivo de qualquer sistema | `validar ECD.txt --json erros.json` |
| Ver balanço, DRE e movimento | `resumo ECD.txt` |
| Ver um exemplo preenchido (fictício) | `modelo exemplo.xlsx --exemplo` |

## Fluxo

### 1. Enquadrar
Descubra o que falta saber, numa pergunta só: regime tributário, período, se existe ECD anterior, de onde saem os lançamentos e quem é o contador. Optante do Simples em geral é dispensado, então confirme a obrigação antes de trabalhar. Critérios, prazo, multa e assinatura estão em `references/obrigacao-e-entrega.md`.

Confira também se o leiaute mudou: os scripts conhecem a versão 9.00 (manual de janeiro de 2026). Se houver acesso à web, verifique no portal do SPED se saiu manual novo para o ano da entrega. Se saiu, avise e não apresente o arquivo como pronto.

### 2. Preencher a planilha de entrada
Peça a ECD anterior sempre que existir. Ela traz plano de contas, mapeamento referencial, saldos de abertura, signatários e número do livro, que é a parte mais demorada.

Depois converta os dados do usuário para as abas (nomes de coluna em `scripts/entrada.py`). `gerar` também aceita uma pasta com um CSV por aba, melhor para volumes grandes.

- `lancamentos`: uma linha por partida, com valor positivo e D ou C. Exportações com colunas débito/crédito na mesma linha viram duas partidas.
- Códigos de conta ficam como texto. O Excel transforma 1.10 em 1.1, e o script recusa em vez de adivinhar.
- `contas`: natureza 01 ativo, 02 passivo, 03 PL, 04 resultado, 05 compensação. Contas patrimoniais analíticas precisam ter nível 4 ou maior (4, 5...).
- `demonstracoes` é opcional. Vazia, o balanço e a DRE seguem o plano de contas no nível `nivel_demonstracao`. Preenchida, manda na estrutura, e cada conta com saldo precisa de `cod_agl`.

### 3. Mapear o plano referencial, se for usar
Preencher `cod_plan_ref` obriga a mapear todas as contas analíticas. Leia `references/plano-referencial.md` antes. Não invente código referencial: trabalhe com a tabela oficial, proponha o de-para e peça a aprovação do contador.

### 4. Gerar
Sem lançamentos de encerramento na planilha, use `--encerrar` com a conta de PL que recebe o resultado. Pergunte qual é, porque isso é decisão contábil. Acrescente `--trimestral` se a empresa encerra por trimestre. `--anterior ECD_anterior.txt` confere a abertura contra o fechamento passado e preenche a coluna comparativa da DRE. `--so-movimentadas` deixa de fora contas sem saldo nem movimento.

O comando já valida o que gerou. Se ele parar com problemas na entrada, corrija a origem.

### 5. Corrigir erros
Consulte `references/erros-e-correcoes.md` pela regra ou pelo registro. Corrija a causa na planilha e gere de novo.

Nunca feche diferença criando lançamento, mudando valor ou jogando saldo em conta genérica por conta própria. O arquivo é um livro contábil assinado, e um ajuste sem fato por trás é erro contábil mesmo quando valida. Mostre a diferença, a conta e o mês, e deixe o contador decidir.

Itens `REVISAR` (caixa credor, por exemplo) não impedem a entrega, mas costumam indicar lançamento errado ou faltando. Mostre-os.

### 6. Entregar
Envie o .txt e um resumo curto: resultado do período, total do ativo, quantidade de lançamentos, pendências. Diga claramente que:

- a pré-validação cobre as regras principais, não todas; quem decide é o PGE da Receita, onde o usuário importa, valida, assina e transmite;
- o contador precisa revisar e assinar, junto com o responsável pela empresa;
- certificado, senha e transmissão ficam com eles. Não peça nem manipule nenhum dos três.

Se o PGE apontar erro, peça o relatório dele e volte ao passo 5.

## O que os scripts não geram

Livros R, A, B e Z, SCP, moeda funcional, consolidação (bloco K), subcontas (I053), mudança de plano com I157, DLPA/DMPL (J210/J215), anexos e notas explicativas (J800), substituição de ECD (J801/J932), auditores (J935), participantes (0150), filiais (0020) e inscrição em outras entidades (0007 com código diferente de 00).

O validador lê arquivos com esses registros, mas confere pouco neles. Se o caso do usuário depender de algum, diga antes de começar. Vários podem ser incluídos no próprio PGE depois da importação, e o contador deve confirmar quais demonstrações a empresa precisa apresentar.

## Sigilo
A ECD traz a contabilidade inteira da empresa. Não envie o conteúdo a serviços externos nem o publique; entregue como arquivo.
