# SPED Fiscal: quando o código do produto não bate

A nota saiu com um código, o cadastro tem outro e o PVA reclama. Esta parte do plugin cruza **a EFD, os XML das notas e o cadastro de produtos**, mostra o que não combina e corrige o arquivo depois que você decide.

## Como usar

1. Escreva *"confere os códigos do meu SPED Fiscal"* e anexe o que tiver:
   - a **EFD** do mês (`.txt`);
   - os **XML** das notas emitidas e recebidas, em `.zip`;
   - o **cadastro de produtos** em Excel ou CSV, com código de barras se houver.
2. O Claude devolve uma planilha com cada divergência, uma sugestão e o motivo.
3. Você decide, na conversa ou nas colunas amarelas.
4. Você recebe a EFD corrigida e a lista de tudo que mudou.
5. Valide no **PVA**, com a aprovação do contador.

![Aba Divergências, com a sugestão e o motivo de cada caso](img/divergencias.png)

*Dados de uma empresa fictícia.*

## O que ele encontra

| Situação | Exemplo | Solução |
|---|---|---|
| Código do fornecedor na entrada | Entrou como `F-778`, o seu é `45` | Trocar pelo seu código |
| O código mudou | Era `CAFE-OLD`, virou `CAFE500` | Registrar a mudança (0205) |
| Caixa e unidade com códigos diferentes | Caixa `200` tem 12 da lata `100` | Ligar os dois (0221) |
| Mesma mercadoria, outra unidade | Nota em caixa, estoque em unidade | Informar a conversão (0220) |
| Só muda o zero à esquerda | Nota `00045`, cadastro `45` | Acertar no sistema |
| Mesmo produto cadastrado duas vezes | `320` e `321` são o mesmo arroz | Escolher qual fica |
| Mesmo código em produtos diferentes | `310` é detergente e vassoura | Dar código novo a um deles |

## Bom saber

- **Nada muda sem a sua decisão.** Linha em branco fica como pendência.
- **Nota já emitida não é alterada.** Quando o erro está só nela, o acerto é no sistema, daqui para frente.
- **O arquivo original é preservado.** A correção sai em outro arquivo.
- **Amazonas exige o 0221** desde 2024 para mercadoria de revenda. Outros estados também podem exigir: confirme na sua SEFAZ.
- **Já transmitiu o período?** A correção é uma retificação, com regras do seu estado.

## O que não faz

Não gera a EFD do zero, não calcula imposto e não confere o restante do arquivo. Isso continua com o seu sistema e com o PVA.
