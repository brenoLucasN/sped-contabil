---
name: sped-fiscal-itens
description: Confere e corrige códigos de produto no SPED Fiscal (EFD ICMS/IPI), cruzando o arquivo da EFD, os XML das notas e o cadastro de produtos. Use sempre que o usuário falar em SPED Fiscal, EFD ICMS/IPI, código do produto diferente entre nota e cadastro, código de saída diferente do cadastrado, código do fornecedor, item duplicado, caixa e unidade, unidade de medida sem conversão, ou erro nos registros 0190, 0200, 0205, 0220, 0221, C170, H010 ou K200, mesmo que ele diga só "SPED" ou "o PVA recusou o item". Não use para SPED Contábil (ECD), EFD-Contribuições ou cálculo de ICMS.
---

# SPED Fiscal: códigos de item

O problema que esta skill resolve: o mesmo produto aparece com códigos diferentes na nota, no cadastro, no estoque e na EFD. Os scripts acham as divergências e aplicam as correções. A decisão é de quem conhece o produto, porque um código parecido pode ser outro item, e juntar dois produtos errados distorce o estoque e o imposto.

Quem usa costuma ser da contabilidade. Fale de produto, caixa, nota e estoque; cite número de registro só como apoio e não mostre comandos.

Os comandos usam `python scripts/efd.py`. Dependência: `openpyxl`.

| Situação | Comando |
|---|---|
| Cruzar os arquivos e criar a planilha de decisões | `conferir conferencia.xlsx --efd EFD.txt --xml PASTA_OU_ZIP --cadastro produtos.csv` |
| Aplicar o que foi decidido | `corrigir EFD.txt conferencia.xlsx EFD_corrigida.txt` |
| Conferir só as regras de item de uma EFD | `validar EFD.txt` |
| Mostrar um caso fictício | `exemplo PASTA` |

## Fluxo

### 1. Juntar os arquivos
Olhe primeiro o que já veio. Peça no máximo três coisas, dizendo onde achar cada uma:

1. **EFD** do mês (`.txt`), exportada do sistema ou da pasta do PVA.
2. **XML das notas** do mesmo mês, emitidas e recebidas, em pasta ou `.zip`. A nota emitida pela própria empresa em geral não leva os itens para a EFD, então sem o XML não dá para ver com que código o produto saiu.
3. **Cadastro de produtos** em Excel ou CSV: código, descrição, unidade, NCM, código de barras e tipo. O código de barras é o que mais ajuda.

Funciona com parte deles: só a EFD, ou XML com cadastro. Diga o que fica sem conferir. Sem o cadastro, a referência é o próprio 0200, que pode ser justamente o que está errado.

Pergunte também se o período já foi transmitido. Se foi, a correção é uma retificação: use `--retificadora` e avise que os prazos e a autorização dependem do estado.

### 2. Conferir e explicar
Rode `conferir` e resuma em poucas linhas: quantas divergências, de que tipos e quais travam a entrega. Mostre os casos por grupo, com produto e motivo, e não a lista inteira. Envie a planilha.

### 3. Decidir com a pessoa
As sugestões não são decisões. Pergunte por grupo, começando pelos de confiança alta: "estes 12 códigos vieram do fornecedor e têm o mesmo código de barras do seu item. Posso trocar todos?". Os de confiança média e baixa pedem olhar um a um.

Grave na planilha só o que ela respondeu, ou use a que ela devolver preenchida. O significado de cada opção está em `references/casos.md`; leia antes de orientar.

Cuidados:

- **Nota emitida não muda.** Se o código errado está só na nota, a EFD pode explicar a ligação (0205 ou 0221) quando ela existe de fato, e o sistema precisa ser acertado. Não invente uma troca de data ou uma embalagem para o arquivo passar.
- **Código não é reaproveitado.** Se o mesmo código foi usado em dois produtos, isso é problema de cadastro: mostre e não tente esconder na EFD.
- **Quantidade é fato.** Se a caixa tem 12 ou 24, quem confirma é a pessoa ou a nota do fornecedor.

### 4. Corrigir
Rode `corrigir`. O original não é alterado, e o script recusa o que criaria erro novo ou somaria estoques em unidades diferentes. Leia a seção NÃO APLICADO e volte com a pergunta que falta. Se dois códigos estavam no estoque ou no inventário, as quantidades são somadas: destaque isso, porque o total por item muda de lugar.

### 5. Entregar
Envie a EFD corrigida e o CSV de alterações, com um resumo curto: o que mudou, o que ficou pendente e o que precisa ser acertado no sistema para não voltar no mês seguinte. Diga que:

- a conferência cobre as regras de item, e não o arquivo inteiro nem o cálculo do imposto; quem valida é o PVA;
- o contador precisa aprovar;
- assinatura e transmissão são deles, com o certificado deles. Não peça senha nem certificado.

## Regras e fontes
Leia `references/regras.md` para prazos do leiaute, 0221 por estado e o texto das regras. Os scripts conhecem os leiautes 017 a 021 (2023 a 2027) na parte de itens. Se houver acesso à web, confirme no portal do SPED se há guia mais novo e, na SEFAZ do estado, se o 0221 é exigido.

## O que não faz
Não gera a EFD do zero, não calcula ICMS, IPI ou ST, não altera notas e não confere EFD-Contribuições. Para SPED Contábil, a skill é a `sped-contabil-ecd`.

## Sigilo
EFD e XML trazem clientes, fornecedores e preços. Não envie a serviços externos nem publique; entregue como arquivo.
