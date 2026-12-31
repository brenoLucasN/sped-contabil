# Cada caso: como reconhecer e o que decidir

| Decisão | Quando usar | O que acontece na EFD |
|---|---|---|
| Trocar o código | O código está errado na escrituração. O comum é a entrada lançada com o código do fornecedor | Todos os registros passam a usar o código certo. O item errado sai do 0200. Estoque e inventário dos dois são somados |
| O código mudou (0205) | O produto é o mesmo e a empresa trocou o código em uma data | Entra um 0205 no item atual, com o código antigo e o período de uso. O fim deve ser antes do último dia do arquivo |
| É embalagem ou kit (0221) | O código é de caixa, fardo ou kit que contém outro item, os dois de revenda | O 0221 liga a embalagem à menor unidade, com a quantidade. Se a embalagem faltar no 0200, é cadastrada |
| Só muda a unidade (0220) | Um código só, com nota em CX e estoque em UN | Entra o fator: quantas unidades de estoque há em 1 unidade da nota |
| São produtos diferentes | A sugestão está errada | O item fica como está. Se é usado e falta no 0200, é cadastrado |
| Corrigir só no sistema | A nota já saiu e não existe mudança de código nem embalagem | Nada muda. Vai para a lista de acertos do cadastro |

## 0220 ou 0221?
- **Um código** para a caixa e a unidade: 0220.
- **Dois códigos**, um para cada: 0221.

Exemplo do 0221: a lata é o item 100 e a caixa com 12 é o 200.

```
|0200|100|REFRIGERANTE LATA 350ML|...
|0221|100|1|
|0200|200|REFRIGERANTE LATA CX C/12|...
|0221|100|12|
```

A lata aponta para ela mesma com 1. Kit com itens diferentes tem um 0221 para cada item.

## Dúvidas comuns

**A nota saiu com `00045` e o cadastro é `45`.** Para o fisco são códigos diferentes. A nota não muda. O acerto é fazer o sistema emitir e escriturar com o mesmo código. Se a empresa realmente adotou outro código a partir de uma data, é 0205.

**O mesmo produto tem dois cadastros.** Escolha o que fica, troque na EFD e desative o outro no sistema. Se os dois saíram em notas, mostre ao contador antes: a troca na EFD não altera o que está nas notas.

**O mesmo código foi usado em dois produtos.** O guia proíbe reaproveitar código. O segundo produto precisa de código novo.

**O fornecedor mudou o código dele.** Não muda nada na EFD, desde que a entrada use o seu código. Atualize o de-para (aba Fornecedores).

**A quantidade da caixa mudou, de 12 para 24.** Com 0220, o fator de uma unidade não pode mudar entre arquivos: crie outra unidade, como CX24. Com 0221, crie outro código para a embalagem.
