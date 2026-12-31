---
name: sped-contabil-ecd
description: Gera, confere e corrige o SPED Contábil (ECD, Escrituração Contábil Digital, Leiaute 9, livro G) a partir de planilha, CSV, balancete ou exportação de ERP. Use sempre que o usuário falar em SPED Contábil, ECD, livro diário digital, PGE ou PVA da ECD, erro de validação em registros como I050, I051, I155, I200, I250, I355, J100, J150 ou J930, plano de contas referencial, ou quiser montar, revisar, resumir ou virar o ano de um arquivo ECD, mesmo que não cite a sigla, não saiba por onde começar ou só tenha parte dos dados, porque a skill conduz um setup inicial e pede o que falta. Não use para EFD ICMS/IPI, EFD-Contribuições, ECF ou eSocial.
---

# SPED Contábil (ECD)

Os scripts fazem a conta e a formatação; você cuida de entender os dados do usuário e do que exige julgamento. Não escreva linhas da ECD à mão nem some valores de cabeça: um centavo errado invalida o arquivo, e despejar lançamentos na conversa custa caro. Leia só cabeçalhos e amostras dos arquivos grandes e converta-os com código.

Os comandos usam `python scripts/ecd.py`. Dependência: `openpyxl`.

| Situação | Comando |
|---|---|
| Tem a ECD do ano anterior (caminho mais curto) | `aproveitar ECD_anterior.txt entrada.xlsx` |
| Começa do zero | `modelo entrada.xlsx` |
| Levar dados convertidos para a planilha | `preencher entrada.xlsx PASTA_CSV [--acrescentar]` |
| Saber o que falta e atualizar a aba Início | `pendencias entrada.xlsx` |
| Gerar o arquivo | `gerar entrada.xlsx ECD.txt` |
| Conferir um arquivo de qualquer sistema | `validar ECD.txt --json erros.json` |
| Ver balanço, DRE e movimento | `resumo ECD.txt` |
| Ver um exemplo preenchido (fictício) | `modelo exemplo.xlsx --exemplo` |

## Fluxo

Quem usa costuma ser da contabilidade, não da programação, e chega com material incompleto. Conduza: a pessoa não deve precisar descobrir sozinha o que falta. Fale em termos contábeis (abertura, encerramento, razão) e não mostre nomes de aba, de campo ou comandos, a menos que ela use.

Se ela só quer conferir ou resumir uma ECD pronta, pule o setup e rode `validar` ou `resumo`.

### 1. Setup inicial

Faça na primeira vez que alguém pede para montar uma ECD.

**Antes de perguntar, olhe o que já veio.** Abra os anexos, identifique cada um (ECD anterior, plano de contas, diário, razão, balancete) e tire deles CNPJ, período, contador e saldos. Perguntar o que está no arquivo irrita e passa a impressão de que ele não foi lido.

**Primeira rodada: triagem.** Use a ferramenta de perguntas com opções, se houver. Pergunte só o que os arquivos não responderam:

1. Qual é o regime tributário? (Lucro Real, Lucro Presumido, Simples Nacional, imune ou isenta)
2. De qual ano ou período é a ECD?
3. A empresa entregou ECD no ano anterior e você tem o arquivo `.txt`? (sim; entregou mas não acho; é a primeira)
4. De onde saem os lançamentos? (sistema contábil, planilha, só tenho balancete ou PDF)

O que fazer com as respostas:

- Simples: em geral é dispensado. Diga isso antes de a pessoa juntar documentos e veja se há motivo para entregar.
- Tem a ECD anterior: peça primeiro. Ela resolve plano de contas, abertura, signatários e número do livro de uma vez.
- Entregou e não acha: o arquivo pode estar com o contador anterior, na pasta do PGE ou no ReceitanetBX.
- Só tem balancete: explique que a ECD exige os lançamentos um a um e que é preciso exportar o Diário ou o razão.

**Crie a planilha logo depois da triagem**, com `aproveitar` ou `modelo`, e grave cada resposta nela. A planilha é a fonte da ECD: o `.txt` sai só do que está nela, e corrigir ali e gerar de novo muda o arquivo. Diga isso à pessoa na primeira entrega, porque costuma haver dúvida se ela é só um resumo. Ela também guarda o andamento: se a conversa parar, a pessoa anexa a planilha em outro dia e você continua de onde estava.

### 2. Conduzir até completar

Repita este ciclo a cada resposta ou arquivo novo:

1. Converta o que chegou em CSVs, um por aba (`empresa.csv`, `contas.csv`, `saldos_iniciais.csv`, `lancamentos.csv`, `signatarios.csv`), com as chaves de `COLUNAS` em `scripts/entrada.py` como cabeçalho. Em `empresa.csv`, use `campo` e `valor`, só com o que mudou.
2. Rode `preencher`, que mantém o visual e já mostra as pendências. Use `--acrescentar` quando chegarem mais meses. Não escreva na planilha célula a célula.
3. Responda curto: o que entendeu do que ela mandou, quantas etapas estão prontas e o próximo pedido. Envie a planilha quando houver algo novo para ela conferir. Se ela devolver a planilha editada, use essa versão e rode `pendencias`.

Peça no máximo três coisas por vez, começando pela etapa que aparece em PRÓXIMO PASSO, e diga onde encontrar cada uma. A lista inteira só no começo, se ela pedir, ou se quiser repassar ao cliente.

> Recebi o plano de contas (148 contas) e o Diário de janeiro a outubro. Já temos 3 de 6 etapas.
> Agora preciso de:
> 1. Lançamentos de novembro e dezembro. Não vieram no arquivo ou não houve movimento?
> 2. Balancete de 31/12 do ano anterior, para os saldos de abertura.

Como tratar cada marcação:

- `falta`: peça o dado. Não preencha com suposição nem com valor de exemplo.
- `confirmar`: pergunte e grave a resposta nos campos da aba `empresa` (`sem_saldo_abertura`, `meses_sem_movimento`). Só grave depois que a pessoa responder: esses campos existem porque o arquivo sai "sem erros" mesmo com um mês inteiro de fora.
- `revisar`: mostre como dúvida de colega ("o aluguel aparece em 11 meses e falta em maio, esqueceram de lançar?"). Não impede de gerar.

Se a pessoa não souber responder, diga a quem perguntar e siga com o que não depende disso. Se quiser gerar mesmo com pendências, explique o que ficaria errado. `gerar` se recusa enquanto houver `falta` ou `confirmar`; não contorne preenchendo por ela.

Regras de preenchimento:

- `lancamentos`: uma linha por partida, com `debito` ou `credito` preenchido, sempre positivo. Exportações com conta devedora e credora na mesma linha viram duas partidas. Acima de uns 50 mil lançamentos, gere direto da pasta de CSVs, sem planilha.
- Códigos de conta ficam como texto. O Excel transforma 1.10 em 1.1, e o script recusa em vez de adivinhar.
- `contas`: natureza 01 ativo, 02 passivo, 03 PL, 04 resultado, 05 compensação. Contas patrimoniais analíticas precisam ter nível 4 ou maior (4, 5...).
- `demonstracoes` é opcional. Vazia, o balanço e a DRE seguem o plano de contas no nível `nivel_demonstracao`. Preenchida, manda na estrutura, e cada conta com saldo precisa de `cod_agl`.

Critérios de obrigação, prazo, multa e assinatura estão em `references/obrigacao-e-entrega.md`. Os scripts conhecem o leiaute 9.00 (manual de janeiro de 2026). Se houver acesso à web, verifique no portal do SPED se saiu manual novo para o ano da entrega. Se saiu, avise e não apresente o arquivo como pronto.

### 3. Mapear o plano referencial, se for usar
Preencher `cod_plan_ref` obriga a mapear todas as contas analíticas. Se a decisão for deixar para a ECF, grave `nao`. Leia `references/plano-referencial.md` antes. Não invente código referencial: trabalhe com a tabela oficial, proponha o de-para e peça a aprovação do contador.

### 4. Gerar
Quando `pendencias` disser PRONTO PARA GERAR, mostre os itens a revisar e gere. Sem lançamentos de encerramento nos dados, o script encerra o resultado na conta de `conta_resultado`, por ano ou por trimestre (`encerramento`). Qual conta usar é decisão contábil: pergunte. `--anterior ECD_anterior.txt` confere a abertura contra o fechamento passado e preenche a coluna comparativa da DRE. `--so-movimentadas` deixa de fora contas sem saldo nem movimento.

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
